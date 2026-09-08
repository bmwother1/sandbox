"""Rendering results for a human.

A screener that outputs a bare ranked list trains you to trust the ranking. So
every view here shows *why* a name scored, what penalized it, and what would
disqualify it — the attribution is the product as much as the rank is.
"""

from __future__ import annotations

import html
import json
import os
import sys
from datetime import UTC, datetime

from .risk import Portfolio
from .scoring import ScoredTicker
from .screen import ScanResult

# Colour only when attached to a real terminal that has not opted out.
_COLOR = sys.stdout.isatty() and os.environ.get("NO_COLOR") is None


def _c(text: str, code: str) -> str:
    return f"\033[{code}m{text}\033[0m" if _COLOR else text


BAND_COLORS = {"strong": "1;32", "actionable": "32", "watch": "33", "weak": "90"}


def _band(t: ScoredTicker) -> str:
    return _c(t.band, BAND_COLORS.get(t.band, "0"))


def render_table(result: ScanResult, top_n: int = 25, show_notes: bool = True) -> str:
    if not result.ranked:
        return _empty_message(result)

    lines: list[str] = []
    stamp = datetime.fromtimestamp(result.as_of, tz=UTC).strftime("%Y-%m-%d %H:%M UTC")
    lines.append(
        f"scout  {stamp}   run {result.run_id}   "
        f"{result.n_mentions:,} mentions -> {result.n_candidates} candidates -> "
        f"{len(result.ranked)} survivors"
    )
    for w in result.warnings:
        lines.append(_c(f"  ! {w}", "33"))
    lines.append("")

    header = (
        f"{'#':>3}  {'SYM':<6} {'SCORE':>6} {'BAND':<11} "
        f"{'ATTN':>5} {'CROWD':>6} {'CONF':>5} {'SETUP':>6}  "
        f"{'PRICE':>9} {'$VOL':>8} {'RVOL':>6} {'20D':>7}  {'MENT':>6} {'Z':>6}"
    )
    lines.append(_c(header, "1"))
    lines.append(_c("-" * len(header), "90"))

    for t in result.ranked[:top_n]:
        f = t.features
        m = f.market if f else None
        s = f.social if f else None
        cs = t.category_scores
        price = f"${m.price:,.2f}" if m else "-"
        dvol = f"{m.dollar_volume_20d/1e6:,.1f}M" if m else "-"
        rvol = f"{m.rvol:.1f}x" if m else "-"
        mom = f"{m.mom_20d*100:+.0f}%" if m else "-"
        ment = f"{s.mentions_24h:.0f}" if s else "-"
        z = f"{s.mention_z:+.1f}" if s else "-"

        lines.append(
            f"{t.rank:>3}  {_c(f'{t.symbol:<6}', '1;36')} {t.score:>6.1f} {_band(t):<11} "
            f"{cs.get('attention',0):>5.0f} {cs.get('crowd_quality',0):>6.0f} "
            f"{cs.get('confirmation',0):>5.0f} {cs.get('setup',0):>6.0f}  "
            f"{price:>9} {dvol:>8} {rvol:>6} {mom:>7}  {ment:>6} {z:>6}"
        )
        if show_notes and t.notes:
            lines.append(_c(f"        {'; '.join(t.notes)}", "90"))

    if result.rejected:
        lines.append("")
        lines.append(_c(f"rejected {len(result.rejected)} names at the gates:", "90"))
        shown = result.rejected[:8]
        for sym, reason in shown:
            lines.append(_c(f"   {sym:<6} {reason}", "90"))
        if len(result.rejected) > len(shown):
            lines.append(_c(f"   ... and {len(result.rejected)-len(shown)} more", "90"))

    return "\n".join(lines)


def _empty_message(result: ScanResult) -> str:
    lines = ["scout: nothing cleared the gates."]
    for w in result.warnings:
        lines.append(f"  ! {w}")
    if result.rejected:
        lines.append("")
        lines.append("closest rejections:")
        for sym, reason in result.rejected[:10]:
            lines.append(f"   {sym:<6} {reason}")
        lines.append("")
        lines.append("An empty list is a real answer — most days nothing is setting up.")
        lines.append("Loosen gates in the config only if you intend to see more marginal names.")
    else:
        lines.append("  No candidates at all. Run `scout ingest` first, or widen --sources.")
    return "\n".join(lines)


