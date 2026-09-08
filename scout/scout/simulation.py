"""A seeded synthetic market + social world.

Exists for three reasons:

1. **The pipeline must be runnable with no network.** Live sources are rate
   limited, occasionally blocked, and never reproducible.
2. **Tests need ground truth.** Real data cannot tell you whether the scorer
   correctly separated an organic runner from a bot pump, because nobody
   labelled it. Here the labels are known by construction.
3. **The backtest needs a sanity check.** If the scoring model cannot find
   planted signal in a world where signal certainly exists, it will not find
   anything in the real one. This is a floor, not a validation: passing here
   proves the plumbing works, it says nothing about live edge.

Each ticker is assigned an archetype that drives both its mention process and
its price path, so the two are coherent — a planted runner really does get
bought before it moves.
"""

from __future__ import annotations

import math
import random
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from .market.base import Bar, Quote
from .sources.base import Document

# Archetypes and what they are meant to exercise in the scorer.
ARCHETYPES = {
    "quiet": "background name, nothing happening — should score low",
    "perennial": "always heavily mentioned (mega cap) — high count, no surprise",
    "runner": "organic mention ramp that precedes a real move — the target",
    "pump": "bot cluster, duplicate text, new accounts — must be filtered",
    "faded": "already up big, mentions arriving late — must be penalized",
}

BULL_TEMPLATES = [
    "{sym} looks like the setup I've been waiting for, volume is picking up and the chart is tightening",
    "Anyone else watching {sym}? The last filing had much better margins than the market seems to think",
    "Started a position in {sym} today. Not financial advice, just like the risk reward here",
    "{sym} DD: revenue up, guidance raised, and the float is small. Doing more digging tonight",
    "adding to {sym} on this dip, thesis hasn't changed",
    "{sym} calls printing today, glad I sized up",
    "why is nobody talking about {sym}, the catalyst is next month",
    "{sym} broke out of a 3 month base on real volume, watching for a retest",
]
BEAR_TEMPLATES = [
    "{sym} is overvalued here, taking profits",
    "bought puts on {sym}, this run makes no sense",
    "{sym} dilution risk is real, be careful chasing",
    "sold my {sym} bags, tired of holding",
]
NEUTRAL_TEMPLATES = [
    "does anyone have the {sym} earnings date?",
    "what's the general read on {sym} these days",
    "{sym} chart looks like a coin flip to me",
]
PUMP_TEMPLATES = [
    "{sym} TO THE MOON 🚀🚀🚀 GET IN BEFORE IT RUNS, join our discord for free alerts",
    "{sym} TO THE MOON 🚀🚀🚀 GET IN BEFORE IT RUNS, join our discord for free alerts",
    "{sym} is the next 10 bagger, guaranteed returns, dm me for the play",
]

VENUES = [
    "wallstreetbets", "pennystocks", "stocks", "investing",
    "shortsqueeze", "smallstreetbets", "StockMarket", "options",
]


@dataclass
class TickerPlan:
    symbol: str
    archetype: str
    base_price: float
    base_volume: float
    daily_vol: float
    base_rate: float            # mentions per hour, background
    ramp_start_hours: float = 0.0   # hours before "now" the ramp begins
    ramp_peak: float = 1.0          # multiple of base_rate at the end of the ramp
    # Price event timing, in trading days relative to "now". Negative starts in
    # the past, positive in the future. A runner's move must begin at or after
    # now, or the scanner is being asked to "detect" something already over.
    move_start_offset: float = 0.0
    move_days: float = 6.0
    move_size: float = 0.0          # total fractional move over the event
    round_trip: bool = False        # pumps give it all back


