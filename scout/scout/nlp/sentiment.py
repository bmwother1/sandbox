"""Sentiment scoring tuned for retail finance chat.

Off-the-shelf sentiment models are actively wrong on this corpus. "Puts" is
neutral vocabulary to them. "Bagholder" is unknown. Profanity reads as negative
when in this register it is usually intensifying, not directional. And the
single most common construction — a stance expressed as a *position* ("sold my
calls", "loading puts") — carries no adjective at all.

So this scores two related but distinct things:

* ``polarity``  - affective tone, in [-1, 1], VADER-style with a finance lexicon.
* ``stance``    - directional view on the stock, in [-1, 1], derived mainly from
  position and price-direction language.

They disagree usefully. "This company is garbage but I'm long calls into
earnings" is negative polarity, positive stance. Stance is what feeds the
signal model; polarity is kept because the *spread* between them across a
crowd measures disagreement, which is itself predictive.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass

# Weights are on roughly the same scale as VADER's (-4..4 before normalization)
# so the familiar intensity intuitions carry over.
LEXICON: dict[str, float] = {
    # bullish tone
    "moon": 2.5, "mooning": 2.7, "rocket": 2.2, "squeeze": 2.0, "squeezing": 2.2,
    "ripping": 2.4, "ripped": 2.0, "breakout": 2.2, "parabolic": 2.6, "explode": 2.4,
    "exploding": 2.5, "gains": 1.8, "printing": 2.3, "tendies": 2.2, "bullish": 2.5,
    "bull": 1.6, "undervalued": 2.0, "cheap": 1.2, "oversold": 1.4, "bounce": 1.2,
    "rally": 1.8, "rallying": 2.0, "surge": 2.2, "surging": 2.3, "soar": 2.4,
    "soaring": 2.5, "beat": 1.6, "beats": 1.8, "upgrade": 2.0, "upgraded": 2.0,
    "outperform": 1.8, "accumulate": 1.4, "accumulating": 1.5, "conviction": 1.4,
    "catalyst": 1.2, "approval": 1.8, "approved": 1.8, "partnership": 1.2,
    "buyout": 2.0, "acquisition": 1.4, "gap": 0.6, "gapped": 1.0, "runner": 1.6,
    "multibagger": 2.6, "tenbagger": 2.8, "gem": 1.8, "diamond": 1.6, "hodl": 1.4,
    "strong": 1.4, "solid": 1.2, "massive": 1.4, "huge": 1.4, "insane": 1.2,
    "green": 1.2, "profit": 1.5, "profitable": 1.6, "growth": 1.2, "momentum": 1.2,
    "loaded": 1.4, "loading": 1.3, "yolo": 1.4, "free": 0.6, "winner": 1.8,
    # bearish tone
    "crash": -2.6, "crashing": -2.7, "dump": -2.2, "dumping": -2.4, "dumped": -2.0,
    "tank": -2.2, "tanking": -2.4, "plunge": -2.4, "plunging": -2.5, "collapse": -2.6,
    "collapsing": -2.7, "bearish": -2.5, "bear": -1.6, "overvalued": -2.0,
    "expensive": -1.0, "overbought": -1.2, "bagholder": -2.2, "bagholding": -2.2,
    "bags": -1.6, "rug": -2.6, "rugged": -2.6, "rugpull": -2.8, "scam": -2.8,
    "fraud": -3.0, "bankrupt": -3.0, "bankruptcy": -3.0, "dilution": -2.4,
    "diluted": -2.2, "offering": -1.8, "downgrade": -2.0, "downgraded": -2.0,
    "underperform": -1.8, "miss": -1.8, "missed": -1.6, "halt": -1.6, "halted": -1.8,
    "investigation": -2.0, "lawsuit": -1.8, "delisted": -2.8, "delisting": -2.6,
    "worthless": -2.8, "garbage": -2.4, "trash": -2.4, "dogshit": -2.6, "dead": -2.0,
    "dying": -2.2, "bleeding": -2.0, "red": -1.2, "loss": -1.6, "losses": -1.8,
    "risky": -0.8, "overhyped": -1.8, "pump": -1.0, "pumped": -1.2, "trap": -1.8,
    "falling": -1.6, "sinking": -2.0, "weak": -1.4, "terrible": -2.2, "awful": -2.2,
    "zero": -2.0, "bust": -2.0, "burned": -1.8, "cooked": -2.0,
}

# Directional stance vocabulary. Separate from tone: these state a position or a
# price expectation rather than an opinion about the company.
STANCE: dict[str, float] = {
    "calls": 1.6, "call": 0.8, "long": 1.4, "longing": 1.6, "buying": 1.6,
    "buy": 1.4, "bought": 1.4, "adding": 1.2, "added": 1.2, "loading": 1.5,
    "accumulating": 1.3, "holding": 0.8, "hold": 0.6, "entry": 0.6, "entered": 0.8,
    "bullish": 2.0, "moon": 1.8, "squeeze": 1.4, "breakout": 1.4, "upside": 1.4,
    "target": 0.4, "undervalued": 1.4, "oversold": 1.0,
    "puts": -1.6, "put": -0.8, "short": -1.4, "shorting": -1.8, "shorted": -1.6,
    "selling": -1.6, "sell": -1.4, "sold": -1.4, "trimming": -0.8, "trimmed": -0.8,
    "exited": -1.0, "exit": -0.6, "bearish": -2.0, "downside": -1.4,
    "overvalued": -1.4, "overbought": -1.0, "avoid": -1.2, "avoiding": -1.2,
}

EMOJI: dict[str, float] = {
    "\U0001F680": 2.4,  # rocket
    "\U0001F31D": 1.8, "\U0001F314": 1.6,  # moons
    "\U0001F48E": 1.8, "\U0001F64C": 1.2,  # diamond, raised hands
    "\U0001F4C8": 1.8, "\U0001F7E9": 1.4,  # chart up, green square
    "\U0001F911": 1.8, "\U0001F4B0": 1.6, "\U0001F4B5": 1.4,  # money
    "\U0001F525": 1.6, "\U0001F9E0": 0.8, "\U0001F4AA": 1.0,
    "\U0001F43B": -1.6,  # bear
    "\U0001F4C9": -1.8, "\U0001F7E5": -1.4,  # chart down, red square
    "\U0001FA78": -1.8, "\U0001F480": -2.0, "\U0001F6BD": -2.0,  # blood, skull, toilet
    "\U0001F921": -1.4, "\U0001F62D": -1.2, "\U0001F937": -0.6,
}

BOOSTERS: dict[str, float] = {
    "very": 0.3, "really": 0.3, "so": 0.25, "extremely": 0.5, "absolutely": 0.5,
    "incredibly": 0.45, "super": 0.35, "massively": 0.5, "hugely": 0.45,
    "insanely": 0.5, "fucking": 0.45, "fuckin": 0.45, "goddamn": 0.4, "literally": 0.25,
    "definitely": 0.3, "certainly": 0.3, "totally": 0.3, "completely": 0.35,
    "slightly": -0.3, "somewhat": -0.3, "kinda": -0.3, "sorta": -0.3, "barely": -0.4,
    "hardly": -0.4, "maybe": -0.3, "might": -0.25, "possibly": -0.3, "probably": -0.15,
}

NEGATIONS: frozenset[str] = frozenset(
    """not no never none nothing neither nor cant cannot cant wont wouldnt shouldnt
    couldnt dont doesnt didnt isnt arent wasnt werent aint hardly barely without
    stop stopped avoid quit""".split()
)

# How far after a negation its flip applies. Three tokens is VADER's window and
# holds up here: "not a good buy" flips, "not sure, good buy though" mostly does not.
NEGATION_WINDOW = 3
NEGATION_FACTOR = -0.74

SARCASM_RE = re.compile(r"(?:^|\s)/s\b|\bsarcas", re.IGNORECASE)
TOKEN_RE = re.compile(r"[A-Za-z']+|[^\sA-Za-z0-9']")


@dataclass(frozen=True, slots=True)
class Sentiment:
    polarity: float   # affective tone, [-1, 1]
    stance: float     # directional view, [-1, 1]
    intensity: float  # unsigned strength of opinion, [0, 1]
    hits: int         # lexicon terms matched; 0 means the score is uninformed

    @property
    def is_informed(self) -> bool:
        """Whether anything was actually matched.

        Uninformed neutrals must not be averaged in with real readings — a
        thousand "does anyone have a link?" comments would otherwise drag every
        ticker's sentiment toward zero.
        """
        return self.hits > 0


def _normalize(total: float, alpha: float = 4.0) -> float:
    """VADER's squash: maps an unbounded sum into (-1, 1), saturating slowly."""
    if total == 0.0:
        return 0.0
    return total / math.sqrt(total * total + alpha)


