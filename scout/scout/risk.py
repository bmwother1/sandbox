"""Position sizing and portfolio construction.

A ranked list is not a portfolio. The names this screener surfaces are, by
construction, small, volatile and thinly traded — exactly the profile where
naive equal-weight sizing produces a book whose risk is dominated by whichever
position happens to be the most volatile, and whose exit is impossible at the
size you entered.

Three constraints, applied in order of how badly violating them hurts:

1. **Stop-based risk.** Size so that being wrong to the stop costs a fixed,
   small fraction of equity. Volatile names get smaller positions automatically;
   no separate rule needed.
2. **Liquidity.** Never take a position you cannot exit inside a fraction of a
   day's volume. This binds far earlier than people expect on micro caps and is
   the constraint that most retail sizing ignores entirely.
3. **Concentration.** Caps on single position, sector, and gross exposure.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, field

from .config import RiskConfig
from .scoring import ScoredTicker


@dataclass(slots=True)
class Position:
    symbol: str
    shares: int
    entry: float
    stop: float
    notional: float
    pct_equity: float
    risk_dollars: float
    binding_constraint: str
    sector: str = ""
    notes: list[str] = field(default_factory=list)

    @property
    def stop_distance_pct(self) -> float:
        return (self.entry - self.stop) / self.entry if self.entry > 0 else 0.0


@dataclass(slots=True)
class Portfolio:
    positions: list[Position] = field(default_factory=list)
    gross_exposure: float = 0.0
    total_risk: float = 0.0
    equity: float = 0.0
    skipped: list[tuple[str, str]] = field(default_factory=list)

    @property
    def gross_pct(self) -> float:
        return self.gross_exposure / self.equity if self.equity else 0.0


def size_position(
    ticker: ScoredTicker, cfg: RiskConfig, equity: float | None = None
) -> Position | None:
    """Size one name. Returns None if no sensible size exists."""
    equity = equity if equity is not None else cfg.account_equity
    fs = ticker.features
    if fs is None or not fs.market.has_data:
        return None

    price = fs.market.price
    atr_pct = fs.market.atr_pct
    if price <= 0 or atr_pct <= 0:
        return None

    # Stop at a multiple of ATR below entry, floored so that a freakishly quiet
    # name does not produce a stop so tight that ordinary noise takes it out.
    stop_pct = max(atr_pct * cfg.atr_stop_multiple, 0.04)
    stop_pct = min(stop_pct, 0.35)
    stop = price * (1.0 - stop_pct)

    # 1. Risk-based size.
    risk_dollars = equity * cfg.risk_per_trade
    shares_by_risk = risk_dollars / (price * stop_pct)

    # 2. Liquidity cap.
    adv = fs.market.dollar_volume_20d
    shares_by_liquidity = (adv * cfg.max_adv_participation) / price if adv > 0 else 0.0

    # 3. Concentration cap.
    shares_by_concentration = (equity * cfg.max_position_pct) / price

    candidates = {
        "risk": shares_by_risk,
        "liquidity": shares_by_liquidity,
        "concentration": shares_by_concentration,
    }
    binding = min(candidates, key=lambda k: candidates[k])
    shares = int(candidates[binding])
    if shares <= 0:
        return None

    notional = shares * price
    notes: list[str] = []
    if binding == "liquidity":
        notes.append(
            f"capped at {cfg.max_adv_participation*100:.0f}% of ${adv/1e6:.1f}M ADV"
        )
    if stop_pct >= 0.30:
        notes.append(f"wide stop ({stop_pct*100:.0f}%) — volatility is doing the sizing")

    return Position(
        symbol=ticker.symbol,
        shares=shares,
        entry=price,
        stop=stop,
        notional=notional,
        pct_equity=notional / equity if equity else 0.0,
        risk_dollars=shares * price * stop_pct,
        binding_constraint=binding,
        sector=(fs.market.symbol and "") or "",
        notes=notes,
    )


def build_portfolio(
    ranked: Sequence[ScoredTicker],
    cfg: RiskConfig,
    sectors: dict[str, str] | None = None,
    max_per_sector: int = 3,
) -> Portfolio:
    """Turn a ranked list into a sized book, respecting the portfolio limits."""
    equity = cfg.account_equity
    book = Portfolio(equity=equity)
    sector_counts: dict[str, int] = defaultdict(int)
    sectors = sectors or {}

    for t in ranked:
        if len(book.positions) >= cfg.max_positions:
            book.skipped.append((t.symbol, "position count limit reached"))
            continue

        sector = sectors.get(t.symbol, "")
        if sector and sector_counts[sector] >= max_per_sector:
            # Correlated names fail together. Three from one sector is already
            # one bet, not three.
            book.skipped.append((t.symbol, f"sector limit ({sector})"))
            continue

        pos = size_position(t, cfg, equity)
        if pos is None:
            book.skipped.append((t.symbol, "no viable size (missing or degenerate data)"))
            continue

        if book.gross_exposure + pos.notional > equity * cfg.max_gross_exposure:
            remaining = equity * cfg.max_gross_exposure - book.gross_exposure
            if remaining < pos.entry:
                book.skipped.append((t.symbol, "gross exposure limit reached"))
                continue
            pos.shares = int(remaining / pos.entry)
            pos.notional = pos.shares * pos.entry
            pos.pct_equity = pos.notional / equity
            pos.risk_dollars = pos.notional * pos.stop_distance_pct
            pos.binding_constraint = "gross"
            if pos.shares <= 0:
                book.skipped.append((t.symbol, "gross exposure limit reached"))
                continue

        pos.sector = sector
        book.positions.append(pos)
        book.gross_exposure += pos.notional
        book.total_risk += pos.risk_dollars
        if sector:
            sector_counts[sector] += 1

    return book
