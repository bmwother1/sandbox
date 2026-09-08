"""The common shape of everything the scanner ingests."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable


@dataclass(frozen=True, slots=True)
class Document:
    """One post, comment, or message from any venue.

    Sources differ wildly in what metadata they expose, so every optional field
    is genuinely optional and downstream code must treat ``None`` as "unknown"
    rather than as a low value. Conflating the two silently penalizes whichever
    source happens to be stingiest with metadata.
    """

    id: str
    source: str                 # reddit | stocktwits | fixtures | ...
    venue: str                  # subreddit, symbol stream, board
    author: str
    text: str
    created_utc: float          # epoch seconds
    score: int = 0
    num_comments: int = 0
    url: str = ""
    is_comment: bool = False
    author_age_days: float | None = None
    author_karma: int | None = None
    meta: dict[str, str] = field(default_factory=dict)

    @property
    def age_hours(self) -> float:
        import time

        return max(0.0, (time.time() - self.created_utc) / 3600.0)


@runtime_checkable
class Source(Protocol):
    """Anything that can yield documents.

    Implementations must be lazy where the upstream API is paginated, and must
    never raise on a single bad record — one malformed post should not abort a
    scan that is otherwise fine.
    """

    name: str

    def fetch(self, limit: int = 500) -> Iterable[Document]:
        ...