@dataclass
class SyntheticWorld:
    """A world including bars *after* `now`.

    ``bars`` is the full timeline and must never be handed to the screener —
    that would be lookahead. Use ``visible_bars`` for anything the model sees
    and ``bars`` only for evaluating what happened next.
    """

    now: float
    documents: list[Document]
    bars: dict[str, list[Bar]]
    quotes: dict[str, Quote]
    now_index: int = 0
    truth: dict[str, str] = field(default_factory=dict)

    def visible_bars(self, symbol: str) -> list[Bar]:
        """Bars up to and including `now`. This is all the model may use."""
        return self.bars.get(symbol.upper(), [])[: self.now_index + 1]

    def forward_return(self, symbol: str, days: int) -> float | None:
        """Close-to-close return from `now` to `now + days` trading sessions."""
        series = self.bars.get(symbol.upper(), [])
        i, j = self.now_index, self.now_index + days
        if j >= len(series) or i >= len(series) or series[i].close <= 0:
            return None
        return series[j].close / series[i].close - 1.0

    def archetype(self, symbol: str) -> str:
        return self.truth.get(symbol, "unknown")

    def symbols_of(self, archetype: str) -> list[str]:
        return sorted(s for s, a in self.truth.items() if a == archetype)


class FixtureSource:
    """Adapts a generated world to the ``Source`` protocol."""

    name = "fixtures"

    def __init__(self, world: SyntheticWorld) -> None:
        self.world = world

    def fetch(self, limit: int = 500):
        # Newest first, matching how real listing endpoints behave.
        docs = sorted(self.world.documents, key=lambda d: -d.created_utc)
        return docs[:limit]


class FixtureMarketData:
    name = "fixtures"

    def __init__(self, world: SyntheticWorld) -> None:
        self.world = world

    def history(self, symbol: str, days: int = 260):
        # Point-in-time: never return a bar the screener could not have seen.
        return self.world.visible_bars(symbol)[-days:]

    def quote(self, symbol: str):
        return self.world.quotes.get(symbol.upper())


def build_world(
    symbols: list[str],
    seed: int = 7,
    days: int = 180,
    now: float | None = None,
    doc_budget: int = 12000,
    doc_days: int = 45,
    forward_days: int = 15,
) -> SyntheticWorld:
    """Generate a coherent world over `days` of history ending at `now`.

    Bars span the full `days` because momentum and 52-week features need it.
    Documents span only `doc_days`, which is all the mention baseline uses and
    keeps the generated corpus a manageable size.
    """
    rng = random.Random(seed)
    now = now if now is not None else time.time()

    plans = _assign_archetypes(symbols, rng)
    bars: dict[str, list[Bar]] = {}
    now_index = days - 1
    for plan in plans:
        series, now_index = _price_path(plan, days, forward_days, now, rng)
        bars[plan.symbol] = series
    quotes = {
        p.symbol: _quote_for(p, bars[p.symbol][: now_index + 1], rng) for p in plans
    }
    docs = _generate_documents(plans, min(doc_days, days), now, rng, doc_budget)

    return SyntheticWorld(
        now=now,
        documents=docs,
        bars=bars,
        quotes=quotes,
        now_index=now_index,
        truth={p.symbol: p.archetype for p in plans},
    )


