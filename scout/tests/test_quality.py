import unittest

from scout.nlp.quality import AuthorProfile, crowd_integrity, document_weight, duplicate_ratio


class TestDocumentWeight(unittest.TestCase):
    def test_established_author_outweighs_a_throwaway(self):
        good = document_weight(AuthorProfile("a", 900, 9000), 240, 60, "x" * 600)
        bot = document_weight(AuthorProfile("b", 2, 3), 0, 0, "buy now dm me")
        self.assertGreater(good, bot * 10)

    def test_unknown_metadata_is_neutral_not_penalized(self):
        """Comment endpoints often omit account age. Treating unknown as bad
        would encode which API was used rather than how credible the author is."""
        unknown = document_weight(AuthorProfile("u", None, None), 10, 2, "a" * 100)
        known_good = document_weight(AuthorProfile("u", 900, 9000), 10, 2, "a" * 100)
        self.assertGreater(unknown, known_good * 0.6)

    def test_promotional_text_is_crushed(self):
        normal = document_weight(AuthorProfile("u", 900, 9000), 10, 2, "I like the margins here")
        promo = document_weight(AuthorProfile("u", 900, 9000), 10, 2, "join our discord for free alerts")
        self.assertLess(promo, normal * 0.3)

    def test_weight_is_bounded(self):
        huge = document_weight(AuthorProfile("u", 5000, 10**9), 10**7, 10**6, "x" * 10000)
        self.assertLessEqual(huge, 3.0)
        self.assertGreaterEqual(document_weight(AuthorProfile("[deleted]", 0, 0), -50, 0, ""), 0.05)


class TestDuplicateDetection(unittest.TestCase):
    def test_copypasta_is_detected(self):
        self.assertGreater(duplicate_ratio(["the exact same sentence over and over again"] * 10), 0.9)

    def test_varied_text_is_not(self):
        texts = [f"I like this company for reason number {i} and the margins look fine" for i in range(10)]
        self.assertLess(duplicate_ratio(texts), 0.2)

    def test_short_and_empty_inputs(self):
        self.assertEqual(duplicate_ratio([]), 0.0)
        self.assertEqual(duplicate_ratio(["one"]), 0.0)


class TestCrowdIntegrity(unittest.TestCase):
    def test_organic_and_manufactured_separate_cleanly(self):
        organic = crowd_integrity(
            [AuthorProfile(f"u{i}", 800, 5000) for i in range(30)],
            [f"I like this company because of reason {i} and margins look fine" for i in range(30)],
            ["wallstreetbets"] * 10 + ["stocks"] * 10 + ["investing"] * 10,
        )
        pump = crowd_integrity(
            [AuthorProfile(f"bot{i%3}", 4, 12) for i in range(30)],
            ["$XYZ TO THE MOON BUY NOW join our discord"] * 30,
            ["pennystocks"] * 30,
        )
        self.assertLess(organic.spam_score, 0.15)
        self.assertGreater(pump.spam_score, 0.7)
        self.assertGreater(organic.author_dispersion, 0.9)
        self.assertLess(pump.author_dispersion, 0.2)

    def test_a_handful_of_accounts_is_manufactured_regardless(self):
        c = crowd_integrity(
            [AuthorProfile("a", 900, 9000)] * 5 + [AuthorProfile("b", 900, 9000)] * 5,
            [f"genuinely different text number {i} written out at some length" for i in range(10)],
            [f"sub{i}" for i in range(10)],
        )
        self.assertGreaterEqual(c.spam_score, 0.8)

    def test_empty_input_is_maximally_suspicious(self):
        c = crowd_integrity([], [], [])
        self.assertEqual(c.spam_score, 1.0)
        self.assertEqual(c.author_dispersion, 0.0)


if __name__ == "__main__":
    unittest.main()
