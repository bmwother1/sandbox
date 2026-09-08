import unittest

from scout.nlp.sentiment import score


class TestSentiment(unittest.TestCase):
    def test_bullish_and_bearish_separate(self):
        self.assertGreater(score("this is going to moon, loading calls").polarity, 0.5)
        self.assertLess(score("this is going to crash, bought puts").polarity, -0.5)

    def test_stance_and_polarity_can_disagree(self):
        # The construction generic sentiment models get exactly backwards.
        s = score("company is garbage but I'm long calls into earnings")
        self.assertLess(s.polarity, 0)
        self.assertGreater(s.stance, 0)

    def test_negation_flips(self):
        self.assertLess(score("not bullish on this at all").polarity, 0)
        self.assertGreater(score("bullish on this").polarity, 0)

    def test_uninformed_text_is_flagged(self):
        s = score("does anyone have a link to the filing?")
        self.assertFalse(s.is_informed)
        self.assertEqual(s.hits, 0)
        # Uninformed neutrals must be excludable, or they drag every average to zero.
        self.assertEqual(s.polarity, 0.0)

    def test_emoji_carry_signal(self):
        self.assertGreater(score("\U0001F680\U0001F680\U0001F680").polarity, 0.5)
        self.assertLess(score("\U0001F4C9\U0001F480").polarity, -0.5)

    def test_boosters_and_caps_amplify(self):
        plain = score("breakout incoming")
        boosted = score("ABSOLUTELY MASSIVE breakout incoming!!!")
        self.assertGreater(boosted.polarity, plain.polarity)

    def test_diminishers_reduce(self):
        self.assertLess(score("slightly bullish").polarity, score("bullish").polarity)

    def test_sarcasm_marker_inverts(self):
        straight = score("great company, definitely going to crash")
        marked = score("great company, definitely going to crash /s")
        self.assertNotEqual(
            straight.polarity > 0, marked.polarity > 0,
            "the /s marker should flip the literal reading",
        )

    def test_bounded_output(self):
        wild = score("moon rocket squeeze parabolic explode " * 50)
        self.assertLessEqual(wild.polarity, 1.0)
        self.assertGreaterEqual(wild.polarity, -1.0)

    def test_empty_input(self):
        s = score("")
        self.assertEqual((s.polarity, s.stance, s.hits), (0.0, 0.0, 0))


if __name__ == "__main__":
    unittest.main()
