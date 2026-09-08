"""SQLite persistence.

The mention baseline is the reason this exists. Detecting that a ticker is being
discussed unusually much requires knowing what "usual" is for *that ticker*, and
that history can only be accumulated by running repeatedly over time. A scanner
without a store can compare a ticker against other tickers but never against its
own past, which is the comparison that actually matters — 60 mentions is a
firestorm for a micro cap and a quiet afternoon for NVDA.

Writes are idempotent on natural keys so re-running an overlapping window is
always safe; social APIs return overlapping pages constantly.
"""

from __future__ import annotations

import contextlib
import json
import sqlite3
import time
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path

from .market.base import Bar
from .sources.base import Document

SCHEMA = """
PRAGMA journal_mode=WAL;
PRAGMA synchronous=NORMAL;

CREATE TABLE IF NOT EXISTS documents (
    id           TEXT PRIMARY KEY,
    source       TEXT NOT NULL,
    venue        TEXT NOT NULL,
    author       TEXT NOT NULL,
    text         TEXT NOT NULL,
    created_utc  REAL NOT NULL,
    score        INTEGER NOT NULL DEFAULT 0,
    num_comments INTEGER NOT NULL DEFAULT 0,
    url          TEXT NOT NULL DEFAULT '',
    is_comment   INTEGER NOT NULL DEFAULT 0,
    author_age_days REAL,
    author_karma    INTEGER,
    ingested_utc REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_documents_created ON documents(created_utc);

CREATE TABLE IF NOT EXISTS mentions (
    document_id TEXT NOT NULL,
    symbol      TEXT NOT NULL,
    created_utc REAL NOT NULL,
    venue       TEXT NOT NULL,
    author      TEXT NOT NULL,
    confidence  REAL NOT NULL,
    weight      REAL NOT NULL,
    polarity    REAL NOT NULL,
    stance      REAL NOT NULL,
    informed    INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (document_id, symbol)
);
CREATE INDEX IF NOT EXISTS ix_mentions_symbol_time ON mentions(symbol, created_utc);
CREATE INDEX IF NOT EXISTS ix_mentions_time ON mentions(created_utc);

CREATE TABLE IF NOT EXISTS bars (
    symbol TEXT NOT NULL,
    date   TEXT NOT NULL,
    open   REAL NOT NULL,
    high   REAL NOT NULL,
    low    REAL NOT NULL,
    close  REAL NOT NULL,
    volume REAL NOT NULL,
    PRIMARY KEY (symbol, date)
);

CREATE TABLE IF NOT EXISTS scores (
    run_id     TEXT NOT NULL,
    symbol     TEXT NOT NULL,
    as_of_utc  REAL NOT NULL,
    score      REAL NOT NULL,
    rank       INTEGER NOT NULL,
    features   TEXT NOT NULL,
    PRIMARY KEY (run_id, symbol)
);
CREATE INDEX IF NOT EXISTS ix_scores_symbol ON scores(symbol, as_of_utc);

CREATE TABLE IF NOT EXISTS runs (
    run_id    TEXT PRIMARY KEY,
    as_of_utc REAL NOT NULL,
    config    TEXT NOT NULL,
    n_docs    INTEGER NOT NULL,
    n_symbols INTEGER NOT NULL
);
"""


@dataclass(frozen=True, slots=True)
class Mention:
    """One ticker reference inside one document."""

    document_id: str
    symbol: str
    created_utc: float
    venue: str
    author: str
    confidence: float
    weight: float
    polarity: float
    stance: float
    informed: bool
    # Carried in memory for spam analysis; never persisted (it is already in
    # the documents table and duplicating it would double the database size).
    text: str = ""
    author_age_days: float | None = None


