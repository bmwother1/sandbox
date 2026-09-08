"""Documents in, weighted mentions out."""

from __future__ import annotations

import logging
from collections.abc import Iterable, Iterator

from .nlp import sentiment as sent
from .nlp.quality import AuthorProfile, document_weight
from .nlp.tickers import TickerExtractor
from .sources.base import Document
from .store import Mention

log = logging.getLogger(__name__)

# Cap on how many distinct tickers one document may contribute. "Watchlist"
# posts listing forty symbols carry almost no information per symbol, and
# without a cap they dominate the mention counts of every name they touch.
MAX_SYMBOLS_PER_DOC = 8


def extract_mentions(
    docs: Iterable[Document], extractor: TickerExtractor
) -> Iterator[Mention]:
    for doc in docs:
        try:
            found = extractor.extract(doc.text)
        except Exception as exc:  # noqa: BLE001 - one bad document must not stop a scan
            log.debug("extraction failed for %s: %s", doc.id, exc)
            continue
        if not found:
            continue

        if len(found) > MAX_SYMBOLS_PER_DOC:
            # Keep the most confident ones and damp the whole document: a post
            # naming many tickers is a list, not a thesis.
            found = found[:MAX_SYMBOLS_PER_DOC]
            list_penalty = 0.35
        else:
            list_penalty = 1.0

        tone = sent.score(doc.text)
        profile = AuthorProfile(doc.author, doc.author_age_days, doc.author_karma)
        base_weight = document_weight(profile, doc.score, doc.num_comments, doc.text)

        for hit in found:
            yield Mention(
                document_id=doc.id,
                symbol=hit.symbol,
                created_utc=doc.created_utc,
                venue=doc.venue,
                author=doc.author,
                confidence=hit.confidence,
                # Confidence multiplies in, so an uncertain extraction
                # contributes proportionally less to every downstream count.
                weight=base_weight * hit.confidence * list_penalty,
                polarity=tone.polarity,
                stance=tone.stance,
                informed=tone.is_informed,
                text=doc.text,
                author_age_days=doc.author_age_days,
            )
