"""End-to-end tests against generated worlds with known ground truth.

These are the tests that would catch a regression nobody else would: the unit
tests all still pass when the composite quietly stops ranking anything usefully.
Only running the whole thing against data whose answer is known catches that.

The worlds are seeded, so failures are reproducible. Several seeds are used
because a screener that only works on one arrangement of the data is not
working.
"""

import unittest

from scout.backtest import DEFAULT_HORIZONS, Observation, evaluate
from scout.config import Config
from scout.screen import Screener
from scout.simulation import FixtureMarketData, FixtureSource, build_world
from scout.store import Store
from scout.universe import Universe

SEEDS = (3, 7, 11)
UNIVERSE_SIZE = 160


def run_world(seed):
    universe = Universe.bundled()
    symbols = sorted(universe.symbols())[:UNIVERSE_SIZE]
    world = build_world(symbols, seed=seed, days=180, doc_budget=24_000, forward_days=15)
    screener = Screener(universe, Store(":memory:"), FixtureMarketData(world), Config())
    screener.ingest([FixtureSource(world)], limit=60_000)
    return world, screener.scan(as_of=world.now, enrich=True)


class TestPipelineEndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runs = [run_world(s) for s in SEEDS]

    def test_scan_produces_ranked_survivors(self):
        for _world, result in self.runs:
            self.assertGreater(len(result.ranked), 3)
            self.assertGreater(result.n_mentions, 1000)
            self.assertEqual([r.rank for r in result.ranked],
                             list(range(1, len(result.ranked) + 1)))

    def test_planted_runners_dominate_the_top_of_the_list(self):
        """The core claim. If this fails the tool is not doing its job."""
        hits = 0
        for world, result in self.runs:
            top5 = [r.symbol for r in result.ranked[:5]]
            hits += sum(1 for s in top5 if world.archetype(s) == "runner")
        # 15 top-5 slots across three worlds; runners are ~4% of the universe,
        # so chance alone would place well under one.
        self.assertGreaterEqual(hits, 6, f"only {hits}/15 top-5 slots were planted runners")

    def test_bot_pumps_never_reach_the_top(self):
        for world, result in self.runs:
            top10 = [r.symbol for r in result.ranked[:10]]
            pumps = [s for s in top10 if world.archetype(s) == "pump"]
            self.assertEqual(pumps, [], f"manufactured names surfaced: {pumps}")

    def test_already_run_names_are_pushed_down(self):
        """A 'faded' name has high attention and no move left. If these rank
        highly the lateness penalty has stopped working."""
        for world, result in self.runs:
            n = len(result.ranked)
            if n < 8:
                continue
            faded_ranks = [r.rank for r in result.ranked if world.archetype(r.symbol) == "faded"]
            if not faded_ranks:
                continue
            self.assertGreater(
                min(faded_ranks), 1,
                "an already-extended name took the top slot",
            )

    def test_perennial_mega_caps_do_not_win_on_raw_volume(self):
        """The control. These names have by far the most mentions; a model
        using counts rather than surprise would rank them first."""
        for world, result in self.runs:
            top3 = [r.symbol for r in result.ranked[:3]]
            self.assertEqual([s for s in top3 if world.archetype(s) == "perennial"], [])

    def test_score_predicts_forward_return(self):
        observations = []
        for world, result in self.runs:
            for r in result.ranked:
                fwd = {h: world.forward_return(r.symbol, h) for h in DEFAULT_HORIZONS}
                fwd = {h: v for h, v in fwd.items() if v is not None}
                if fwd:
                    observations.append(Observation(world.now, r.symbol, r.score, r.rank, fwd))
        report = evaluate(observations)
        self.assertGreater(len(observations), 20)
        five_day = next(h for h in report.horizons if h.horizon == 5)
        self.assertGreater(five_day.ic, 0.10, f"IC collapsed to {five_day.ic:+.3f}")
        self.assertGreater(five_day.spread, 0.0)

    def test_gate_rejections_all_carry_reasons(self):
        for _, result in self.runs:
            for symbol, reason in result.rejected:
                self.assertTrue(symbol and reason, "a rejection was recorded without a reason")

    def test_scan_is_deterministic_for_a_seed(self):
        _, first = run_world(3)
        _, second = run_world(3)
        self.assertEqual([r.symbol for r in first.ranked], [r.symbol for r in second.ranked])
        self.assertEqual([r.score for r in first.ranked], [r.score for r in second.ranked])


class TestSimulationInvariants(unittest.TestCase):
    def test_visible_bars_never_leak_the_future(self):
        """Point-in-time correctness. If the fixture provider hands the screener
        a bar from after `now`, every backtest number above is meaningless."""
        world = build_world(sorted(Universe.bundled().symbols())[:40], seed=5, forward_days=15)
        provider = FixtureMarketData(world)
        for symbol in list(world.bars)[:10]:
            full = world.bars[symbol]
            served = provider.history(symbol, days=1000)
            self.assertLess(len(served), len(full))
            self.assertEqual(served[-1].date, full[world.now_index].date)

    def test_runners_have_positive_expected_forward_return(self):
        """Sanity check on the generator itself: if planted runners do not
        actually go up, the integration tests above prove nothing."""
        from scout.util.stats import mean

        rets = []
        for seed in SEEDS:
            world = build_world(sorted(Universe.bundled().symbols())[:120], seed=seed, forward_days=15)
            for sym in world.symbols_of("runner"):
                r = world.forward_return(sym, 10)
                if r is not None:
                    rets.append(r)
        self.assertGreater(mean(rets), 0.05)


if __name__ == "__main__":
    unittest.main()
