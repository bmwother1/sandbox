"""Market data types and the provider interface."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol, runtime_checkable


@dataclass(frozen=True, slots=True)
class Bar:
    """One daily OHLCV bar. ``date`` is ISO ``YYYY-MM-DD``."""

    date: str
    open: float
    high: float
    low: float
    close: float
    volume: float

    @property
    def dollar_volume(self) -> float:
        # Typical price rather than close: for a stock that gapped and faded,
        # the close badly misrepresents where the volume actually traded.
        return ((self.high + self.low + self.close) / 3.0) * self.volume

    @property
    def true_range(self) -> float:
        return self.high - self.low

    @property
    def range_position(self) -> float:
        """Where the close sits within the day's range, 0 (low) to 1 (high).

        A close on the highs after a volume surge is accumulation; the same
        volume closing on the lows is distribution. Same headline "unusual
        volume", opposite meaning.
        """
        rng = self.high - self.low
        if rng <= 0:
            return 0.5
        return (self.close - self.low) / rng


@dataclass(frozen=True, slots=True)
class Quote:
    """Point-in-time reference data. All fields optional; providers differ."""

    symbol: str
    price: float | None = None
    market_cap: float | None = None
    shares_outstanding: float | None = None
    float_shares: float | None = None
    short_percent_float: float | None = None
    short_ratio: float | None = None
    avg_volume_10d: float | None = None
    earnings_date: str | None = None
    sector: str | None = None


@runtime_checkable
class MarketData(Protocol):
    name: str

    def history(self, symbol: str, days: int = 260) -> Sequence[Bar]:
        """Daily bars, oldest first. Empty sequence if the symbol is unknown."""
        ...

    def quote(self, symbol: str) -> Quote | None:
        ...
