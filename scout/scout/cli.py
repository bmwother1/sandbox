"""Command line interface."""

from __future__ import annotations

import argparse
import logging
import sys
import time
from pathlib import Path

from .backtest import DEFAULT_HORIZONS, Observation, evaluate, from_store
from .config import Config
from .market.yahoo import YahooMarketData
from .report import render_detail, render_portfolio, render_table, to_html, to_json
from .risk import build_portfolio
from .screen import Screener
from .sources.reddit import DEFAULT_SUBREDDITS, RedditSource
from .store import Store
from .universe import Universe
from .util.http import ResponseCache, default_client

log = logging.getLogger("scout")

CACHE_DIR = Path.home() / ".cache" / "scout"


def _setup_logging(verbose: bool) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(levelname).1s %(name)s: %(message)s",
        stream=sys.stderr,
    )


def _load_universe(cfg: Config) -> Universe:
    if cfg.universe_csv:
        return Universe.from_csv(Path(cfg.universe_csv))
    return Universe.bundled()


def _live_screener(cfg: Config) -> tuple[Screener, list]:
    universe = _load_universe(cfg)
    store = Store(cfg.db_path)
    cache = ResponseCache(CACHE_DIR, ttl_seconds=cfg.sources.cache_ttl_seconds)
    client = default_client(rate_per_sec=cfg.sources.requests_per_second)
    client.cache = cache
    market = YahooMarketData(client)
    subs = cfg.sources.subreddits or list(DEFAULT_SUBREDDITS)
    sources = [
        RedditSource(
            client,
            subreddits=subs,
            include_comments=cfg.sources.include_comments,
            max_age_hours=cfg.sources.max_age_hours,
        )
    ]
    return Screener(universe, store, market, cfg), sources


# -- commands -------------------------------------------------------------


def cmd_ingest(args: argparse.Namespace) -> int:
    cfg = Config.load(args.config)
    screener, sources = _live_screener(cfg)
    n = screener.ingest(sources, limit=args.limit or cfg.sources.doc_limit)
    stats = screener.store.stats()
    print(f"ingested {n} documents; store now holds "
          f"{stats['documents']:,} documents / {stats['mentions']:,} mentions")
    if stats["mentions"] == 0:
        print("\nNo mentions extracted. If every request failed, check network access\n"
              "and consider setting REDDIT_CLIENT_ID / REDDIT_CLIENT_SECRET for the\n"
              "OAuth path — anonymous Reddit access is aggressively rate limited.")
    return 0


def cmd_scan(args: argparse.Namespace) -> int:
    cfg = Config.load(args.config)
    if args.top:
        cfg.top_n = args.top
    screener, sources = _live_screener(cfg)

    if not args.no_ingest:
        screener.ingest(sources, limit=cfg.sources.doc_limit)

    result = screener.scan(enrich=not args.offline)

    if args.json:
        print(to_json(result, cfg.top_n))
    elif args.html:
        Path(args.html).write_text(to_html(result, cfg.top_n), encoding="utf-8")
        print(f"wrote {args.html}")
    else:
        print(render_table(result, cfg.top_n))

    if args.explain:
        for t in result.ranked[: args.explain]:
            print()
            print(render_detail(t))

    if args.size and result.ranked:
        print()
        print(render_portfolio(build_portfolio(result.ranked[: cfg.top_n], cfg.risk)))
    return 0


def cmd_demo(args: argparse.Namespace) -> int:
    """Run the whole pipeline against a generated world. No network needed."""
    from .simulation import FixtureMarketData, FixtureSource, build_world

    cfg = Config.load(args.config)
    cfg.db_path = ":memory:"
    universe = _load_universe(cfg)
    symbols = sorted(universe.symbols())
    # Scale the corpus with the universe. A fixed budget spread over a large
    # universe starves every individual name below the mention floor, which
    # makes the demo look broken when it is merely under-fed.
    budget = args.documents or max(20_000, 140 * len(symbols))
    world = build_world(
        symbols, seed=args.seed, days=180, doc_budget=budget, forward_days=15,
    )
    screener = Screener(universe, Store(":memory:"), FixtureMarketData(world), cfg)
    screener.ingest([FixtureSource(world)], limit=budget * 2)
    result = screener.scan(as_of=world.now, enrich=True)

    print(render_table(result, args.top))
    print()
    print("This is simulated data with planted signal — see how the archetypes placed:")
    ranks = {r.symbol: r.rank for r in result.ranked}
    rejected = dict(result.rejected)
    for arch in ("runner", "pump", "faded", "perennial"):
        members = world.symbols_of(arch)
        # Surfaced names first, so the interesting rows are the ones shown.
        members.sort(key=lambda s: ranks.get(s, 10_000))
        for sym in members[:4]:
            where = (
                f"rank {ranks[sym]}/{len(result.ranked)}"
                if sym in ranks
                else f"filtered ({rejected.get(sym, 'below mention floor')})"
            )
            fwd = world.forward_return(sym, 5)
            fwd_s = f"  next 5d: {fwd*100:+.1f}%" if fwd is not None else ""
            print(f"  {arch:<10} {sym:<6} {where}{fwd_s}")
        if len(members) > 4:
            print(f"  {'':<10} ... and {len(members)-4} more {arch} names")

    if args.explain and result.ranked:
        print()
        print(render_detail(result.ranked[0]))
    return 0