def _assign_archetypes(symbols: list[str], rng: random.Random) -> list[TickerPlan]:
    syms = list(symbols)
    rng.shuffle(syms)

    # Proportions chosen to mirror reality: almost everything is quiet, a
    # handful of names dominate the chatter, and genuine early runners are rare.
    # A scanner tuned on a balanced dataset falls apart on this distribution.
    n = len(syms)
    counts = {
        "perennial": max(2, int(n * 0.05)),
        "runner": max(3, int(n * 0.04)),
        "pump": max(2, int(n * 0.02)),
        "faded": max(2, int(n * 0.03)),
    }

    cursor = 0
    assigned: list[tuple[str, str]] = []
    for archetype, k in counts.items():
        for sym in syms[cursor : cursor + k]:
            assigned.append((sym, archetype))
        cursor += k
    for sym in syms[cursor:]:
        assigned.append((sym, "quiet"))

    plans: list[TickerPlan] = []
    for sym, archetype in assigned:
        # Price and liquidity are drawn log-uniform so the universe spans
        # sub-dollar tickers through mega caps, which is what forces the
        # liquidity gates in the scorer to actually do work.
        price = math.exp(rng.uniform(math.log(0.6), math.log(400.0)))
        volume = math.exp(rng.uniform(math.log(4e4), math.log(6e7)))
        # Small, cheap names are more volatile. This correlation is real and
        # matters: without it, volatility-based features would be free money.
        vol = 0.012 + 0.09 * math.exp(-price / 40.0) + rng.uniform(0.0, 0.02)

        p = TickerPlan(
            symbol=sym,
            archetype=archetype,
            base_price=price,
            base_volume=volume,
            daily_vol=vol,
            base_rate=0.02 + rng.expovariate(6.0),
        )

        if archetype == "perennial":
            # Constantly discussed regardless of what the price does. This is
            # the control that punishes any model using raw mention counts.
            # High enough to dominate any raw-count ranking, but not so high
            # that the mega caps consume the whole generated corpus and starve
            # the archetypes the tests actually care about.
            p.base_rate = 1.5 + rng.uniform(0.0, 2.5)
            p.base_price = max(p.base_price, 60.0)
            p.base_volume = max(p.base_volume, 1.5e7)
            p.daily_vol = 0.014 + rng.uniform(0.0, 0.008)
        elif archetype == "runner":
            # Chatter builds over the last day or two, and the price move
            # begins slightly AFTER the chatter — the ordering the whole
            # strategy depends on.
            p.base_rate = 0.05 + rng.expovariate(8.0)
            p.ramp_start_hours = rng.uniform(18.0, 40.0)
            p.ramp_peak = rng.uniform(12.0, 45.0)
            # The chatter leads the move. Only the first day of an eight-day
            # advance has happened by the time the scanner looks, which is the
            # whole point: everything after "now" is what the tool is for.
            p.move_start_offset = -1.0
            p.move_days = rng.uniform(6.0, 11.0)
            p.move_size = rng.uniform(0.18, 0.65)
            p.base_price = clamp_price(p.base_price, 2.0, 60.0)
        elif archetype == "pump":
            p.base_rate = 0.05 + rng.expovariate(12.0)
            p.ramp_start_hours = rng.uniform(8.0, 20.0)
            p.ramp_peak = rng.uniform(60.0, 180.0)
            p.round_trip = True
            p.move_start_offset = -0.5
            p.move_days = rng.uniform(2.0, 4.0)
            # Pumps do move — briefly — then give it all back. That is what
            # makes them dangerous rather than merely noisy.
            p.move_size = rng.uniform(0.15, 0.5)
            p.base_price = clamp_price(p.base_price, 1.2, 4.0)
            p.base_volume = min(p.base_volume, 2e6)
        elif archetype == "faded":
            # The move already happened. Mentions are arriving to a party that
            # ended, which is the single most common retail failure mode.
            p.base_rate = 0.4 + rng.expovariate(2.0)
            p.ramp_start_hours = rng.uniform(20.0, 48.0)
            p.ramp_peak = rng.uniform(6.0, 20.0)
            # Started well in the past and already finished: by "now" there is
            # nothing left to catch.
            p.move_days = rng.uniform(5.0, 9.0)
            p.move_start_offset = -(p.move_days + rng.uniform(3.0, 9.0))
            p.move_size = rng.uniform(0.45, 1.4)

        plans.append(p)
    return plans


def _trading_days(total: int, now: float, forward: int = 0) -> list[str]:
    """`total` weekday dates, of which the last `forward` are after today."""
    today = datetime.fromtimestamp(now, tz=UTC).date()

    future: list[str] = []
    d = today
    while len(future) < forward:
        d += timedelta(days=1)
        if d.weekday() < 5:
            future.append(d.isoformat())

    past: list[str] = []
    d = today
    while len(past) < total - forward:
        if d.weekday() < 5:
            past.append(d.isoformat())
        d -= timedelta(days=1)
    return list(reversed(past)) + future


def clamp_price(p: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, p))


def _event_multiplier(plan: TickerPlan, day_index: int, now_index: int) -> float:
    """Cumulative price effect of the plan's event at a given bar index."""
    if not plan.move_size:
        return 1.0
    start = now_index + plan.move_start_offset
    span = max(1.0, plan.move_days)
    progress = (day_index - start) / span
    if progress <= 0:
        return 1.0
    # Front-loaded advance, saturating at the full move size.
    shaped = min(1.0, progress) ** 0.75
    mult = 1.0 + plan.move_size * shaped

    if plan.round_trip and progress > 1.0:
        # Unwind over roughly twice the run-up, ending below where it started.
        decay = min(1.0, (progress - 1.0) / 2.0)
        mult = 1.0 + plan.move_size * (1.0 - decay) - 0.12 * plan.move_size * decay
    return mult


