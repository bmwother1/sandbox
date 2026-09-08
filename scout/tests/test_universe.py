import dataclasses
import tempfile
import unittest
from pathlib import Path

from scout.config import Config, Gates
from scout.universe import AMBIGUOUS_SYMBOLS, HARD_STOPWORDS, Universe


class TestUniverse(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.u = Universe.bundled()

    def test_bundled_universe_is_populated_and_unique(self):
        self.assertGreater(len(self.u), 300)
        self.assertEqual(len(self.u.symbols()), len(self.u))

    def test_no_placeholder_rows_survived(self):
        for sym in self.u.symbols():
            sec = self.u.get(sym)
            self.assertNotIn("placeholder", sec.name.lower())
            self.assertTrue(sec.name.strip(), f"{sym} has no name")

    def test_membership_is_case_insensitive(self):
        self.assertIn("pltr", self.u)
        self.assertEqual(self.u.get("pltr").symbol, "PLTR")

    def test_company_names_resolve_including_dropped_qualifiers(self):
        cases = {
            "Palantir": "PLTR", "Rocket Lab": "RKLB", "rocket lab usa": "RKLB",
            "SoundHound": "SOUN", "Beyond Meat": "BYND", "Advanced Micro Devices": "AMD",
        }
        for phrase, expected in cases.items():
            self.assertEqual(self.u.resolve_name(phrase), expected, phrase)

    def test_ambiguity_flags_words_but_keeps_them_tradable(self):
        # Ambiguous symbols must stay in the universe — "$AI" and "puts on OPEN"
        # are real, and dropping them would blind the scanner to real runners.
        self.assertTrue(self.u.is_ambiguous("OPEN"))
        self.assertIn("OPEN", self.u)
        self.assertTrue(self.u.is_ambiguous("AI"))
        self.assertIn("AI", self.u)
        self.assertFalse(self.u.is_ambiguous("PLTR"))

    def test_stopwords_and_ambiguous_sets_are_disjoint_in_intent(self):
        # A hard stopword is never a symbol; it must not also be listed as a
        # merely-ambiguous one, or the two rules would contradict each other.
        overlap = AMBIGUOUS_SYMBOLS & HARD_STOPWORDS
        self.assertEqual(overlap, frozenset(), f"listed in both sets: {sorted(overlap)}")

    def test_csv_loading_with_a_full_listing(self):
        csv = "symbol,name,exchange,sector\nZZZZ,Zeta Corp,NYSE,Tech\n123,Bad Row,,\nQQ,Q Co,,\n"
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "u.csv"
            p.write_text(csv, encoding="utf-8")
            u = Universe.from_csv(p)
        self.assertIn("ZZZZ", u)
        self.assertIn("QQ", u)
        self.assertNotIn("123", u)  # non-alphabetic symbols are not equities


class TestConfig(unittest.TestCase):
    def test_defaults_are_sane(self):
        cfg = Config()
        self.assertGreater(cfg.gates.min_dollar_volume_20d, 0)
        self.assertAlmostEqual(
            sum(dataclasses.asdict(cfg.weights.normalized()).values()), 1.0, places=6
        )

    def test_partial_overlay_keeps_other_defaults(self):
        cfg = Config().merged({"gates": {"min_price": 5.0}, "top_n": 3})
        self.assertEqual(cfg.gates.min_price, 5.0)
        self.assertEqual(cfg.top_n, 3)
        self.assertEqual(cfg.gates.min_unique_authors, Gates().min_unique_authors)

    def test_roundtrip_through_a_file(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "c.json"
            cfg = Config().merged({"gates": {"min_price": 3.5}})
            cfg.save(p)
            self.assertEqual(Config.load(p).gates.min_price, 3.5)

    def test_missing_config_file_is_an_explicit_error(self):
        with self.assertRaises(FileNotFoundError):
            Config.load("/nonexistent/path/to/config.json")

    def test_no_config_path_returns_defaults(self):
        self.assertEqual(Config.load(None).top_n, Config().top_n)


if __name__ == "__main__":
    unittest.main()
