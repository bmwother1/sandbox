"""Pull ticker mentions out of free text, with confidence.

The hard part is not finding ``$TSLA``. It is deciding whether the ``IT`` in
"IT department" is Gartner's symbol, whether ``OPEN`` in "open interest" is
Opendoor, and whether "puts on F" is Ford. Getting this wrong does not just add
noise, it adds *correlated* noise: the same English words appear every day, so a
naive extractor produces a stable top-10 of ALL / IT / ONE / NOW that swamps
every real signal.

The approach is a confidence score per mention rather than a binary decision.
Downstream, mentions are weighted by that confidence, so a marginal call
degrades the signal gracefully instead of flipping it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from ..universe import HARD_STOPWORDS, Universe

# $AAPL, $BRK.B — the unambiguous form.
CASHTAG_RE = re.compile(r"\$([A-Za-z]{1,5})(?:\.([A-Za-z]{1,2}))?\b")
# Bare uppercase runs. Case-sensitive on purpose: "it" is never a ticker, "IT"
# might be. Requiring caps discards real lowercase mentions but those are
# unrecoverable anyway without far heavier machinery.
BARE_RE = re.compile(r"\b([A-Z]{1,5})(?:\.([A-Z]{1,2}))?\b")

# Terms that mark the surrounding sentence as financial. Presence of any of
# these near an ambiguous symbol is what promotes it from word to ticker.
CONTEXT_TERMS: frozenset[str] = frozenset(
    """
    buy buying bought sell selling sold long short shorting squeeze calls call puts put
    strike expiry expiration contracts premium theta delta gamma vega iv earnings er
    guidance revenue eps beat miss upgrade downgrade pt target price shares share stock
    stocks equity position entry exit stop loss gains loss bags bagholder dip dipped rip
    ripped moon mooning pump dumped rally rallied breakout breakdown resistance support
    volume float shorts si ftd halt halted offering dilution filing sec 8k 10q 10k
    ticker chart candles rsi macd ema sma vwap premarket afterhours ah pm bullish bearish
    portfolio yolo dd catalyst fda approval merger acquisition buyout spinoff dividend
    market cap valuation multiple pe shorted borrow ortex gappers scanner watchlist
    interest index futures hedge etf fund holding holdings trade trading trader ipo
    """.split()
)

# Syntactic tells that a token is a ticker even without nearby vocabulary:
# "TSLA 250c", "GME 4/19 30p", "AMD @ 145", "NVDA +8%".
OPTION_SYNTAX_RE = re.compile(
    r"""(?:
        \d{1,4}(?:\.\d+)?\s*[cp]\b            # 250c / 30p
      | \d{1,2}/\d{1,2}                       # 4/19 expiry
      | [@]\s*\$?\d                           # @ 145
      | [+-]\d{1,3}(?:\.\d+)?\s*%             # +8%
      | \$\d                                  # $145
    )""",
    re.VERBOSE | re.IGNORECASE,
)

# Confidence assigned to each way a mention can be found. These are the model's
# priors; they are deliberately conservative for the ambiguous cases because a
# false ticker is more costly than a missed one (it pollutes the baseline too).
CONF_CASHTAG = 1.0
CONF_BARE_UNAMBIGUOUS = 0.85
CONF_BARE_AMBIGUOUS_WITH_CONTEXT = 0.55
CONF_BARE_AMBIGUOUS_NO_CONTEXT = 0.0  # dropped
CONF_COMPANY_NAME = 0.75

# Above this fraction of the text being uppercase, caps carry no information
# (the whole post is shouting), so bare-symbol matches are not trustworthy.
SHOUTING_RATIO = 0.6

# Longest company name, in words, that will be matched as a phrase.
MAX_NAME_NGRAM = 4

# High-frequency English. A company name whose every word comes from this set
# ("Open" + "Door", "Take" + "Two") is indistinguishable from ordinary prose
# once the space is removed, so those matches need financial context the way
# ambiguous symbols do.
COMMON_WORDS: frozenset[str] = frozenset(
    """
    a about after all also an and any are as at back be because been before being best
    better between big both but by call came can come could day did do does doing done
    door down each even ever every few first for from get give go going good got great
    had has have he her here him his how i if in into is it its just keep know last left
    let life like little long look made make man many may me might more most much must
    my never new next no not now of off old on once one only open or other our out over
    own part people place put right said same saw say see she should since so some still
    such take than that the their them then there these they thing think this those
    though three through time to today too took two under up us use very want was way we
    well went were what when where which while who why will with work would year years
    yes yet you your take out home life real free fast play post view line net cash key
    """.split()
)


@dataclass(frozen=True, slots=True)
class TickerMention:
    symbol: str
    confidence: float
    method: str  # cashtag | bare | name
    span: tuple[int, int]


class TickerExtractor:
    def __init__(self, universe: Universe, min_confidence: float = 0.3) -> None:
        self.universe = universe
        self.min_confidence = min_confidence
        self._name_keys = universe.name_keys()
        # Longest company names first so "rocket lab" wins over "rocket".
        self._name_phrases = sorted(self._name_keys, key=len, reverse=True)

    def extract(self, text: str) -> list[TickerMention]:
        """Return deduplicated mentions, keeping the highest confidence per symbol."""
        if not text:
            return []

        best: dict[str, TickerMention] = {}

        def offer(m: TickerMention) -> None:
            if m.confidence < self.min_confidence:
                return
            prev = best.get(m.symbol)
            if prev is None or m.confidence > prev.confidence:
                best[m.symbol] = m

        lowered = text.lower()
        shouting = self._is_shouting(text)

        for m in CASHTAG_RE.finditer(text):
            sym = self._join(m.group(1), m.group(2))
            if sym in self.universe:
                offer(TickerMention(sym, CONF_CASHTAG, "cashtag", m.span()))

        # A document that already contains a symbol nobody could mistake for a
        # word is, by that fact, a document about markets. Counting that as
        # context is what lets "open interest is massive on SPY" resolve while
        # "the open door was blue" still does not.
        context_score = self._context_score(lowered)
        if best or self._has_unambiguous_bare(text):
            context_score += 2

        for m in BARE_RE.finditer(text):
            sym = self._join(m.group(1), m.group(2))
            if sym in HARD_STOPWORDS or sym not in self.universe:
                continue
            # Skip anything already claimed by a cashtag at this position.
            if m.start() > 0 and text[m.start() - 1] == "$":
                continue
            conf = self._bare_confidence(sym, text, m, context_score, shouting)
            if conf > 0:
                offer(TickerMention(sym, conf, "bare", m.span()))

        for sym, span, generic in self._find_company_names(lowered):
            # A name built entirely from common words is only a name when the
            # document is talking about markets.
            if generic and context_score < 2:
                continue
            conf = CONF_COMPANY_NAME - (0.2 if generic else 0.0)
            offer(TickerMention(sym, conf, "name", span))

        return sorted(best.values(), key=lambda t: (-t.confidence, t.symbol))

    # -- internals ---------------------------------------------------------

    def _join(self, core: str, suffix: str | None) -> str:
        core = core.upper()
        return f"{core}.{suffix.upper()}" if suffix else core

    def _bare_confidence(
        self,
        sym: str,
        text: str,
        match: re.Match[str],
        context_score: float,
        shouting: bool,
    ) -> float:
        if not self.universe.is_ambiguous(sym):
            # An unambiguous symbol in caps is almost certainly the ticker, but
            # an all-caps post gives no signal from the casing itself.
            return CONF_BARE_UNAMBIGUOUS * (0.8 if shouting else 1.0)

        # Ambiguous: require evidence. Local syntax is stronger evidence than
        # document-level vocabulary because it sits right next to the token.
        window = text[max(0, match.start() - 24) : match.end() + 24]
        if OPTION_SYNTAX_RE.search(window):
            return CONF_BARE_AMBIGUOUS_WITH_CONTEXT + 0.2
        if shouting:
            # In an all-caps post the capitalization of an ordinary word carries
            # no information, so there is nothing left distinguishing "NOW" the
            # adverb from NOW the symbol. Only the local syntax check above can
            # rescue these.
            return CONF_BARE_AMBIGUOUS_NO_CONTEXT
        if context_score >= 2:
            return CONF_BARE_AMBIGUOUS_WITH_CONTEXT
        if context_score >= 1:
            return CONF_BARE_AMBIGUOUS_WITH_CONTEXT - 0.2
        return CONF_BARE_AMBIGUOUS_NO_CONTEXT

    def _has_unambiguous_bare(self, text: str) -> bool:
        for m in BARE_RE.finditer(text):
            sym = self._join(m.group(1), m.group(2))
            if sym in HARD_STOPWORDS or sym not in self.universe:
                continue
            if not self.universe.is_ambiguous(sym):
                return True
        return False

    def _context_score(self, lowered: str) -> int:
        """Count distinct finance terms in the document, capped."""
        words = set(re.findall(r"[a-z]+", lowered))
        return min(len(words & CONTEXT_TERMS), 5)

    def _is_shouting(self, text: str) -> bool:
        letters = [c for c in text if c.isalpha()]
        if len(letters) < 20:
            return False
        upper = sum(1 for c in letters if c.isupper())
        return upper / len(letters) > SHOUTING_RATIO

    def _find_company_names(self, lowered: str) -> list[tuple[str, tuple[int, int], bool]]:
        """Match company names written as prose.

        Works over word n-grams rather than a character-squashed string, so a
        name key only matches on token boundaries. Matching on raw substrings
        finds "Opendoor" inside "the open door was blue", which is exactly the
        kind of false positive that quietly poisons a mention baseline.
        """
        tokens: list[tuple[str, int, int]] = [
            (m.group(0), m.start(), m.end()) for m in re.finditer(r"[a-z0-9]+", lowered)
        ]
        if not tokens:
            return []

        out: list[tuple[str, tuple[int, int], bool]] = []
        claimed_upto = -1
        i = 0
        while i < len(tokens):
            # Longest match wins, so "rocket lab" beats a bare "rocket".
            for n in range(min(MAX_NAME_NGRAM, len(tokens) - i), 0, -1):
                window = tokens[i : i + n]
                key = "".join(t[0] for t in window)
                sym = self._name_keys.get(key)
                if sym is None or i <= claimed_upto:
                    continue
                generic = all(t[0] in COMMON_WORDS for t in window)
                out.append((sym, (window[0][1], window[-1][2]), generic))
                claimed_upto = i + n - 1
                i += n - 1
                break
            i += 1
        return out