def render_detail(t: ScoredTicker) -> str:
    """Full attribution for a single name."""
    f = t.features
    lines = [
        _c(f"{t.symbol}  score {t.score:.1f}  ({t.band}, rank {t.rank})", "1;36"),
        "",
        "category scores (0-100, cross-sectional percentile blend):",
    ]
    for cat, val in sorted(t.category_scores.items()):
        bar = "#" * int(val / 5)
        lines.append(f"   {cat:<14} {val:>5.1f}  {bar}")

    lines.append("")
    lines.append("feature percentiles:")
    for name, val in sorted(t.contributions.items(), key=lambda kv: -kv[1]):
        lines.append(f"   {name:<22} {val:>5.1f}")

    if any(v < 0.999 for v in t.penalties.values()):
        lines.append("")
        lines.append("penalties applied:")
        for name, val in t.penalties.items():
            if val < 0.999:
                lines.append(f"   {name:<14} x{val:.3f}")
    if t.notes:
        lines.append("")
        for n in t.notes:
            lines.append(f"   - {n}")

    if f:
        s, m = f.social, f.market
        lines += [
            "",
            "raw values:",
            f"   price ${m.price:,.2f}   20d $vol ${m.dollar_volume_20d/1e6:,.1f}M   "
            f"rvol {m.rvol:.2f}x   ATR {m.atr_pct*100:.1f}%",
            f"   momentum  1d {m.mom_1d*100:+.1f}%  5d {m.mom_5d*100:+.1f}%  "
            f"20d {m.mom_20d*100:+.1f}%   off 52w high {m.dist_52w_high*100:+.1f}%",
            f"   mentions  24h {s.mentions_24h:.1f} (raw {s.raw_mentions_24h})  "
            f"6h {s.mentions_6h:.1f}   z {s.mention_z:+.2f}   velocity {s.velocity_ratio:.1f}x",
            f"   crowd     {s.unique_authors} authors   dispersion {s.author_dispersion:.2f}   "
            f"venue breadth {s.venue_breadth:.2f}   spam {s.spam_score:.2f}",
            f"   stance    {s.stance_mean:+.2f} (spread {s.stance_dispersion:.2f})   "
            f"informed {s.informed_ratio*100:.0f}%   novelty {s.novelty:.2f}",
        ]
    return "\n".join(lines)


def render_portfolio(book: Portfolio) -> str:
    if not book.positions:
        return "No positions could be sized."
    lines = [
        _c(f"sized book on ${book.equity:,.0f} equity", "1"),
        "",
        f"{'SYM':<6} {'SHARES':>8} {'ENTRY':>9} {'STOP':>9} {'STOP%':>6} "
        f"{'NOTIONAL':>11} {'%EQ':>6} {'RISK$':>8}  BINDING",
    ]
    for p in book.positions:
        lines.append(
            f"{p.symbol:<6} {p.shares:>8,} {p.entry:>9,.2f} {p.stop:>9,.2f} "
            f"{p.stop_distance_pct*100:>5.1f}% {p.notional:>11,.0f} "
            f"{p.pct_equity*100:>5.1f}% {p.risk_dollars:>8,.0f}  {p.binding_constraint}"
        )
        for n in p.notes:
            lines.append(_c(f"       {n}", "90"))
    lines.append("")
    lines.append(
        f"gross ${book.gross_exposure:,.0f} ({book.gross_pct*100:.0f}% of equity)   "
        f"total risk to stops ${book.total_risk:,.0f} "
        f"({book.total_risk/book.equity*100:.2f}% of equity)"
    )
    if book.skipped:
        lines.append("")
        for sym, reason in book.skipped[:6]:
            lines.append(_c(f"  skipped {sym}: {reason}", "90"))
    return "\n".join(lines)