def cmd_backtest(args: argparse.Namespace) -> int:
    cfg = Config.load(args.config)

    if args.simulate:
        from .simulation import FixtureMarketData, FixtureSource, build_world

        universe = _load_universe(cfg)
        syms = sorted(universe.symbols())
        observations: list[Observation] = []
        budget = args.documents or max(20_000, 140 * len(syms))
        for seed in range(1, args.worlds + 1):
            world = build_world(syms, seed=seed, days=180,
                                doc_budget=budget, forward_days=15)
            screener = Screener(universe, Store(":memory:"), FixtureMarketData(world), cfg)
            screener.ingest([FixtureSource(world)], limit=budget * 2)
            result = screener.scan(as_of=world.now, enrich=True)
            for r in result.ranked:
                fwd = {h: world.forward_return(r.symbol, h) for h in DEFAULT_HORIZONS}
                fwd = {h: v for h, v in fwd.items() if v is not None}
                if fwd:
                    observations.append(
                        Observation(world.now + seed, r.symbol, r.score, r.rank, fwd)
                    )
            print(f"  world {seed}/{args.worlds}: {len(result.ranked)} survivors",
                  file=sys.stderr)
        report = evaluate(observations, slippage_bps=args.slippage)
        print(report.summary())
        print()
        print("SIMULATED DATA. The signal was planted by the generator, so these\n"
              "numbers measure whether the machinery finds signal that is known to\n"
              "exist. They are not an estimate of live edge and must not be read\n"
              "as one. For that, run `scout scan` daily for a few months and then\n"
              "`scout backtest` with no --simulate.")
        return 0

    store = Store(cfg.db_path)
    report = from_store(store, min_score=args.min_score, slippage_bps=args.slippage)
    print(report.summary())
    return 0


def cmd_stats(args: argparse.Namespace) -> int:
    cfg = Config.load(args.config)
    store = Store(cfg.db_path)
    stats = store.stats()
    print(f"database: {cfg.db_path}")
    for k, v in stats.items():
        print(f"  {k:<12} {v:,}")
    if stats["scores"] == 0:
        print("\nNo scored runs yet. `scout scan` records every run, and the\n"
              "backtest reads them back — the tool cannot evaluate itself until\n"
              "it has a history to evaluate.")
    return 0


def cmd_config(args: argparse.Namespace) -> int:
    cfg = Config.load(args.config)
    if args.write:
        cfg.save(args.write)
        print(f"wrote default config to {args.write}")
    else:
        import json
        print(json.dumps(cfg.to_dict(), indent=2))
    return 0


def cmd_prune(args: argparse.Namespace) -> int:
    cfg = Config.load(args.config)
    store = Store(cfg.db_path)
    cutoff = time.time() - args.days * 86400
    n = store.prune(cutoff)
    print(f"pruned {n} documents older than {args.days} days")
    return 0


# -- parser ---------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="scout",
        description="Social-momentum equity screener with a quantitative filter stack.",
        epilog="Start with:  scout demo   (runs everything offline on generated data)",
    )
    p.add_argument("-c", "--config", help="path to a JSON config file")
    p.add_argument("-v", "--verbose", action="store_true")
    sub = p.add_subparsers(dest="command", required=True)

    s = sub.add_parser("ingest", help="pull new documents into the store")
    s.add_argument("--limit", type=int, help="max documents per source")
    s.set_defaults(func=cmd_ingest)

    s = sub.add_parser("scan", help="ingest, score, and rank")
    s.add_argument("--no-ingest", action="store_true", help="score what is already stored")
    s.add_argument("--offline", action="store_true", help="skip market-data fetches")
    s.add_argument("--top", type=int, help="how many names to show")
    s.add_argument("--explain", type=int, metavar="N", help="print full attribution for the top N")
    s.add_argument("--size", action="store_true", help="also size a book from the results")
    s.add_argument("--json", action="store_true")
    s.add_argument("--html", metavar="PATH", help="write an HTML report")
    s.set_defaults(func=cmd_scan)

    s = sub.add_parser("demo", help="run the full pipeline on generated data, no network")
    s.add_argument("--seed", type=int, default=7)
    s.add_argument("--documents", type=int, default=0,
                   help="corpus size; 0 scales it to the universe")
    s.add_argument("--top", type=int, default=15)
    s.add_argument("--explain", action="store_true", help="show attribution for the top name")
    s.set_defaults(func=cmd_demo)

    s = sub.add_parser("backtest", help="measure whether the score predicts anything")
    s.add_argument("--simulate", action="store_true", help="use generated worlds instead of stored history")
    s.add_argument("--worlds", type=int, default=10)
    s.add_argument("--documents", type=int, default=0,
                   help="corpus size per world; 0 scales it to the universe")
    s.add_argument("--min-score", type=float, default=0.0)
    s.add_argument("--slippage", type=float, default=60.0,
                   help="round-trip cost in bps applied to every return (default 60)")
    s.set_defaults(func=cmd_backtest)

    s = sub.add_parser("stats", help="what is in the database")
    s.set_defaults(func=cmd_stats)

    s = sub.add_parser("config", help="show or write configuration")
    s.add_argument("--write", metavar="PATH", help="write the effective config to a file")
    s.set_defaults(func=cmd_config)

    s = sub.add_parser("prune", help="drop old documents")
    s.add_argument("--days", type=int, default=45)
    s.set_defaults(func=cmd_prune)

    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    _setup_logging(args.verbose)
    try:
        return args.func(args)
    except KeyboardInterrupt:
        print("\ninterrupted", file=sys.stderr)
        return 130
    except FileNotFoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