def _negated(tokens: list[str], i: int) -> bool:
    """Whether a negator sits within the lookback window before position i."""
    start = max(0, i - NEGATION_WINDOW)
    return any(t in NEGATIONS for t in tokens[start:i])


def score(text: str) -> Sentiment:
    if not text:
        return Sentiment(0.0, 0.0, 0.0, 0)

    tokens = TOKEN_RE.findall(text)
    lowered = [t.lower().strip("'") for t in tokens]

    pol_total = 0.0
    stance_total = 0.0
    hits = 0

    for i, tok in enumerate(lowered):
        pol = LEXICON.get(tok, 0.0)
        stc = STANCE.get(tok, 0.0)
        if pol == 0.0 and stc == 0.0:
            continue
        hits += 1

        # Booster from the immediately preceding word, damped with distance.
        boost = 0.0
        for back in range(1, 3):
            j = i - back
            if j < 0:
                break
            b = BOOSTERS.get(lowered[j], 0.0)
            if b:
                boost += b * (1.0 if back == 1 else 0.6)

        # ALL-CAPS on the sentiment word itself is emphasis.
        if tokens[i].isupper() and len(tokens[i]) > 2:
            boost += 0.3

        factor = 1.0 + boost
        pol *= factor
        stc *= factor

        # Negation lookback.
        if _negated(lowered, i):
            pol *= NEGATION_FACTOR
            stc *= NEGATION_FACTOR

        pol_total += pol
        stance_total += stc

    for ch in text:
        e = EMOJI.get(ch)
        if e:
            pol_total += e
            stance_total += e * 0.7
            hits += 1

    # Trailing exclamation marks amplify whatever is already there.
    bangs = min(text.count("!"), 4)
    if bangs:
        amp = 1.0 + 0.08 * bangs
        pol_total *= amp
        stance_total *= amp

    # An explicit sarcasm marker inverts the literal reading.
    if SARCASM_RE.search(text):
        pol_total *= -0.6
        stance_total *= -0.6

    polarity = _normalize(pol_total)
    stance = _normalize(stance_total)
    intensity = _normalize(abs(pol_total) + abs(stance_total), alpha=9.0)
    return Sentiment(polarity, stance, intensity, hits)