def to_json(result: ScanResult, top_n: int = 25) -> str:
    payload = {
        "run_id": result.run_id,
        "as_of": datetime.fromtimestamp(result.as_of, tz=UTC).isoformat(),
        "n_mentions": result.n_mentions,
        "n_candidates": result.n_candidates,
        "warnings": result.warnings,
        "results": [
            {
                "rank": t.rank,
                "symbol": t.symbol,
                "score": t.score,
                "band": t.band,
                "categories": t.category_scores,
                "features": t.contributions,
                "penalties": t.penalties,
                "notes": t.notes,
                "raw": t.features.flat() if t.features else {},
            }
            for t in result.ranked[:top_n]
        ],
        "rejected": [{"symbol": s, "reason": r} for s, r in result.rejected],
    }
    return json.dumps(payload, indent=2, default=float)


def to_html(result: ScanResult, top_n: int = 25) -> str:
    stamp = datetime.fromtimestamp(result.as_of, tz=UTC).strftime("%Y-%m-%d %H:%M UTC")
    rows = []
    for t in result.ranked[:top_n]:
        f = t.features
        m, s = (f.market, f.social) if f else (None, None)
        notes = html.escape("; ".join(t.notes))
        rows.append(
            f"<tr class='{t.band}'><td>{t.rank}</td><td class='sym'>{html.escape(t.symbol)}</td>"
            f"<td class='num strong'>{t.score:.1f}</td><td>{t.band}</td>"
            f"<td class='num'>{t.category_scores.get('attention',0):.0f}</td>"
            f"<td class='num'>{t.category_scores.get('crowd_quality',0):.0f}</td>"
            f"<td class='num'>{t.category_scores.get('confirmation',0):.0f}</td>"
            f"<td class='num'>{t.category_scores.get('setup',0):.0f}</td>"
            f"<td class='num'>{m.price:,.2f}</td>"
            f"<td class='num'>{m.dollar_volume_20d/1e6:,.1f}M</td>"
            f"<td class='num'>{m.rvol:.1f}x</td>"
            f"<td class='num'>{m.mom_20d*100:+.0f}%</td>"
            f"<td class='num'>{s.mentions_24h:.0f}</td>"
            f"<td class='num'>{s.mention_z:+.1f}</td>"
            f"<td class='note'>{notes}</td></tr>"
        )
    return f"""<!doctype html>
<meta charset="utf-8"><title>scout {stamp}</title>
<style>
 :root {{ color-scheme: light dark; --bg:#fff; --fg:#1a1a1a; --line:#e3e3e3; --muted:#6b6b6b; }}
 @media (prefers-color-scheme: dark) {{ :root {{ --bg:#151515; --fg:#e8e8e8; --line:#333; --muted:#999; }} }}
 body {{ background:var(--bg); color:var(--fg); font:13px/1.5 ui-monospace,SFMono-Regular,Menlo,monospace; margin:2rem; }}
 h1 {{ font-size:1.1rem; font-weight:600; }} .meta {{ color:var(--muted); margin-bottom:1.5rem; }}
 .wrap {{ overflow-x:auto; }}
 table {{ border-collapse:collapse; width:100%; }}
 th,td {{ padding:.35rem .6rem; border-bottom:1px solid var(--line); text-align:left; white-space:nowrap; }}
 th {{ font-weight:600; color:var(--muted); font-size:11px; text-transform:uppercase; letter-spacing:.04em; }}
 .num {{ text-align:right; font-variant-numeric:tabular-nums; }} .sym {{ font-weight:600; }}
 .strong {{ font-weight:700; }} .note {{ color:var(--muted); white-space:normal; min-width:16rem; }}
 tr.strong td:nth-child(3) {{ color:#128a2b; }} tr.weak {{ opacity:.65; }}
</style>
<h1>scout — social momentum screen</h1>
<div class="meta">{stamp} &middot; run {result.run_id} &middot;
 {result.n_mentions:,} mentions &rarr; {result.n_candidates} candidates &rarr;
 {len(result.ranked)} survivors</div>
<div class="wrap"><table>
<tr><th>#</th><th>Sym</th><th>Score</th><th>Band</th><th>Attn</th><th>Crowd</th><th>Conf</th>
<th>Setup</th><th>Price</th><th>$Vol</th><th>RVol</th><th>20d</th><th>Ment</th><th>Z</th><th>Notes</th></tr>
{''.join(rows)}
</table></div>
"""
