"""The composite score.

Design commitments, and why:

**Rank, then blend.** Every feature is converted to its cross-sectional
percentile before being combined. Raw values live on incompatible scales, and
blending them directly hands control of the model to whichever feature happens
to have the fattest tail that day. Ranking also makes the model robust to the
outliers that dominate this data.

**Gates are hard, weights are soft.** Liquidity, spam and price filters exclude
outright. Everything else contributes proportionally. A name should never make
the list because it scored so well on attention that it overwhelmed the fact
that it trades $40k a day.

**Penalize late.** The most expensive failure mode is a name that already ran.
It scores well on every attention feature precisely *because* it moved. The
lateness penalty is what keeps the tool pointed at what is starting rather than
what is ending.

The output carries its full attribution. A score you cannot decompose is a score
you cannot debug, improve, or sensibly override.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

from .config import Config, Gates
from .features import FeatureSet
from .util.stats import clamp, rank_normalize

# Each category lists (feature name, direction). Direction +1 means higher is
# better, -1 means lower is better.
ATTENTION_FEATURES = [
    ("mention_z", 1.0),
    ("velocity_ratio", 1.0),
    ("acceleration", 1.0),
    ("novelty", 1.0),
]
CROWD_FEATURES = [
    ("author_dispersion", 1.0),
    ("venue_breadth", 1.0),
    ("informed_ratio", 1.0),
    ("spam_score", -1.0),
]
CONFIRMATION_FEATURES = [
    ("rvol", 1.0),
    ("rvol_z", 1.0),
    ("range_position", 1.0),
    ("above_sma20", 1.0),
    ("mom_1d", 1.0),
]
SETUP_FEATURES = [
    ("illiquidity", 1.0),
    ("compression", 1.0),
    ("short_percent_float", 1.0),
    ("dist_52w_high", -1.0),
]

CATEGORIES = {
    "attention": ATTENTION_FEATURES,
    "crowd_quality": CROWD_FEATURES,
    "confirmation": CONFIRMATION_FEATURES,
    "setup": SETUP_FEATURES,
}


@dataclass(slots=True)
class ScoredTicker:
    symbol: str
    score: float                       # 0-100
    rank: int = 0
    category_scores: dict[str, float] = field(default_factory=dict)
    contributions: dict[str, float] = field(default_factory=dict)
    penalties: dict[str, float] = field(default_factory=dict)
    features: FeatureSet | None = None
    notes: list[str] = field(default_factory=list)

    @property
    def band(self) -> str:
        if self.score >= 80:
            return "strong"
        if self.score >= 65:
            return "actionable"
        if self.score >= 50:
            return "watch"
        return "weak"

    def explain(self) -> str:
        parts = [f"{k}={v:.0f}" for k, v in sorted(self.category_scores.items())]
        pen = [f"{k}x{v:.2f}" for k, v in sorted(self.penalties.items()) if v < 0.999]
        line = " ".join(parts)
        return f"{line} | {' '.join(pen)}" if pen else line


@dataclass(slots=True)
class GateResult:
    passed: list[FeatureSet]
    rejected: list[tuple[str, str]]  # (symbol, reason)


def apply_gates(feature_sets: Sequence[FeatureSet], gates: Gates) -> GateResult:
    passed: list[FeatureSet] = []
    rejected: list[tuple[str, str]] = []

    for fs in feature_sets:
        s, m = fs.social, fs.market
        reason: str | None = None

        if not m.has_data:
            reason = "no price history"
        elif m.price < gates.min_price:
            reason = f"price {m.price:.2f} < {gates.min_price:.2f}"
        elif m.price > gates.max_price:
            reason = f"price {m.price:.2f} > {gates.max_price:.2f}"
        elif m.dollar_volume_20d < gates.min_dollar_volume_20d:
            reason = f"illiquid (${m.dollar_volume_20d/1e6:.2f}M/day)"
        elif s.mentions_24h < gates.min_mentions_24h:
            reason = f"only {s.mentions_24h:.1f} weighted mentions"
        elif s.unique_authors < gates.min_unique_authors:
            reason = f"only {s.unique_authors} distinct authors"
        elif s.spam_score > gates.max_spam_score:
            reason = f"spam score {s.spam_score:.2f}"
        elif s.author_dispersion < gates.min_author_dispersion:
            reason = f"author dispersion {s.author_dispersion:.2f}"
        elif gates.max_market_cap and m.market_cap and m.market_cap > gates.max_market_cap:
            reason = f"market cap ${m.market_cap/1e9:.1f}B too large"
        elif m.mom_20d > gates.max_mom_20d:
            reason = f"already +{m.mom_20d*100:.0f}% in 20 sessions"

        if reason:
            rejected.append((fs.symbol, reason))
        else:
            passed.append(fs)

    return GateResult(passed=passed, rejected=rejected)


def _lateness_penalty(fs: FeatureSet) -> tuple[float, list[str]]:
    """Discount names where the move is already well advanced.

    Two separate tells, because they fail differently:

    * price already extended (the crowd is late to a move that happened);
    * attention decelerating (the crowd is already leaving).
    """
    notes: list[str] = []
    penalty = 1.0

    mom20 = fs.market.mom_20d
    if mom20 > 0.20:
        # Scales from 1.0 at +20% down to 0.30 at +100%. Steep on purpose: the
        # attention features reward a name *because* it moved, so the lateness
        # discount has to be large enough to actually overturn that.
        penalty *= clamp(1.0 - (mom20 - 0.20) * 0.875, 0.30, 1.0)
        notes.append(f"extended +{mom20*100:.0f}% over 20d")

    mom5 = fs.market.mom_5d
    if mom5 > 0.35:
        penalty *= clamp(1.0 - (mom5 - 0.35) * 0.7, 0.55, 1.0)
        notes.append(f"already +{mom5*100:.0f}% this week")

    if fs.social.acceleration < -0.5:
        penalty *= 0.85
        notes.append("attention decelerating")

    return penalty, notes


def _quality_penalty(fs: FeatureSet) -> tuple[float, list[str]]:
    """Soft discount for crowd characteristics that stop short of the hard gate."""
    notes: list[str] = []
    penalty = 1.0
    s = fs.social

    if s.spam_score > 0.30:
        penalty *= clamp(1.0 - (s.spam_score - 0.30) * 1.2, 0.55, 1.0)
        notes.append(f"elevated spam signal {s.spam_score:.2f}")

    if s.informed_ratio < 0.25:
        # Being *named* a lot without anyone expressing a view is usually an
        # index/ETF artefact or a news mention, not a thesis forming.
        penalty *= 0.88
        notes.append("mentions carry little opinion")

    if s.stance_mean < -0.25:
        # The crowd is bearish. Not disqualifying — sometimes it is right, and
        # heavy bearish attention on a small float is a squeeze precursor — but
        # the base rate for "everyone hates it and it goes up" is poor.
        penalty *= 0.90
        notes.append(f"crowd stance negative ({s.stance_mean:+.2f})")

    return penalty, notes


def score_universe(
    feature_sets: Sequence[FeatureSet], config: Config | None = None
) -> tuple[list[ScoredTicker], list[tuple[str, str]]]:
    """Gate, rank, blend, penalize. Returns (ranked survivors, rejections)."""
    cfg = config or Config()
    weights = cfg.weights.normalized()

    gated = apply_gates(feature_sets, cfg.gates)
    survivors = gated.passed
    if not survivors:
        return [], gated.rejected

    flat = [fs.flat() for fs in survivors]

    # Cross-sectional percentile for every feature used by any category.
    percentiles: dict[str, list[float]] = {}
    for feats in CATEGORIES.values():
        for name, direction in feats:
            if name in percentiles:
                continue
            raw = [_as_float(row.get(name)) for row in flat]
            pct = rank_normalize(raw)
            percentiles[name] = pct if direction > 0 else [1.0 - p for p in pct]

    results: list[ScoredTicker] = []
    for i, fs in enumerate(survivors):
        category_scores: dict[str, float] = {}
        contributions: dict[str, float] = {}

        for cat, feats in CATEGORIES.items():
            vals = [percentiles[name][i] for name, _ in feats]
            cat_score = sum(vals) / len(vals) if vals else 0.0
            category_scores[cat] = cat_score * 100.0
            for (name, _), v in zip(feats, vals, strict=True):
                contributions[name] = v * 100.0

        base = sum(
            category_scores[cat] * getattr(weights, cat) for cat in CATEGORIES
        )

        late, late_notes = _lateness_penalty(fs)
        qual, qual_notes = _quality_penalty(fs)
        final = base * late * qual

        results.append(
            ScoredTicker(
                symbol=fs.symbol,
                score=round(clamp(final, 0.0, 100.0), 2),
                category_scores={k: round(v, 1) for k, v in category_scores.items()},
                contributions={k: round(v, 1) for k, v in contributions.items()},
                penalties={"lateness": round(late, 3), "quality": round(qual, 3)},
                features=fs,
                notes=late_notes + qual_notes,
            )
        )

    results.sort(key=lambda r: -r.score)
    for i, r in enumerate(results):
        r.rank = i + 1
    return results, gated.rejected


def _as_float(v: object) -> float:
    if isinstance(v, bool):
        return float(v)
    if isinstance(v, (int, float)):
        return float(v)
    return 0.0
