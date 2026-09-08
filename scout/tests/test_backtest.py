import unittest

from scout.backtest import Observation, evaluate, forward_returns_from_bars
from scout.market.base import Bar


def obs(score, r5, as_of=0.0, sym="X"):
    return Observation(as_of, sym, score, 0, {1: r5 / 5, 3: r5 * 0.6, 5: r5, 10: r5 * 1.2})


class TestForwardReturns(unittest.TestCase):
    def setUp(self):
        self.bars = [Bar(f"2026-01-{i+1:02d}", 10, 10, 10, 10.0 + i, 1e6) for i in range(20)]

    def test_measured_from_the_signal_day(self):
        fwd = forward_returns_from_bars(self.bars, "2026-01-05", horizons=(1, 5))
        self.assertAlmostEqual(fwd[1], 15 / 14 - 1)
        self.assertAlmostEqual(fwd[5], 19 / 14 - 1)

    def test_uses_the_last_bar_at_or_before_the_date(self):
        # A weekend or holiday date must fall back to the prior session.
        fwd = forward_returns_from_bars(self.bars, "2026-01-05T23:59", horizons=(1,))
        self.assertTrue(fwd)

    def test_horizons_past_the_end_are_omitted_not_faked(self):
        fwd = forward_returns_from_bars(self.bars, "2026-01-19", horizons=(1, 10))
        self.assertIn(1, fwd)
        self.assertNotIn(10, fwd)

    def test_date_before_all_bars_returns_nothing(self):
        self.assertEqual(forward_returns_from_bars(self.bars, "2025-01-01"), {})

    def test_empty_bars(self):
        self.assertEqual(forward_returns_from_bars([], "2026-01-01"), {})


class TestEvaluate(unittest.TestCase):
    def test_no_observations_is_reported_not_crashed(self):
        report = evaluate([])
        self.assertEqual(report.n_observations, 0)
        self.assertTrue(report.notes)

    def test_perfect_signal_gives_high_ic(self):
        data = [obs(float(i), i / 100.0) for i in range(30)]
        stats = next(h for h in evaluate(data).horizons if h.horizon == 5)
        self.assertAlmostEqual(stats.ic, 1.0, places=6)
        self.assertGreater(stats.spread, 0)

    def test_inverted_signal_gives_negative_ic(self):
        data = [obs(float(i), -i / 100.0) for i in range(30)]
        stats = next(h for h in evaluate(data).horizons if h.horizon == 5)
        self.assertLess(stats.ic, -0.9)

    def test_slippage_reduces_every_return(self):
        data = [obs(float(i), 0.10) for i in range(30)]
        gross = next(h for h in evaluate(data).horizons if h.horizon == 5)
        net = next(h for h in evaluate(data, slippage_bps=100).horizons if h.horizon == 5)
        self.assertAlmostEqual(gross.mean_return - net.mean_return, 0.01, places=6)

    def test_hit_rate_and_extremes_are_reported(self):
        data = [obs(float(i), 0.10 if i % 2 else -0.10) for i in range(30)]
        stats = next(h for h in evaluate(data).horizons if h.horizon == 5)
        self.assertAlmostEqual(stats.hit_rate, 0.5, places=2)
        self.assertAlmostEqual(stats.best, 0.10, places=6)
        self.assertAlmostEqual(stats.worst, -0.10, places=6)

    def test_quintile_buckets_are_produced_when_there_is_enough_data(self):
        report = evaluate([obs(float(i), i / 100.0) for i in range(40)])
        self.assertIn(5, report.buckets)
        means = [r[2] for r in report.buckets[5]]
        # Q1 holds the highest scores, so it should carry the highest return.
        self.assertEqual(means, sorted(means, reverse=True))

    def test_summary_renders(self):
        text = evaluate([obs(float(i), i / 100.0) for i in range(40)]).summary()
        self.assertIn("IC=", text)
        self.assertIn("quintile", text)


if __name__ == "__main__":
    unittest.main()
