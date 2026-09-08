import unittest

from scout.util.stats import (
    ewma,
    herfindahl,
    mad,
    max_drawdown,
    median,
    rank_normalize,
    robust_z,
    sharpe,
    slope,
    spearman,
    t_stat,
    winsorize,
    zscore,
)


class TestStats(unittest.TestCase):
    def test_empty_inputs_are_total(self):
        """Degenerate input must return a value, not raise. A screener that
        dies on a ticker with no history is useless in production."""
        for fn in (median, mad, lambda xs: ewma(xs, 3)):
            self.assertEqual(fn([]), 0.0)
        self.assertEqual(zscore(1.0, []), 0.0)
        self.assertEqual(robust_z(1.0, []), 0.0)
        self.assertEqual(rank_normalize([]), [])
        self.assertEqual(spearman([], []), 0.0)

    def test_robust_z_survives_a_prior_outlier(self):
        # A single earlier spike in the baseline destroys the plain z-score's
        # ability to see the next one. This is the whole reason robust_z exists.
        baseline = [1, 2, 1, 3, 2, 1, 40, 2, 1, 2]
        self.assertLess(zscore(50, baseline), 5.0)
        self.assertGreater(robust_z(50, baseline), 20.0)

    def test_robust_z_degenerate_baseline_is_bounded(self):
        # An all-zero baseline has zero MAD; the result must stay finite.
        z = robust_z(5.0, [0.0] * 20)
        self.assertTrue(0 < z <= 10.0)
        self.assertEqual(robust_z(0.0, [0.0] * 20), 0.0)

    def test_rank_normalize_spans_unit_interval_with_ties_averaged(self):
        self.assertEqual(rank_normalize([5, 1, 3, 3, 9]), [0.75, 0.0, 0.375, 0.375, 1.0])
        self.assertEqual(rank_normalize([4]), [0.5])

    def test_spearman_is_rank_based(self):
        # Monotone but wildly non-linear: Spearman sees 1.0, Pearson would not.
        self.assertAlmostEqual(spearman([1, 2, 3, 4], [1, 10, 1000, 1e6]), 1.0)
        self.assertAlmostEqual(spearman([1, 2, 3, 4], [4, 3, 2, 1]), -1.0)

    def test_herfindahl_measures_concentration(self):
        self.assertAlmostEqual(herfindahl([1, 1, 1, 1]), 0.25)
        self.assertAlmostEqual(herfindahl([10, 0, 0]), 1.0)
        self.assertAlmostEqual(herfindahl([]), 1.0)

    def test_ewma_weights_recent_points_most(self):
        self.assertGreater(ewma([0, 0, 0, 10], halflife=1), ewma([10, 0, 0, 0], halflife=1))

    def test_slope_detects_direction(self):
        self.assertGreater(slope([1, 2, 3, 4]), 0)
        self.assertLess(slope([4, 3, 2, 1]), 0)
        self.assertEqual(slope([5]), 0.0)

    def test_winsorize_clips_both_tails(self):
        out = winsorize([-100, 1, 2, 3, 4, 5, 900], limit=0.15)
        self.assertEqual(max(out), 5)
        self.assertEqual(min(out), 1)

    def test_max_drawdown_is_positive_fraction(self):
        self.assertAlmostEqual(max_drawdown([100, 120, 90, 130, 80]), (130 - 80) / 130)
        self.assertEqual(max_drawdown([1, 2, 3]), 0.0)

    def test_t_stat_scales_with_sample_size(self):
        small = t_stat([0.05] * 4 + [-0.01])
        large = t_stat(([0.05] * 4 + [-0.01]) * 10)
        self.assertGreater(large, small)

    def test_sharpe_zero_variance_is_zero_not_infinite(self):
        self.assertEqual(sharpe([0.01] * 10), 0.0)


if __name__ == "__main__":
    unittest.main()
