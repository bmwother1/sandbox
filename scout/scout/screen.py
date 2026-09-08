"""The orchestrator: ingest, extract, enrich, score.

Kept deliberately thin. Everything interesting happens in the modules it calls;
this file only decides the order and handles the failure modes that come from
composing them — a source that dies mid-scan, a market provider that has no data
for half the symbols, a run with nothing left after gating.
"""

from __future__ import annotations

import logging
import time
import uuid
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC

from .config import Config
from .features import (
    BASELINE_HOURS,
    BASELINE_SKIP_HOURS,
    FeatureSet,
    build_features,
    group_mentions,
)
from .market.base import MarketData
from .nlp.tickers import TickerExtractor
from .pipeline import extract_mentions
from .scoring import ScoredTicker, score_universe
from .sources.base import Source
from .store import Store
from .universe import Universe

log = logging.getLogger(__name__)

# Only symbols with at least this many recent mentions get a market-data
# lookup. Fetching bars is the slowest and most rate-limited step in the scan,
# and a name with two mentions cannot clear the gates regardless.
MIN_MENTIONS_FOR_ENRICHMENT = 3.0


@dataclass
class ScanResult:
    run_id: str
    as_of: float
    ranked: list[ScoredTicker]
    rejected: list[tuple[str, str]]
    n_documents: int
    n_mentions: int
    n_candidates: int
    elapsed_sec: float = 0.0
    warnings: list[str] = field(default_factory=list)

    def top(self, n: int = 25) -> list[ScoredTicker]:
        return self.ranked[:n]


class Screener:
    def __init__(
        self,
        universe: Universe,
        store: Store,
        market: MarketData,
        config: Config | None = None,
    ) -> None:
        self.universe = universe
        self.store = store
        self.market = market
        self.config = config or Config()
        self.extractor = TickerExtractor(universe)

    def ingest(self, sources: Sequence[Source], limit: int | None = None) -> int:
        """Pull from every source into the store. Returns documents written."""
        limit = limit or self.config.sources.doc_limit
        total = 0
        for src in sources:
            try:
                docs = list(src.fetch(limit=limit))
            except Exception as exc:  # noqa: BLE001 - a dead source must not end the scan
                log.error("source %s failed: %s", getattr(src, "name", src), exc)
                continue
            written = self.store.upsert_documents(docs)
            mentions = list(extract_mentions(docs, self.extractor))
            self.store.upsert_mentions(mentions)
            log.info("%s: %d docs -> %d mentions", getattr(src, "name", "?"), written, len(mentions))
            total += written
        return total

    def scan(self, as_of: float | None = None, enrich: bool = True) -> ScanResult:
        started = time.monotonic()
        now = as_of if as_of is not None else time.time()
        run_id = uuid.uuid4().hex[:12]
        warnings: list[str] = []

        lookback = (BASELINE_SKIP_HOURS + BASELINE_HOURS) * 3600.0
        mentions = self.store.mentions_since(now - lookback)
        by_symbol = group_mentions(mentions)
        if not by_symbol:
            return ScanResult(run_id, now, [], [], 0, 0, 0, time.monotonic() - started,
                              ["no mentions in the lookback window — ingest first"])

        # Shortlist before touching the market provider.
        recent_weight = {
            sym: sum(m.weight for m in ms if (now - m.created_utc) <= 24 * 3600)
            for sym, ms in by_symbol.items()
        }
        candidates = [s for s, w in recent_weight.items() if w >= MIN_MENTIONS_FOR_ENRICHMENT]
        candidates.sort(key=lambda s: -recent_weight[s])

        feature_sets: list[FeatureSet] = []
        missing_data = 0
        for sym in candidates:
            bars = self.store.bars_for(sym)
            quote = None
            if enrich and (not bars or _stale(bars[-1].date, now)):
                try:
                    fetched = self.market.history(sym)
                    if fetched:
                        self.store.upsert_bars(sym, fetched)
                        bars = list(fetched)
                except Exception as exc:  # noqa: BLE001
                    log.debug("history failed for %s: %s", sym, exc)
            if enrich:
                try:
                    quote = self.market.quote(sym)
                except Exception as exc:  # noqa: BLE001
                    log.debug("quote failed for %s: %s", sym, exc)
            if not bars:
                missing_data += 1
            feature_sets.append(build_features(sym, by_symbol[sym], bars, quote, now))

        if missing_data:
            warnings.append(f"{missing_data} of {len(candidates)} candidates had no price data")

        ranked, rejected = score_universe(feature_sets, self.config)

        self.store.record_run(run_id, now, self.config.to_dict(), len(mentions), len(ranked))
        self.store.record_scores(
            run_id, now, [(r.symbol, r.score, r.contributions) for r in ranked]
        )

        return ScanResult(
            run_id=run_id,
            as_of=now,
            ranked=ranked,
            rejected=rejected,
            n_documents=self.store.stats()["documents"],
            n_mentions=len(mentions),
            n_candidates=len(candidates),
            elapsed_sec=time.monotonic() - started,
            warnings=warnings,
        )


def _stale(last_date: str, now: float) -> bool:
    """Whether stored bars are old enough to be worth refetching."""
    from datetime import datetime

    try:
        d = datetime.strptime(last_date, "%Y-%m-%d").replace(tzinfo=UTC)
    except ValueError:
        return True
    return (now - d.timestamp()) > 20 * 3600