def _price_path(
    plan: TickerPlan, days: int, forward_days: int, now: float, rng: random.Random
) -> tuple[list[Bar], int]:
    """Bars spanning history *and* the future, plus the index of 'today'.

    Generating forward bars is what makes an honest backtest possible: the
    screener is handed only the bars up to `now`, and the evaluator scores it
    against what happens afterwards. Any design where the same data serves both
    roles is measuring its own assumptions.
    """
    dates = _trading_days(days + forward_days, now, forward_days)
    n = len(dates)
    now_index = days - 1

    drift = rng.uniform(-0.0004, 0.0006)
    closes: list[float] = []
    p = plan.base_price
    for _ in range(n):
        p *= math.exp(rng.gauss(drift, plan.daily_vol))
        closes.append(p)

    # Rescale so the level at `now` is the plan's base price, then overlay the
    # event. Doing it in this order keeps the event size meaningful.
    anchor = closes[now_index]
    if anchor > 0:
        adjust = plan.base_price / anchor
        closes = [c * adjust for c in closes]
    closes = [c * _event_multiplier(plan, i, now_index) for i, c in enumerate(closes)]

    bars: list[Bar] = []
    for i, (date, close) in enumerate(zip(dates, closes, strict=True)):
        prev = closes[i - 1] if i else close
        ret = (close / prev - 1.0) if prev > 0 else 0.0
        rng_frac = abs(ret) * rng.uniform(0.8, 2.0) + plan.daily_vol * rng.uniform(0.4, 1.2)
        high = close * (1.0 + rng_frac * rng.uniform(0.3, 0.8))
        low = close * (1.0 - rng_frac * rng.uniform(0.3, 0.8))
        low = min(low, close, high)
        high = max(high, close, low)
        open_ = low + (high - low) * rng.uniform(0.2, 0.8)

        # Volume responds to the size of the move — that coupling is what makes
        # relative-volume a meaningful feature rather than noise. It tracks the
        # trailing 5-day move as well as today's: volume stays elevated for the
        # duration of a real advance, it does not spike for one bar and vanish.
        base_ref = closes[max(0, i - 5)]
        trailing = abs(close / base_ref - 1.0) if base_ref > 0 else 0.0
        impulse = max(abs(ret) / max(1e-9, plan.daily_vol * 3.0),
                      trailing / max(1e-9, plan.daily_vol * 8.0))
        surge = 1.0 + 11.0 * min(1.0, impulse)
        vol = plan.base_volume * surge * math.exp(rng.gauss(0.0, 0.35))
        bars.append(Bar(date=date, open=open_, high=high, low=low, close=close, volume=vol))
    return bars, now_index


def _quote_for(plan: TickerPlan, bars: list[Bar], rng: random.Random) -> Quote:
    last = bars[-1] if bars else None
    price = last.close if last else plan.base_price
    shares = plan.base_volume * rng.uniform(20.0, 400.0)
    float_shares = shares * rng.uniform(0.35, 0.95)
    # Short interest is elevated for the small, beaten-up names, which is where
    # squeeze setups genuinely come from.
    si = min(0.6, max(0.005, rng.expovariate(14.0) + (0.10 if plan.base_price < 10 else 0.0)))
    return Quote(
        symbol=plan.symbol,
        price=price,
        market_cap=price * shares,
        shares_outstanding=shares,
        float_shares=float_shares,
        short_percent_float=si,
        short_ratio=si * rng.uniform(3.0, 12.0),
        avg_volume_10d=sum(b.volume for b in bars[-10:]) / max(1, len(bars[-10:])),
        earnings_date=None,
        sector="Simulated",
    )


