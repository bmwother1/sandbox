import unittest

from scout.config import RiskConfig
from scout.risk import build_portfolio, size_position
from scout.scoring import ScoredTicker
from tests.test_scoring import make


def ticker(sym, score=80.0, **kw):
    return ScoredTicker(symbol=sym, score=score, features=make(sym, **kw))


class TestSizing(unittest.TestCase):
    def setUp(self):
        self.cfg = RiskConfig(account_equity=100_000.0)

    def test_risk_per_trade_is_respected(self):
        pos = size_position(ticker("A", atr=0.05, price=20.0, dvol=1e9), self.cfg)
        self.assertIsNotNone(pos)
        # Risk to the stop should not exceed the configured fraction of equity.
        self.assertLessEqual(pos.risk_dollars, 100_000 * self.cfg.risk_per_trade * 1.02)

    def test_volatile_names_get_smaller_positions(self):
        calm = size_position(ticker("C", atr=0.03), self.cfg)
        wild = size_position(ticker("W", atr=0.20), self.cfg)
        self.assertLess(wild.notional, calm.notional)

    def test_liquidity_binds_on_thin_names(self):
        thin = size_position(ticker("T", dvol=300_000.0, atr=0.03), self.cfg)
        self.assertEqual(thin.binding_constraint, "liquidity")
        self.assertLessEqual(thin.notional, 300_000.0 * self.cfg.max_adv_participation * 1.01)

    def test_concentration_cap_binds_on_calm_liquid_names(self):
        pos = size_position(ticker("L", atr=0.005, dvol=5e9), self.cfg)
        self.assertLessEqual(pos.pct_equity, self.cfg.max_position_pct * 1.01)

    def test_degenerate_inputs_return_none(self):
        self.assertIsNone(size_position(ticker("Z", price=0.0), self.cfg))
        self.assertIsNone(size_position(ticker("Z", atr=0.0), self.cfg))
        self.assertIsNone(size_position(ticker("Z", has_data=False), self.cfg))


class TestPortfolio(unittest.TestCase):
    def setUp(self):
        self.cfg = RiskConfig(account_equity=100_000.0, max_positions=4)

    def test_position_count_is_capped(self):
        book = build_portfolio([ticker(f"S{i}") for i in range(10)], self.cfg)
        self.assertEqual(len(book.positions), 4)
        self.assertTrue(any("position count" in r for _, r in book.skipped))

    def test_gross_exposure_is_capped(self):
        cfg = RiskConfig(account_equity=100_000.0, max_positions=20,
                         max_gross_exposure=0.5, max_position_pct=0.5)
        book = build_portfolio([ticker(f"S{i}", atr=0.01, dvol=5e9) for i in range(20)], cfg)
        self.assertLessEqual(book.gross_exposure, 100_000 * 0.5 * 1.01)

    def test_sector_concentration_is_limited(self):
        names = [ticker(f"S{i}") for i in range(6)]
        sectors = {f"S{i}": "Tech" for i in range(6)}
        book = build_portfolio(names, RiskConfig(max_positions=10), sectors, max_per_sector=2)
        self.assertEqual(len(book.positions), 2)
        self.assertTrue(any("sector" in r for _, r in book.skipped))

    def test_total_risk_stays_small_relative_to_equity(self):
        book = build_portfolio([ticker(f"S{i}") for i in range(4)], self.cfg)
        self.assertLess(book.total_risk / book.equity, 0.05)


if __name__ == "__main__":
    unittest.main()
