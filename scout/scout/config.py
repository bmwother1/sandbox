"""Configuration.

Every threshold that could reasonably be argued about lives here rather than
being buried in the scoring code, because they *should* be argued about — and
changed, and re-backtested. Defaults are deliberately conservative: they filter
aggressively, on the view that for a discovery tool a missed name costs nothing
and a bad name costs money and attention.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path
from typing import Any


@dataclass(slots=True)
class Gates:
    """Hard filters. A name failing any of these is excluded, not just scored low."""

    min_price: float = 1.00
    max_price: float = 2000.0
    min_dollar_volume_20d: float = 2_000_000.0
    # Below roughly a dozen weighted mentions there is no distribution to
    # measure and any z-score is an artefact of small numbers.
    min_mentions_24h: float = 8.0
    min_unique_authors: int = 5
    max_spam_score: float = 0.55
    min_author_dispersion: float = 0.35
    max_market_cap: float | None = 50_000_000_000.0
    # A name already up this much over 20 sessions is not a discovery; the
    # crowd arriving now is the exit liquidity.
    max_mom_20d: float = 1.50


@dataclass(slots=True)
class Weights:
    """Category weights for the composite. Should sum to 1; normalized if not."""

    attention: float = 0.38
    crowd_quality: float = 0.15
    confirmation: float = 0.27
    setup: float = 0.20

    def normalized(self) -> Weights:
        total = self.attention + self.crowd_quality + self.confirmation + self.setup
        if total <= 0:
            return Weights()
        return Weights(
            attention=self.attention / total,
            crowd_quality=self.crowd_quality / total,
            confirmation=self.confirmation / total,
            setup=self.setup / total,
        )


@dataclass(slots=True)
class RiskConfig:
    account_equity: float = 100_000.0
    # Fraction of equity risked per position, measured to the stop rather than
    # to zero. 0.75% lets a string of losers happen without ending the account.
    risk_per_trade: float = 0.0075
    max_position_pct: float = 0.08
    max_gross_exposure: float = 1.00
    max_positions: int = 8
    atr_stop_multiple: float = 2.0
    # Never take more than this share of a name's daily dollar volume; the
    # binding constraint on small caps is getting out, not getting in.
    max_adv_participation: float = 0.02
    target_portfolio_vol: float = 0.20


@dataclass(slots=True)
class SourceConfig:
    subreddits: list[str] = field(default_factory=list)
    include_comments: bool = True
    max_age_hours: float = 48.0
    doc_limit: int = 3000
    requests_per_second: float = 0.8
    cache_ttl_seconds: int = 600


@dataclass(slots=True)
class Config:
    gates: Gates = field(default_factory=Gates)
    weights: Weights = field(default_factory=Weights)
    risk: RiskConfig = field(default_factory=RiskConfig)
    sources: SourceConfig = field(default_factory=SourceConfig)
    db_path: str = "scout.db"
    universe_csv: str | None = None
    top_n: int = 25
    retention_days: int = 45

    @classmethod
    def load(cls, path: Path | str | None) -> Config:
        cfg = cls()
        if not path:
            return cfg
        p = Path(path)
        if not p.exists():
            raise FileNotFoundError(f"config not found: {p}")
        data = json.loads(p.read_text(encoding="utf-8"))
        return cfg.merged(data)

    def merged(self, data: dict[str, Any]) -> Config:
        """Overlay a partial dict, leaving unspecified fields at their defaults."""
        out = Config(
            gates=Gates(**{**asdict(self.gates), **data.get("gates", {})}),
            weights=Weights(**{**asdict(self.weights), **data.get("weights", {})}),
            risk=RiskConfig(**{**asdict(self.risk), **data.get("risk", {})}),
            sources=SourceConfig(**{**asdict(self.sources), **data.get("sources", {})}),
        )
        for f in fields(Config):
            if f.name in ("gates", "weights", "risk", "sources"):
                continue
            if f.name in data:
                setattr(out, f.name, data[f.name])
        return out

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def save(self, path: Path | str) -> None:
        Path(path).write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")
