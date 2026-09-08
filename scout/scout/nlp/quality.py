"""Author and post quality, and the detection of manufactured attention.

Mention *count* is trivially gameable and routinely gamed. A pump costs a few
dollars in bot accounts and produces a chart of mentions indistinguishable from
organic interest if all you plot is the count. What separates them is structure:

* organic interest comes from many authors, most with history, across several
  communities, in varied language;
* manufactured interest comes from few authors, many of them new, in one place,
  saying nearly the same thing.

This module scores individual documents for credibility and scores a *set* of
documents about one ticker for how manufactured it looks. The screener uses the
first as a mention weight and the second as a hard gate.
"""

from __future__ import annotations

import hashlib
import math
import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

from ..util.stats import herfindahl

# Accounts younger than this are treated as unproven. Ninety days is long enough
# to outlast a pump campaign's account farm without discounting genuine new users
# forever.
NEW_ACCOUNT_DAYS = 90
LOW_KARMA = 500

PROMO_PATTERNS = re.compile(
    r"""(?:
        \bnot\s+financial\s+advice\b.*\bdm\b
      | \bdm\s+me\b | \bjoin\s+(?:my|our)\s+(?:discord|telegram|group|channel)\b
      | \bt\.me/ | \bdiscord\.gg/ | \bbit\.ly/ | \btinyurl\b
      | \bfree\s+(?:alerts|picks|signals)\b
      | \b(?:guaranteed|risk[\s-]?free)\s+(?:returns|profit)\b
      | \b\d{1,3}00%\s+(?:gain|return)s?\s+guaranteed\b
    )""",
    re.IGNORECASE | re.VERBOSE,
)


@dataclass(frozen=True, slots=True)
class AuthorProfile:
    name: str
    account_age_days: float | None = None
    karma: int | None = None

    @property
    def is_anonymous(self) -> bool:
        return self.name in ("", "[deleted]", "AutoModerator", "None")


def document_weight(
    author: AuthorProfile,
    score: int,
    num_comments: int = 0,
    text: str = "",
) -> float:
    """Credibility weight for one post or comment, in roughly [0.05, 3.0].

    A weight, not a filter: low-quality posts still count, just less. The
    components multiply because they are largely independent pieces of evidence.
    """
    w = 1.0

    # Account standing. Unknown metadata (a common case for comment endpoints)
    # is treated as neutral rather than penalized, otherwise the weight would
    # encode which API was used rather than how credible the author is.
    if author.is_anonymous:
        w *= 0.5
    if author.account_age_days is not None:
        if author.account_age_days < 7:
            w *= 0.25
        elif author.account_age_days < NEW_ACCOUNT_DAYS:
            w *= 0.6
    if author.karma is not None and author.karma < LOW_KARMA:
        w *= 0.7

    # Community reception. Log-scaled: the difference between 5 and 50 upvotes
    # matters far more than between 5,000 and 50,000.
    w *= 1.0 + 0.35 * math.log10(1.0 + max(0, score))
    w *= 1.0 + 0.20 * math.log10(1.0 + max(0, num_comments))

    # Effort. Very short comments are cheap to produce en masse; genuinely long
    # write-ups are not, but length past a paragraph adds no further evidence.
    n = len(text)
    if n < 25:
        w *= 0.6
    elif n > 400:
        w *= 1.25

    if PROMO_PATTERNS.search(text):
        w *= 0.15

    return max(0.05, min(3.0, w))


def _shingles(text: str, k: int = 5) -> set[int]:
    """Hashed word k-shingles, for near-duplicate detection."""
    words = re.findall(r"[a-z0-9$]+", text.lower())
    if len(words) < k:
        return {hash(" ".join(words))} if words else set()
    return {
        int(hashlib.blake2b(" ".join(words[i : i + k]).encode(), digest_size=8).hexdigest(), 16)
        for i in range(len(words) - k + 1)
    }


def duplicate_ratio(texts: Sequence[str], threshold: float = 0.6) -> float:
    """Fraction of documents that closely resemble another document.

    Jaccard over word shingles. Catches copypasta campaigns, which is the most
    common shape of a manufactured mention spike.
    """
    docs = [_shingles(t) for t in texts if t]
    n = len(docs)
    if n < 2:
        return 0.0

    # Comparing all pairs is quadratic; above a few hundred documents per ticker
    # per window that is wasteful, so sample deterministically.
    idx = list(range(n))
    if n > 200:
        step = n / 200.0
        idx = sorted({int(i * step) for i in range(200)})

    dupes: set[int] = set()
    for a_pos, i in enumerate(idx):
        if not docs[i]:
            continue
        for j in idx[a_pos + 1 :]:
            if not docs[j]:
                continue
            inter = len(docs[i] & docs[j])
            if inter == 0:
                continue
            union = len(docs[i] | docs[j])
            if union and inter / union >= threshold:
                dupes.add(i)
                dupes.add(j)
    return len(dupes) / len(idx)


@dataclass(frozen=True, slots=True)
class CrowdIntegrity:
    """How organic a ticker's mention cluster looks."""

    unique_authors: int
    mentions: int
    author_concentration: float   # 0 = evenly spread, 1 = one account
    new_account_ratio: float
    duplicate_ratio: float
    venue_concentration: float    # across subreddits/communities
    spam_score: float             # 0 = clean, 1 = certainly manufactured

    @property
    def author_dispersion(self) -> float:
        return self.unique_authors / self.mentions if self.mentions else 0.0


def crowd_integrity(
    authors: Sequence[AuthorProfile],
    texts: Sequence[str],
    venues: Sequence[str],
) -> CrowdIntegrity:
    n = len(authors)
    if n == 0:
        return CrowdIntegrity(0, 0, 1.0, 0.0, 0.0, 1.0, 1.0)

    names = [a.name for a in authors]
    counts = Counter(names)
    unique = len(counts)
    author_conc = herfindahl(counts.values())

    known_age = [a.account_age_days for a in authors if a.account_age_days is not None]
    new_ratio = (
        sum(1 for d in known_age if d < NEW_ACCOUNT_DAYS) / len(known_age) if known_age else 0.0
    )

    dup = duplicate_ratio(texts)
    venue_conc = herfindahl(Counter(venues).values()) if venues else 1.0

    # Weighted blend of the four manufactured-attention tells. Duplicate text is
    # weighted highest because it is the hardest to produce accidentally: a real
    # crowd does not say the same thing in the same words.
    spam = (
        0.40 * dup
        + 0.25 * author_conc
        + 0.20 * new_ratio
        + 0.15 * max(0.0, venue_conc - 0.5) * 2.0
    )
    # A cluster with almost no distinct authors is manufactured regardless of the
    # rest, so floor the score there.
    if unique <= 2 and n >= 8:
        spam = max(spam, 0.8)

    return CrowdIntegrity(
        unique_authors=unique,
        mentions=n,
        author_concentration=author_conc,
        new_account_ratio=new_ratio,
        duplicate_ratio=dup,
        venue_concentration=venue_conc,
        spam_score=min(1.0, spam),
    )