class Store:
    def __init__(self, path: Path | str = ":memory:") -> None:
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)

    def close(self) -> None:
        with contextlib.suppress(Exception):
            self.conn.close()

    def __enter__(self) -> Store:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    # -- writes ------------------------------------------------------------

    def upsert_documents(self, docs: Iterable[Document]) -> int:
        now = time.time()
        rows = [
            (
                d.id, d.source, d.venue, d.author, d.text, d.created_utc, d.score,
                d.num_comments, d.url, int(d.is_comment), d.author_age_days,
                d.author_karma, now,
            )
            for d in docs
        ]
        if not rows:
            return 0
        with self.conn:
            self.conn.executemany(
                """INSERT INTO documents
                   (id, source, venue, author, text, created_utc, score, num_comments,
                    url, is_comment, author_age_days, author_karma, ingested_utc)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
                   ON CONFLICT(id) DO UPDATE SET
                     score=excluded.score,
                     num_comments=excluded.num_comments""",
                rows,
            )
        return len(rows)

    def upsert_mentions(self, mentions: Iterable[Mention]) -> int:
        rows = [
            (
                m.document_id, m.symbol, m.created_utc, m.venue, m.author,
                m.confidence, m.weight, m.polarity, m.stance, int(m.informed),
            )
            for m in mentions
        ]
        if not rows:
            return 0
        with self.conn:
            self.conn.executemany(
                """INSERT INTO mentions
                   (document_id, symbol, created_utc, venue, author, confidence,
                    weight, polarity, stance, informed)
                   VALUES (?,?,?,?,?,?,?,?,?,?)
                   ON CONFLICT(document_id, symbol) DO UPDATE SET
                     weight=excluded.weight""",
                rows,
            )
        return len(rows)

    def upsert_bars(self, symbol: str, bars: Sequence[Bar]) -> int:
        rows = [(symbol.upper(), b.date, b.open, b.high, b.low, b.close, b.volume) for b in bars]
        if not rows:
            return 0
        with self.conn:
            self.conn.executemany(
                """INSERT INTO bars (symbol, date, open, high, low, close, volume)
                   VALUES (?,?,?,?,?,?,?)
                   ON CONFLICT(symbol, date) DO UPDATE SET
                     open=excluded.open, high=excluded.high, low=excluded.low,
                     close=excluded.close, volume=excluded.volume""",
                rows,
            )
        return len(rows)

    def record_run(
        self, run_id: str, as_of: float, config: dict, n_docs: int, n_symbols: int
    ) -> None:
        with self.conn:
            self.conn.execute(
                "INSERT OR REPLACE INTO runs (run_id, as_of_utc, config, n_docs, n_symbols) VALUES (?,?,?,?,?)",
                (run_id, as_of, json.dumps(config, default=str), n_docs, n_symbols),
            )

    def record_scores(self, run_id: str, as_of: float, ranked: Sequence[tuple[str, float, dict]]) -> None:
        rows = [
            (run_id, sym, as_of, score, i + 1, json.dumps(feats, default=float))
            for i, (sym, score, feats) in enumerate(ranked)
        ]
        if not rows:
            return
        with self.conn:
            self.conn.executemany(
                "INSERT OR REPLACE INTO scores (run_id, symbol, as_of_utc, score, rank, features) VALUES (?,?,?,?,?,?)",
                rows,
            )

    # -- reads -------------------------------------------------------------

    def mentions_since(self, since_utc: float, symbols: Sequence[str] | None = None) -> list[Mention]:
        sql = """SELECT m.*, d.text, d.author_age_days
                 FROM mentions m JOIN documents d ON d.id = m.document_id
                 WHERE m.created_utc >= ?"""
        args: list[object] = [since_utc]
        if symbols:
            sql += f" AND m.symbol IN ({','.join('?' * len(symbols))})"
            args.extend(s.upper() for s in symbols)
        rows = self.conn.execute(sql, args).fetchall()
        return [
            Mention(
                document_id=r["document_id"], symbol=r["symbol"], created_utc=r["created_utc"],
                venue=r["venue"], author=r["author"], confidence=r["confidence"],
                weight=r["weight"], polarity=r["polarity"], stance=r["stance"],
                informed=bool(r["informed"]), text=r["text"] or "",
                author_age_days=r["author_age_days"],
            )
            for r in rows
        ]

    def bars_for(self, symbol: str, limit: int = 400) -> list[Bar]:
        rows = self.conn.execute(
            "SELECT * FROM bars WHERE symbol=? ORDER BY date DESC LIMIT ?",
            (symbol.upper(), limit),
        ).fetchall()
        return [
            Bar(r["date"], r["open"], r["high"], r["low"], r["close"], r["volume"])
            for r in reversed(rows)
        ]

    def symbols_with_bars(self) -> list[str]:
        return [r[0] for r in self.conn.execute("SELECT DISTINCT symbol FROM bars ORDER BY symbol")]

    def score_history(self, symbol: str) -> list[sqlite3.Row]:
        return self.conn.execute(
            "SELECT * FROM scores WHERE symbol=? ORDER BY as_of_utc", (symbol.upper(),)
        ).fetchall()

    def all_scores(self) -> Iterator[sqlite3.Row]:
        yield from self.conn.execute("SELECT * FROM scores ORDER BY as_of_utc, rank")

    def stats(self) -> dict[str, int]:
        def count(table: str) -> int:
            return int(self.conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])

        return {t: count(t) for t in ("documents", "mentions", "bars", "scores", "runs")}

    def prune(self, older_than_utc: float) -> int:
        """Drop documents and mentions past the retention horizon."""
        with self.conn:
            cur = self.conn.execute("DELETE FROM documents WHERE created_utc < ?", (older_than_utc,))
            self.conn.execute("DELETE FROM mentions WHERE created_utc < ?", (older_than_utc,))
        return cur.rowcount