def _rate_at(plan: TickerPlan, hours_ago: float) -> float:
    """Mentions per hour for a ticker at a point in the past."""
    rate = plan.base_rate
    # Weekly seasonality: the weekend is quiet, and ignoring that would make
    # every Monday morning look like an acceleration event.
    dow_phase = math.cos(2 * math.pi * (hours_ago / 168.0))
    rate *= 1.0 + 0.25 * dow_phase

    if plan.ramp_start_hours and hours_ago <= plan.ramp_start_hours:
        progress = 1.0 - (hours_ago / plan.ramp_start_hours)
        rate *= 1.0 + (plan.ramp_peak - 1.0) * (progress ** 2.2)
    return max(0.0005, rate)


def _generate_documents(
    plans: list[TickerPlan],
    days: int,
    now: float,
    rng: random.Random,
    budget: int,
) -> list[Document]:
    hours = days * 24
    docs: list[Document] = []

    # Scale every rate by a common factor so the document budget is met without
    # truncating the ticker list. Truncating would silently drop whole
    # archetypes from the tail of the plan order and quietly invalidate any test
    # built on the result.
    expected = sum(_rate_at(p, float(h)) for p in plans for h in range(0, hours, 6)) * 6.0
    scale = min(1.0, budget / expected) if expected > 0 else 1.0
    # A stable pool of "real" authors, so the same names recur the way they do
    # in a real community and author-concentration is measurable.
    authors = [f"user_{i:04d}" for i in range(1200)]
    doc_id = 0

    for plan in plans:
        for h in range(hours):
            hours_ago = float(h)
            rate = _rate_at(plan, hours_ago) * scale
            k = _poisson(rate, rng)
            if k <= 0:
                continue
            for _ in range(k):
                doc_id += 1
                ts = now - hours_ago * 3600.0 - rng.uniform(0, 3600)
                docs.append(_make_doc(doc_id, plan, ts, rng, authors))

    docs.sort(key=lambda d: d.created_utc)
    return docs


def _make_doc(
    doc_id: int, plan: TickerPlan, ts: float, rng: random.Random, authors: list[str]
) -> Document:
    sym = plan.symbol
    if plan.archetype == "pump":
        text = rng.choice(PUMP_TEMPLATES).format(sym=f"${sym}")
        # A tiny farm of throwaway accounts, which is the tell.
        author = f"bot_{sym.lower()}_{rng.randint(0, 2)}"
        age = rng.uniform(1.0, 20.0)
        karma = rng.randint(1, 60)
        score = rng.randint(0, 3)
        venue = "pennystocks"
    else:
        roll = rng.random()
        if plan.archetype in ("runner",) and roll < 0.72 or plan.archetype == "faded" and roll < 0.8 or roll < 0.45:
            text = rng.choice(BULL_TEMPLATES)
        elif roll < 0.7:
            text = rng.choice(NEUTRAL_TEMPLATES)
        else:
            text = rng.choice(BEAR_TEMPLATES)
        # Mix cashtag and bare forms the way people actually write.
        token = f"${sym}" if rng.random() < 0.55 else sym
        text = text.format(sym=token)
        author = rng.choice(authors)
        age = rng.uniform(60.0, 3000.0)
        karma = rng.randint(200, 90000)
        score = max(-5, int(rng.expovariate(0.05)))
        venue = rng.choice(VENUES)

    is_comment = rng.random() < 0.7
    return Document(
        id=f"sim_{doc_id}",
        source="fixtures",
        venue=venue,
        author=author,
        text=text,
        created_utc=ts,
        score=score,
        num_comments=0 if is_comment else max(0, int(rng.expovariate(0.08))),
        url=f"https://example.invalid/{doc_id}",
        is_comment=is_comment,
        author_age_days=age,
        author_karma=karma,
    )


def _poisson(lam: float, rng: random.Random) -> int:
    """Knuth's algorithm; fine at the small rates used here."""
    if lam <= 0:
        return 0
    if lam > 30:
        # Normal approximation keeps the perennial names from being slow.
        return max(0, int(rng.gauss(lam, math.sqrt(lam))))
    target = math.exp(-lam)
    k, p = 0, 1.0
    while True:
        p *= rng.random()
        if p <= target:
            return k
        k += 1
