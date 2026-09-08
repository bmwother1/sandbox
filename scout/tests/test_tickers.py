import unittest

from scout.nlp.tickers import TickerExtractor
from scout.universe import Universe


class TestTickerExtraction(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ex = TickerExtractor(Universe.bundled())

    def symbols(self, text):
        return {m.symbol for m in self.ex.extract(text)}

    def test_cashtags_are_unconditional(self):
        self.assertEqual(self.symbols("$GME to the moon"), {"GME"})
        for m in self.ex.extract("$GME"):
            self.assertEqual(m.confidence, 1.0)

    def test_unambiguous_bare_symbols_are_found(self):
        self.assertEqual(self.symbols("AAPL MSFT NVDA are ALL up today"), {"AAPL", "MSFT", "NVDA"})

    def test_english_words_are_not_tickers_without_context(self):
        # The single most important behaviour in this module. Without it the
        # scanner reports that the internet is very bullish on ALL and ONE.
        self.assertEqual(self.symbols("the open door was blue and one of them left"), set())
        self.assertEqual(self.symbols("sold ALL my stuff, ONE more thing"), {"ALL", "ONE"} & set())

    def test_ambiguous_symbol_resolves_with_financial_context(self):
        self.assertIn("OPEN", self.symbols("OPEN is my favorite housing play, bought at 2.50"))
        self.assertIn("SPY", self.symbols("open interest is massive on SPY"))

    def test_option_syntax_alone_is_sufficient_context(self):
        self.assertIn("TSLA", self.symbols("TSLA 250c 4/19 printing"))

    def test_all_caps_post_yields_no_ambiguous_symbols(self):
        # In a shouting post, capitalization carries no information, so "NOW"
        # and "ON" must not resolve.
        got = self.symbols("WHY IS EVERYONE SO BEARISH ON AMD RIGHT NOW SERIOUSLY")
        self.assertIn("AMD", got)
        self.assertNotIn("NOW", got)
        self.assertNotIn("ON", got)

    def test_company_names_in_prose_resolve(self):
        self.assertIn("PLTR", self.symbols("I think Palantir is undervalued here"))
        self.assertIn("RKLB", self.symbols("Rocket Lab landed another contract"))

    def test_company_name_matching_respects_word_boundaries(self):
        # "Opendoor" must not be found inside "the open door".
        self.assertNotIn("OPEN", self.symbols("the open door was blue"))
        self.assertNotIn("TTWO", self.symbols("take two of those pills and call me"))

    def test_generic_company_name_needs_context(self):
        self.assertNotIn("TTWO", self.symbols("take two and lie down"))
        self.assertIn("TTWO", self.symbols("Take-Two earnings beat, buying shares"))

    def test_hard_stopwords_never_resolve(self):
        for junk in ("YOLO", "FOMC", "CPI", "ATH", "DCA", "IPO"):
            self.assertEqual(self.symbols(f"{junk} is wild"), set(), junk)

    def test_deduplicates_to_highest_confidence(self):
        found = self.ex.extract("GME is fine but $GME is better")
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].confidence, 1.0)

    def test_empty_and_garbage_input(self):
        self.assertEqual(self.ex.extract(""), [])
        self.assertEqual(self.ex.extract("!!!! ???? 12345"), [])


if __name__ == "__main__":
    unittest.main()
