"""Yahoo Finance chart/quote endpoints.

Public, undocumented, unauthenticated, and occasionally rearranged without
notice. That is an acceptable trade for a research tool as long as failures are
contained: every method degrades to empty/None rather than raising, so one dead
symbol cannot abort a scan. For anything you are trading, put a paid feed behind
the same ``MarketData`` interface.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

from ..util.http import HttpClient
from .base import Bar, Quote

log = logging.getLogger(__name__)

CHART_URL = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
QUOTE_URL = "https://query2.finance.yahoo.com/v10/finance/quoteSummary/{symbol}"
QUOTE_MODULES = "price,defaultKeyStatistics,summaryProfile,calendarEvents"


class YahooMarketData:
    name = "yahoo"

    def __init__(self, client: HttpClient) -> None:
        self.client = client

    def history(self, symbol: str, days: int = 260) -> Sequence[Bar]:
        rng = "1y" if days <= 260 else "2y" if days <= 520 else "5y"
        try:
            payload = self.client.get_json(
                CHART_URL.format(symbol=_encode(symbol)),
                params={"range": rng, "interval": "1d", "includePrePost": "false"},
            )
        except Exception as exc:  # noqa: BLE001
            log.warning("yahoo history failed for %s: %s", symbol, exc)
            return []
        return _parse_chart(payload, days)

    def quote(self, symbol: str) -> Quote | None:
        try:
            payload = self.client.get_json(
                QUOTE_URL.format(symbol=_encode(symbol)), params={"modules": QUOTE_MODULES}
            )
        except Exception as exc:  # noqa: BLE001
            log.debug("yahoo quote failed for %s: %s", symbol, exc)
            return None
        return _parse_quote(symbol, payload)


def _encode(symbol: str) -> str:
    # Yahoo spells share classes with a dash, not a dot: BRK.B -> BRK-B.
    return symbol.replace(".", "-")


def _parse_chart(payload: Any, days: int) -> list[Bar]:
    try:
        result = payload["chart"]["result"][0]
        stamps = result["timestamp"]
        q = result["indicators"]["quote"][0]
    except (KeyError, IndexError, TypeError):
        return []

    bars: list[Bar] = []
    for i, ts in enumerate(stamps):
        values = [
            q.get(k, [None] * len(stamps))[i]
            for k in ("open", "high", "low", "close", "volume")
        ]
        # Yahoo emits nulls for halted or non-trading sessions. Forward-filling
        # them would invent volume that never happened, so drop them.
        if any(v is None for v in values):
            continue
        open_, high, low, close, volume = (float(v) for v in values)
        bars.append(
            Bar(
                date=datetime.fromtimestamp(ts, tz=UTC).strftime("%Y-%m-%d"),
                open=open_, high=high, low=low, close=close, volume=volume,
            )
        )
    return bars[-days:]


def _parse_quote(symbol: str, payload: Any) -> Quote | None:
    try:
        result = payload["quoteSummary"]["result"][0]
    except (KeyError, IndexError, TypeError):
        return None

    price = result.get("price") or {}
    stats = result.get("defaultKeyStatistics") or {}
    profile = result.get("summaryProfile") or {}
    cal = result.get("calendarEvents") or {}

    def raw(d: dict[str, Any], key: str) -> float | None:
        v = d.get(key)
        if isinstance(v, dict):
            v = v.get("raw")
        return float(v) if isinstance(v, (int, float)) else None

    earnings = None
    try:
        dates = cal["earnings"]["earningsDate"]
        if dates:
            stamp = dates[0].get("raw") if isinstance(dates[0], dict) else dates[0]
            earnings = datetime.fromtimestamp(float(stamp), tz=UTC).strftime("%Y-%m-%d")
    except (KeyError, IndexError, TypeError, ValueError):
        pass

    return Quote(
        symbol=symbol,
        price=raw(price, "regularMarketPrice"),
        market_cap=raw(price, "marketCap"),
        shares_outstanding=raw(stats, "sharesOutstanding"),
        float_shares=raw(stats, "floatShares"),
        short_percent_float=raw(stats, "shortPercentOfFloat"),
        short_ratio=raw(stats, "shortRatio"),
        avg_volume_10d=raw(price, "averageDailyVolume10Day"),
        earnings_date=earnings,
        sector=profile.get("sector") or None,
    )
