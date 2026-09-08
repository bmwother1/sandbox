import unittest

from scout.config import Config, Gates
from scout.features import FeatureSet, MarketFeatures, SocialFeatures
from scout.scoring import apply_gates, score_universe


def make(sym, **kw):
    s = SocialFeatures(
        symbol=sym,
        mentions_24h=kw.get("mentions", 50.0),
        mention_z=kw.get("z", 5.0),
        velocity_ratio=kw.get("velocity", 20.0),
        acceleration=kw.get("accel", 1.0),
        novelty=kw.get("novelty", 0.9),
        unique_authors=kw.get("authors", 30),
        author_dispersion=kw.get("dispersion", 0.9),
        venue_breadth=kw.get("breadth", 0.7),
        informed_ratio=kw.get("informed", 0.6),
        stance_mean=kw.get("stance", 0.4),
        spam_score=kw.get("spam", 0.1),
    )
    m = MarketFeatures(
        symbol=sym,
        price=kw.get("price", 12.0),
        dollar_volume_20d=kw.get("dvol", 20_000_000.0),
        rvol=kw.get("rvol", 3.0),
        rvol_z=kw.get("rvolz", 2.0),
        mom_1d=kw.get("mom1", 0.03),
        mom_5d=kw.get("mom5", 0.05),
        mom_20d=kw.get("mom20", 0.05),
        dist_52w_high=kw.get("dist", -0.2),
        atr_pct=kw.get("atr", 0.05),
        range_position=kw.get("rangepos", 0.8),
        illiquidity=kw.get("illiq", 0.5),
        compression=kw.get("compression", 0.5),
        market_cap=kw.get("mcap", 1e9),
        short_percent_float=kw.get("si", 0.1),
        has_data=kw.get("has_data", True),
    )
    return FeatureSet(sym, s, m)


class TestGates(unittest.TestCase):
    def test_each_gate_rejects_with_a_stated_reason(self):
        cases = {
            "CHEAP": (make("CHEAP", price=0.40), "price"),
            "THIN": (make("THIN", dvol=100_000.0), "illiquid"),
            "QUIET": (make("QUIET", mentions=2.0), "mentions"),
            "SOLO": (make("SOLO", authors=1), "authors"),
            "BOTS": (make("BOTS", spam=0.9), "spam"),
            "ONEGUY": (make("ONEGUY", dispersion=0.05), "dispersion"),
            "HUGE": (make("HUGE", mcap=9e11), "market cap"),
            "RAN": (make("RAN", mom20=3.0), "already"),
            "NODATA": (make("NODATA", has_data=False), "price history"),
        }
        for sym, (fs, expected) in cases.items():
            result = apply_gates([fs], Gates())
            self.assertEqual(len(result.rejected), 1, f"{sym} should be rejected")
            self.assertIn(expected, result.rejected[0][1], f"{sym}: {result.rejected[0][1]}")

    def test_a_clean_name_passes(self):
        result = apply_gates([make("GOOD")], Gates())
        self.assertEqual(len(result.passed), 1)
        self.assertEqual(result.rejected, [])


class TestScoring(unittest.TestCase):
    def test_ranks_are_dense_and_ordered(self):
        ranked, _ = score_universe([make(f"S{i}", z=float(i)) for i in range(10)], Config())
        self.assertEqual([r.rank for r in ranked], list(range(1, 11)))
        self.assertEqual(ranked, sorted(ranked, key=lambda r: -r.score))

    def test_lateness_penalty_demotes_a_name_that_already_ran(self):
        """The most expensive failure mode: a name scores well on attention
        precisely because it already moved."""
        early = make("EARLY", mom20=0.05, mom5=0.02)
        late = make("LATE", mom20=1.20, mom5=0.60)
        ranked, _ = score_universe([early, late], Config())
        by_sym = {r.symbol: r for r in ranked}
        self.assertLess(by_sym["LATE"].score, by_sym["EARLY"].score)
        self.assertLess(by_sym["LATE"].penalties["lateness"], 0.75)
        self.assertTrue(any("extended" in n for n in by_sym["LATE"].notes))

    def test_spam_below_the_gate_still_costs(self):
        clean = make("CLEAN", spam=0.05)
        murky = make("MURKY", spam=0.50)
        ranked, _ = score_universe([clean, murky], Config())
        by_sym = {r.symbol: r for r in ranked}
        self.assertLess(by_sym["MURKY"].penalties["quality"], 1.0)

    def test_score_is_bounded_and_attributed(self):
        ranked, _ = score_universe([make("A"), make("B", z=99.0)], Config())
        for r in ranked:
            self.assertGreaterEqual(r.score, 0.0)
            self.assertLessEqual(r.score, 100.0)
            self.assertEqual(set(r.category_scores), {"attention", "crowd_quality", "confirmation", "setup"})
            self.assertIn(r.band, ("strong", "actionable", "watch", "weak"))

    def test_everything_rejected_returns_empty_not_an_error(self):
        ranked, rejected = score_universe([make("X", price=0.01)], Config())
        self.assertEqual(ranked, [])
        self.assertEqual(len(rejected), 1)

    def test_weights_are_normalized(self):
        cfg = Config()
        cfg.weights.attention = 10.0  # deliberately unnormalized
        ranked, _ = score_universe([make("A"), make("B", z=1.0)], cfg)
        self.assertTrue(all(0 <= r.score <= 100 for r in ranked))


if __name__ == "__main__":
    unittest.main()
