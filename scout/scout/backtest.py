"""Measurement.

This is the part that decides whether any of the rest is worth running. The
screener will always produce a ranked list; the only question that matters is
whether position in that list has any relationship to what happens next.

Two entry points:

* ``walk_forward`` — sweeps a simulated world, for validating the machinery.
* ``from_store``   — evaluates real scores this tool actually emitted, against
  the prices that followed. This is the one that counts. It requires having run
  the scanner daily for a while first; there is no shortcut, because the tool's
  own historical output is the only unbiased record of what it would have told
  you.

Metrics are chosen to be hard to fool:

* **Information coefficient** — rank correlation of score with forward return.
  Reported per horizon, because a signal that works at 1 day and not at 10 is a
  different (and much harder to trade) thing than one that persists.
* **Quantile spread** — top bucket minus bottom bucket. A model can have a
  respectable IC while the top bucket is not where the money is.
* **t-statistic and n** — reported alongside every mean, because the sample
  sizes here are small and a 40% average on nine observations is nothing.
* **Hit rate and worst case** — averages hide the drawdowns that end accounts.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC

from .market.base import Bar
from .store import Store
from .util.stats import mean, median, spearman, t_stat

DEFAULT_HORIZONS = (1, 3, 5, 10)


@dataclass(frozen=True, slots=True)
class Observation:
    """One scored name at one point in time, with what happened after."""

    as_of: float
    symbol: str
    score: float
    rank: int
    forward: dict[int, float]  # horizon (sessions) -> return


@dataclass
class HorizonStats:
    horizon: int
    n: int
    ic: float
    mean_return: float
    median_return: float
    hit_rate: float
    t_stat: float
    top_decile_mean: float
    bottom_decile_mean: float
    spread: float
    worst: float
    best: float

    def line(self) -> str:
        return (
            f"{self.horizon:>3}d  n={self.n:<5} IC={self.ic:+.3f}  "
            f"mean={self.mean_return*100:+6.2f}%  hit={self.hit_rate*100:5.1f}%  "
            f"t={self.t_stat:+5.2f}  top-bot={self.spread*100:+6.2f}%"
        )


@dataclass
class BacktestReport:
    horizons: list[HorizonStats] = field(default_factory=list)
    n_observations: int = 0
    n_periods: int = 0
    buckets: dict[int, list[tuple[str, int, float]]] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)

    def summary(self) -> str:
        lines = [
            f"observations: {self.n_observations} across {self.n_periods} periods",
            "",
            "horizon  n      IC        mean      hit     t      top-bottom",
        ]
        lines += ["  " + h.line() for h in self.horizons]
        if self.buckets:
            lines.append("")
            lines.append("score quintile -> mean forward return")
            for horizon, rows in sorted(self.buckets.items()):
                cells = "  ".join(f"Q{q}:{r*100:+6.2f}%" for _, q, r in rows)
                lines.append(f"  {horizon:>3}d  {cells}")
        if self.notes:
            lines.append("")
            lines += [f"note: {n}" for n in self.notes]
        return "\n".join(lines)


def forward_returns_from_bars(
    bars: Sequence[Bar], as_of_date: str, horizons: Sequence[int] = DEFAULT_HORIZONS
) -> dict[int, float]:
    """Close-to-close returns measured from the last bar at or before `as_of_date`.

    Uses the close of the signal day as the entry reference. That is optimistic:
    in practice you learn the signal after the close and buy at the next open,
    which on a gapping small cap is a materially worse fill. ``slippage_bps`` in
    ``evaluate`` exists to make that cost explicit rather than pretend it away.
    """
    idx = -1
    for i, b in enumerate(bars):
        if b.date <= as_of_date:
            idx = i
        else:
            break
    if idx < 0 or bars[idx].close <= 0:
        return {}

    base = bars[idx].close
    out: dict[int, float] = {}
    for h in horizons:
        j = idx + h
        if j < len(bars):
            out[h] = bars[j].close / base - 1.0
    return out


def evaluate(
    observations: Sequence[Observation],
    horizons: Sequence[int] = DEFAULT_HORIZONS,
    quantiles: int = 5,
    slippage_bps: float = 0.0,
) -> BacktestReport:
    report = BacktestReport(
        n_observations=len(observations),
        n_periods=len({o.as_of for o in observations}),
    )
    if not observations:
        report.notes.append("no observations — run the scanner for a while first")
        return report

    cost = slippage_bps / 10_000.0
    if cost:
        report.notes.append(f"returns are net of {slippage_bps:.0f}bps round-trip cost")

    for h in horizons:
        rows = [(o.score, o.forward[h] - cost) for o in observations if h in o.forward]
        if len(rows) < 5:
            continue
        scores = [r[0] for r in rows]
        rets = [r[1] for r in rows]

        ordered = sorted(rows, key=lambda r: -r[0])
        k = max(1, len(ordered) // 10)
        top = [r[1] for r in ordered[:k]]
        bottom = [r[1] for r in ordered[-k:]]

        report.horizons.append(
            HorizonStats(
                horizon=h,
                n=len(rows),
                ic=spearman(scores, rets),
                mean_return=mean(rets),
                median_return=median(rets),
                hit_rate=sum(1 for r in rets if r > 0) / len(rets),
                t_stat=t_stat(rets),
                top_decile_mean=mean(top),
                bottom_decile_mean=mean(bottom),
                spread=mean(top) - mean(bottom),
                worst=min(rets),
                best=max(rets),
            )
        )

        # Quintile buckets: monotonicity across buckets is far more convincing
        # than a single top-bucket number, which is easy to hit by luck.
        if len(ordered) >= quantiles * 3:
            size = len(ordered) / quantiles
            rows_out: list[tuple[str, int, float]] = []
            for q in range(quantiles):
                chunk = ordered[int(q * size) : int((q + 1) * size)]
                # Q1 is the highest-scoring bucket.
                rows_out.append(("", q + 1, mean([c[1] for c in chunk])))
            report.buckets[h] = rows_out

    return report


def from_store(
    store: Store,
    horizons: Sequence[int] = DEFAULT_HORIZONS,
    min_score: float = 0.0,
    slippage_bps: float = 0.0,
) -> BacktestReport:
    """Evaluate the scores this installation actually produced."""
    from datetime import datetime

    bars_cache: dict[str, list[Bar]] = {}
    observations: list[Observation] = []

    for row in store.all_scores():
        if row["score"] < min_score:
            continue
        sym = row["symbol"]
        if sym not in bars_cache:
            bars_cache[sym] = store.bars_for(sym, limit=1000)
        bars = bars_cache[sym]
        if not bars:
            continue
        as_of_date = datetime.fromtimestamp(row["as_of_utc"], tz=UTC).strftime("%Y-%m-%d")
        fwd = forward_returns_from_bars(bars, as_of_date, horizons)
        if fwd:
            observations.append(
                Observation(row["as_of_utc"], sym, row["score"], row["rank"], fwd)
            )

    report = evaluate(observations, horizons, slippage_bps=slippage_bps)
    if not observations:
        report.notes.append(
            "no scored names had subsequent price history — either the scanner "
            "has not run long enough, or bars were never fetched for them"
        )
    return report


def walk_forward(
    scan_fn: Callable[[float], Sequence[tuple[str, float, int]]],
    as_of_times: Sequence[float],
    forward_fn: Callable[[str, float, int], float | None],
    horizons: Sequence[int] = DEFAULT_HORIZONS,
    slippage_bps: float = 0.0,
) -> BacktestReport:
    """Generic walk-forward driver.

    ``scan_fn(as_of)`` returns (symbol, score, rank) triples as the model saw
    them at that moment; ``forward_fn(symbol, as_of, horizon)`` returns the
    realized return. Keeping both as callbacks means the same evaluator serves
    the simulated world and any real data source without either knowing about
    the other.
    """
    observations: list[Observation] = []
    for as_of in as_of_times:
        for symbol, score, rank in scan_fn(as_of):
            fwd = {}
            for h in horizons:
                r = forward_fn(symbol, as_of, h)
                if r is not None:
                    fwd[h] = r
            if fwd:
                observations.append(Observation(as_of, symbol, score, rank, fwd))
    return evaluate(observations, horizons, slippage_bps=slippage_bps)
