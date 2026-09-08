"""Feature construction: mentions and bars become model inputs.

Two rules govern everything here.

**Compare a ticker to its own past, not to other tickers.** NVDA gets a thousand
mentions on a dead day. A micro cap getting sixty is a five-alarm fire. Only a
per-symbol baseline can tell those apart, so every attention feature is a
surprise measure rather than a level.

**Never let the event contaminate its own baseline.** The trailing window used
to define "normal" explicitly excludes the recent window being tested. Skipping
that is the classic way to build a signal that silently measures nothing: as the
spike grows it drags up the mean it is being compared against.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import asdict, dataclass

from .market.base import Bar, Quote
from .nlp.quality import AuthorProfile, crowd_integrity
from .store import Mention
from .util.stats import (
    clamp,
    mean,
    median,
    pct_change,
    robust_z,
    stdev,
)

HOUR = 3600.0

# The recent window under test, and the trailing window that defines normal.
# 6 hours is short enough to catch a move on the day it starts and long enough
# that a handful of comments does not read as a firestorm.
RECENT_HOURS = 6.0
BASELINE_SKIP_HOURS = 24.0     # gap between the event window and its baseline
BASELINE_HOURS = 24.0 * 21     # three weeks of "normal"


@dataclass(slots=True)
class SocialFeatures:
    symbol: str
    mentions_1h: float = 0.0
    mentions_6h: float = 0.0
    mentions_24h: float = 0.0
    raw_mentions_24h: int = 0
    baseline_rate: float = 0.0        # weighted mentions per hour, normal
    mention_z: float = 0.0            # robust surprise of the recent rate
    acceleration: float = 0.0         # is the rate itself still rising?
    velocity_ratio: float = 0.0       # recent rate / baseline rate
    unique_authors: int = 0
    author_dispersion: float = 0.0    # unique authors / mentions
    venue_breadth: float = 0.0        # 1 - concentration across communities
    novelty: float = 0.0              # how unusual it is for this name to speak at all
    stance_mean: float = 0.0
    stance_dispersion: float = 0.0    # disagreement
    informed_ratio: float = 0.0       # share of mentions carrying any opinion
    spam_score: float = 0.0
    first_seen_hours: float = 0.0     # age of the oldest mention in the window

    def as_dict(self) -> dict[str, float | str | int]:
        return asdict(self)


@dataclass(slots=True)
class MarketFeatures:
    symbol: str
    price: float = 0.0
    dollar_volume_20d: float = 0.0
    rvol: float = 1.0                 # today's volume / 20d median
    rvol_z: float = 0.0
    mom_1d: float = 0.0
    mom_5d: float = 0.0
    mom_20d: float = 0.0
    dist_52w_high: float = 0.0        # negative = below the high
    atr_pct: float = 0.0
    gap_pct: float = 0.0
    range_position: float = 0.5
    illiquidity: float = 0.0          # Amihud: |return| per $M traded
    compression: float = 0.0          # recent range vs longer range; coiled springs
    above_sma20: float = 0.0
    market_cap: float | None = None
    float_shares: float | None = None
    short_percent_float: float | None = None
    has_data: bool = False

    def as_dict(self) -> dict:
        return asdict(self)


@dataclass(slots=True)
class FeatureSet:
    symbol: str
    social: SocialFeatures
    market: MarketFeatures

    def flat(self) -> dict:
        out = {k: v for k, v in self.social.as_dict().items() if k != "symbol"}
        out.update({k: v for k, v in self.market.as_dict().items() if k != "symbol"})
        out["symbol"] = self.symbol
        return out


# -- social ---------------------------------------------------------------


def hourly_series(
    mentions: Sequence[Mention], now: float, hours: int, weighted: bool = True
) -> list[float]:
    """Bucket mentions into hours. Index 0 is the hour ending at `now`."""
    buckets = [0.0] * hours
    for m in mentions:
        age = (now - m.created_utc) / HOUR
        if age < 0 or age >= hours:
            continue
        buckets[int(age)] += m.weight if weighted else 1.0
    return buckets


def social_features(symbol: str, mentions: Sequence[Mention], now: float) -> SocialFeatures:
    f = SocialFeatures(symbol=symbol)
    if not mentions:
        return f

    total_hours = int(BASELINE_SKIP_HOURS + BASELINE_HOURS)
    series = hourly_series(mentions, now, total_hours)

    f.mentions_1h = sum(series[:1])
    f.mentions_6h = sum(series[: int(RECENT_HOURS)])
    f.mentions_24h = sum(series[:24])
    f.raw_mentions_24h = sum(1 for m in mentions if (now - m.created_utc) / HOUR < 24)

    # Baseline explicitly starts after the skip window, so an in-progress spike
    # cannot inflate the standard it is measured against.
    baseline = series[int(BASELINE_SKIP_HOURS) :]
    f.baseline_rate = mean(baseline) if baseline else 0.0

    recent_rate = f.mentions_6h / RECENT_HOURS
    f.mention_z = robust_z(recent_rate, baseline) if baseline else 0.0

    # Velocity against the baseline, with a floor on the denominator so that a
    # ticker that has literally never been mentioned does not produce infinity
    # off a single comment.
    floor = max(f.baseline_rate, 0.02)
    f.velocity_ratio = recent_rate / floor

    # Acceleration: is the rate still increasing, or did it already peak? A
    # decelerating spike is a name that has already been discovered.
    last_3 = sum(series[:3]) / 3.0
    prev_3 = sum(series[3:6]) / 3.0
    prior_6 = sum(series[6:12]) / 6.0
    if prev_3 > 0 or prior_6 > 0:
        f.acceleration = (last_3 - prev_3) - (prev_3 - prior_6)
        scale = max(prev_3, prior_6, 0.05)
        f.acceleration /= scale

    # Novelty: the share of baseline hours in which this name said nothing. A
    # name that is normally silent lighting up is a different event from a name
    # that is always on.
    if baseline:
        f.novelty = sum(1 for b in baseline if b <= 0.0) / len(baseline)

    window = [m for m in mentions if (now - m.created_utc) / HOUR < 24]
    if window:
        authors = [AuthorProfile(m.author, m.author_age_days) for m in window]
        integrity = crowd_integrity(
            authors, [m.text for m in window], [m.venue for m in window]
        )
        f.unique_authors = integrity.unique_authors
        f.author_dispersion = integrity.author_dispersion
        f.venue_breadth = 1.0 - integrity.venue_concentration
        f.spam_score = integrity.spam_score

        opinions = [m.stance for m in window if m.informed]
        f.informed_ratio = len(opinions) / len(window)
        if opinions:
            f.stance_mean = mean(opinions)
            f.stance_dispersion = stdev(opinions) if len(opinions) > 1 else 0.0

        f.first_seen_hours = max((now - m.created_utc) / HOUR for m in window)

    return f


# -- market ---------------------------------------------------------------


def market_features(symbol: str, bars: Sequence[Bar], quote: Quote | None = None) -> MarketFeatures:
    f = MarketFeatures(symbol=symbol)
    if len(bars) < 25:
        # Below this there is no meaningful baseline for volume or volatility,
        # and a fabricated one is worse than none.
        if bars:
            f.price = bars[-1].close
        return f

    f.has_data = True
    closes = [b.close for b in bars]
    volumes = [b.volume for b in bars]
    last = bars[-1]
    f.price = last.close

    dollar_vols = [b.dollar_volume for b in bars[-20:]]
    f.dollar_volume_20d = median(dollar_vols)

    ref_vol = median(volumes[-21:-1])
    f.rvol = last.volume / ref_vol if ref_vol > 0 else 1.0
    f.rvol_z = robust_z(last.volume, volumes[-61:-1]) if len(volumes) > 61 else 0.0

    f.mom_1d = pct_change(closes[-2], closes[-1])
    f.mom_5d = pct_change(closes[-6], closes[-1]) if len(closes) > 6 else 0.0
    f.mom_20d = pct_change(closes[-21], closes[-1]) if len(closes) > 21 else 0.0

    high_52w = max(b.high for b in bars[-252:])
    f.dist_52w_high = pct_change(high_52w, last.close)

    trs = []
    for i in range(max(1, len(bars) - 14), len(bars)):
        prev_close = bars[i - 1].close
        b = bars[i]
        trs.append(max(b.high - b.low, abs(b.high - prev_close), abs(b.low - prev_close)))
    f.atr_pct = (mean(trs) / last.close) if last.close > 0 and trs else 0.0

    f.gap_pct = pct_change(bars[-2].close, last.open)
    f.range_position = last.range_position

    # Amihud illiquidity, scaled to "percent move per million dollars traded".
    # Low-liquidity names move far on modest flow, which is precisely why a
    # social catalyst can matter for them and cannot for a mega cap.
    impacts = []
    for i in range(max(1, len(bars) - 20), len(bars)):
        dv = bars[i].dollar_volume
        if dv > 0:
            impacts.append(abs(pct_change(bars[i - 1].close, bars[i].close)) / (dv / 1e6))
    f.illiquidity = median(impacts) if impacts else 0.0

    # Compression: a tight recent range inside a wider historical one is a
    # coiled setup — the same catalyst produces a bigger move out of a base.
    recent_range = (max(b.high for b in bars[-10:]) - min(b.low for b in bars[-10:]))
    long_range = (max(b.high for b in bars[-60:]) - min(b.low for b in bars[-60:]))
    if long_range > 0:
        f.compression = 1.0 - clamp(recent_range / long_range, 0.0, 1.0)

    sma20 = mean(closes[-20:])
    f.above_sma20 = pct_change(sma20, last.close)

    if quote is not None:
        f.market_cap = quote.market_cap
        f.float_shares = quote.float_shares
        f.short_percent_float = quote.short_percent_float

    return f


def build_features(
    symbol: str,
    mentions: Sequence[Mention],
    bars: Sequence[Bar],
    quote: Quote | None,
    now: float,
) -> FeatureSet:
    return FeatureSet(
        symbol=symbol,
        social=social_features(symbol, mentions, now),
        market=market_features(symbol, bars, quote),
    )


def group_mentions(mentions: Sequence[Mention]) -> dict[str, list[Mention]]:
    out: dict[str, list[Mention]] = defaultdict(list)
    for m in mentions:
        out[m.symbol].append(m)
    return dict(out)
