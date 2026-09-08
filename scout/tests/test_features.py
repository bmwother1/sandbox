import unittest

from scout.features import BASELINE_SKIP_HOURS, market_features, social_features
from scout.market.base import Bar
from scout.store import Mention

NOW = 1_800_000_000.0
HOUR = 3600.0


def mention(sym, hours_ago, weight=1.0, author="u", venue="wsb", stance=0.5, text="body text here"):
    return Mention(
        document_id=f"{sym}-{hours_ago}-{author}-{weight}",
        symbol=sym, created_utc=NOW - hours_ago * HOUR, venue=venue, author=author,
        confidence=1.0, weight=weight, polarity=stance, stance=stance,
        informed=True, text=text, author_age_days=500.0,
    )


def bars(closes, volumes=None, start_price=None):
    vols = volumes or [1_000_000.0] * len(closes)
    out = []
    for i, (c, v) in enumerate(zip(closes, vols, strict=True)):
        out.append(Bar(f"2026-01-{i+1:02d}", c * 0.99, c * 1.02, c * 0.97, c, v))
    return out


class TestSocialFeatures(unittest.TestCase):
    def test_no_mentions_is_all_zero_not_an_error(self):
        f = social_features("XYZ", [], NOW)
        self.assertEqual(f.mentions_24h, 0.0)
        self.assertEqual(f.mention_z, 0.0)

    def test_baseline_excludes_the_recent_window(self):
        """The event must not be allowed into its own baseline.

        A spike confined to the last few hours should leave the baseline rate
        untouched — otherwise the spike inflates the very standard it is being
        measured against and the z-score silently collapses toward zero.
        """
        quiet = [mention("A", h, author=f"u{h}") for h in range(int(BASELINE_SKIP_HOURS), 400, 6)]
        spike = [mention("A", 1, author=f"s{i}") for i in range(60)]

        without = social_features("A", quiet, NOW)
        with_spike = social_features("A", quiet + spike, NOW)

        self.assertAlmostEqual(without.baseline_rate, with_spike.baseline_rate, places=9)
        self.assertGreater(with_spike.mention_z, 5.0)

    def test_velocity_ratio_finite_for_never_mentioned_name(self):
        f = social_features("NEW", [mention("NEW", 0.5)], NOW)
        self.assertTrue(f.velocity_ratio < 1e6)
        self.assertGreater(f.velocity_ratio, 0)

    def test_novelty_high_for_normally_silent_name(self):
        silent = social_features("Q", [mention("Q", 1) for _ in range(5)], NOW)
        chatty = social_features(
            "P", [mention("P", h, author=f"u{h}") for h in range(1, 400)], NOW
        )
        self.assertGreater(silent.novelty, chatty.novelty)

    def test_author_dispersion_detects_a_single_voice(self):
        one_guy = social_features("B", [mention("B", 1, author="same") for _ in range(20)], NOW)
        a_crowd = social_features("C", [mention("C", 1, author=f"u{i}") for i in range(20)], NOW)
        self.assertLess(one_guy.author_dispersion, 0.2)
        self.assertGreater(a_crowd.author_dispersion, 0.9)

    def test_acceleration_positive_when_rate_is_still_rising(self):
        rising = [mention("R", 0.5, author=f"a{i}") for i in range(20)]
        rising += [mention("R", 4, author=f"b{i}") for i in range(6)]
        rising += [mention("R", 9, author=f"c{i}") for i in range(2)]
        self.assertGreater(social_features("R", rising, NOW).acceleration, 0)

    def test_venue_breadth_rewards_spreading(self):
        one = social_features(
            "O", [mention("O", 1, author=f"u{i}", venue="wsb") for i in range(20)], NOW
        )
        many = social_features(
            "M",
            [mention("M", 1, author=f"u{i}", venue=f"sub{i%5}") for i in range(20)],
            NOW,
        )
        self.assertGreater(many.venue_breadth, one.venue_breadth)


class TestMarketFeatures(unittest.TestCase):
    def test_insufficient_history_is_flagged_not_faked(self):
        f = market_features("X", bars([10.0] * 5))
        self.assertFalse(f.has_data)

    def test_rvol_measures_volume_against_its_own_median(self):
        vols = [1_000_000.0] * 40 + [5_000_000.0]
        f = market_features("X", bars([10.0] * 41, vols))
        self.assertTrue(f.has_data)
        self.assertAlmostEqual(f.rvol, 5.0, places=6)

    def test_momentum_horizons(self):
        closes = [10.0] * 30 + [11.0, 12.0, 13.0, 14.0, 15.0]
        f = market_features("X", bars(closes))
        self.assertAlmostEqual(f.mom_1d, 15 / 14 - 1, places=6)
        self.assertAlmostEqual(f.mom_5d, 15 / 10 - 1, places=6)

    def test_dist_52w_high_is_negative_below_the_high(self):
        closes = [10.0] * 20 + [50.0] + [20.0] * 20
        f = market_features("X", bars(closes))
        self.assertLess(f.dist_52w_high, 0)

    def test_compression_higher_for_a_tight_recent_range(self):
        # Identical long-range history; the two differ only in whether the
        # most recent ten sessions are still swinging or have gone quiet.
        history = [10.0, 40.0] * 25
        still_swinging = market_features("W", bars(history + [10.0, 40.0] * 5))
        gone_quiet = market_features("T", bars(history + [25.0] * 10))
        self.assertGreater(gone_quiet.compression, still_swinging.compression)

    def test_range_position_reads_close_within_the_day(self):
        strong = Bar("2026-01-01", 10, 12, 9.9, 11.95, 1e6)
        weak = Bar("2026-01-01", 10, 12, 9.9, 10.0, 1e6)
        self.assertGreater(strong.range_position, 0.9)
        self.assertLess(weak.range_position, 0.1)

    def test_zero_range_bar_does_not_divide_by_zero(self):
        flat = Bar("2026-01-01", 10, 10, 10, 10, 1e6)
        self.assertEqual(flat.range_position, 0.5)


if __name__ == "__main__":
    unittest.main()
