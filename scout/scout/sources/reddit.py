"""Reddit ingestion.

Two access paths, because they have very different limits:

* **Anonymous JSON** (``/r/<sub>/new.json``) needs no credentials and is fine for
  a handful of subreddits on a slow cadence, but Reddit rate limits it hard and
  has been progressively tightening it.
* **OAuth (script app)** with a client id/secret gets ~100 requests/minute and is
  what any serious use should run on. Set ``REDDIT_CLIENT_ID``,
  ``REDDIT_CLIENT_SECRET``; optionally ``REDDIT_USERNAME``/``REDDIT_PASSWORD``
  for a user-context token.

Both return the same ``Document`` stream, so the rest of the system does not
care which is in use.
"""

from __future__ import annotations

import logging
import os
import time
from collections.abc import Iterable, Iterator, Sequence
from typing import Any

from ..util.http import HttpClient, HttpError
from .base import Document

log = logging.getLogger(__name__)

PUBLIC_BASE = "https://www.reddit.com"
OAUTH_BASE = "https://oauth.reddit.com"
TOKEN_URL = "https://www.reddit.com/api/v1/access_token"

# The communities where a move actually starts. Ordered roughly by how early
# they tend to be: the small-cap and catalyst-hunting subs lead, the large
# general-investing subs lag and mostly confirm what already moved.
DEFAULT_SUBREDDITS: tuple[str, ...] = (
    "wallstreetbets",
    "pennystocks",
    "shortsqueeze",
    "smallstreetbets",
    "Shortsqueeze",
    "Biotechplays",
    "SPACs",
    "stocks",
    "investing",
    "StockMarket",
    "options",
    "Daytrading",
    "swingtrading",
    "traderdefense",
    "WallStreetbetsELITE",
)

# Listings, cheapest and most informative first. "new" is the one that matters
# for early detection; "rising" is Reddit's own acceleration signal and is
# unusually good for this purpose; "hot" mostly restates yesterday.
LISTINGS: tuple[str, ...] = ("new", "rising", "hot")


class RedditSource:
    name = "reddit"

    def __init__(
        self,
        client: HttpClient,
        subreddits: Sequence[str] = DEFAULT_SUBREDDITS,
        listings: Sequence[str] = LISTINGS,
        include_comments: bool = True,
        comment_limit: int = 100,
        max_age_hours: float = 48.0,
    ) -> None:
        self.client = client
        self.subreddits = list(dict.fromkeys(subreddits))
        self.listings = list(listings)
        self.include_comments = include_comments
        self.comment_limit = comment_limit
        self.max_age_hours = max_age_hours
        self._token: str | None = None
        self._token_expiry: float = 0.0

    # -- auth --------------------------------------------------------------

    def _oauth_headers(self) -> dict[str, str] | None:
        cid = os.environ.get("REDDIT_CLIENT_ID")
        secret = os.environ.get("REDDIT_CLIENT_SECRET")
        if not cid or not secret:
            return None
        if self._token and time.time() < self._token_expiry - 60:
            return {"Authorization": f"bearer {self._token}"}

        import base64

        basic = base64.b64encode(f"{cid}:{secret}".encode()).decode()
        user = os.environ.get("REDDIT_USERNAME")
        pwd = os.environ.get("REDDIT_PASSWORD")
        data = (
            {"grant_type": "password", "username": user, "password": pwd}
            if user and pwd
            else {"grant_type": "client_credentials"}
        )
        try:
            tok = self.client.post_form(
                TOKEN_URL, data, headers={"Authorization": f"Basic {basic}"}
            )
        except HttpError as exc:
            log.warning("reddit oauth failed (%s), falling back to anonymous", exc)
            return None
        self._token = tok.get("access_token")
        self._token_expiry = time.time() + float(tok.get("expires_in", 3600))
        if not self._token:
            return None
        log.info("reddit oauth token acquired")
        return {"Authorization": f"bearer {self._token}"}

    # -- fetching ----------------------------------------------------------

    def fetch(self, limit: int = 500) -> Iterable[Document]:
        headers = self._oauth_headers()
        base = OAUTH_BASE if headers else PUBLIC_BASE
        cutoff = time.time() - self.max_age_hours * 3600.0
        seen: set[str] = set()
        emitted = 0

        for sub in self.subreddits:
            for listing in self.listings:
                if emitted >= limit:
                    return
                try:
                    payload = self.client.get_json(
                        f"{base}/r/{sub}/{listing}.json",
                        params={"limit": 100, "raw_json": 1},
                        headers=headers,
                    )
                except HttpError as exc:
                    # 403/404 on one subreddit (private, banned, renamed) must
                    # not take down the whole scan.
                    log.warning("reddit %s/%s unavailable: %s", sub, listing, exc)
                    continue
                except Exception as exc:  # noqa: BLE001 - network layer is best-effort
                    log.warning("reddit %s/%s failed: %s", sub, listing, exc)
                    continue

                posts = list(_iter_children(payload))
                for raw in posts:
                    doc = _post_to_document(raw, sub)
                    if doc is None or doc.id in seen or doc.created_utc < cutoff:
                        continue
                    seen.add(doc.id)
                    emitted += 1
                    yield doc
                    if emitted >= limit:
                        return

                if self.include_comments:
                    # Comments are where the early, specific mentions live: the
                    # post is "what are we buying today" and the comments are the
                    # actual tickers.
                    for raw in posts[: max(1, self.comment_limit // 20)]:
                        pid = raw.get("id")
                        if not pid:
                            continue
                        for doc in self._fetch_comments(base, headers, sub, pid, cutoff):
                            if doc.id in seen:
                                continue
                            seen.add(doc.id)
                            emitted += 1
                            yield doc
                            if emitted >= limit:
                                return

    def _fetch_comments(
        self,
        base: str,
        headers: dict[str, str] | None,
        sub: str,
        post_id: str,
        cutoff: float,
    ) -> Iterator[Document]:
        try:
            payload = self.client.get_json(
                f"{base}/r/{sub}/comments/{post_id}.json",
                params={"limit": self.comment_limit, "depth": 3, "raw_json": 1},
                headers=headers,
            )
        except Exception as exc:  # noqa: BLE001
            log.debug("comments for %s failed: %s", post_id, exc)
            return
        if not isinstance(payload, list) or len(payload) < 2:
            return
        for raw in _iter_children(payload[1]):
            doc = _comment_to_document(raw, sub)
            if doc is not None and doc.created_utc >= cutoff:
                yield doc


def _iter_children(payload: Any) -> Iterator[dict[str, Any]]:
    """Walk a Reddit listing, descending into comment replies."""
    if not isinstance(payload, dict):
        return
    data = payload.get("data")
    if not isinstance(data, dict):
        return
    for child in data.get("children", []) or []:
        if not isinstance(child, dict):
            continue
        cdata = child.get("data")
        if not isinstance(cdata, dict):
            continue
        yield cdata
        replies = cdata.get("replies")
        if isinstance(replies, dict):
            yield from _iter_children(replies)


def _post_to_document(raw: dict[str, Any], sub: str) -> Document | None:
    pid = raw.get("id")
    if not pid or raw.get("stickied") or raw.get("removed_by_category"):
        return None
    title = raw.get("title") or ""
    body = raw.get("selftext") or ""
    text = f"{title}\n\n{body}".strip()
    if not text:
        return None
    return Document(
        id=f"t3_{pid}",
        source="reddit",
        venue=raw.get("subreddit") or sub,
        author=raw.get("author") or "[deleted]",
        text=text,
        created_utc=float(raw.get("created_utc") or 0.0),
        score=int(raw.get("score") or 0),
        num_comments=int(raw.get("num_comments") or 0),
        url=f"https://reddit.com{raw.get('permalink', '')}",
        is_comment=False,
        meta={"flair": str(raw.get("link_flair_text") or "")},
    )


def _comment_to_document(raw: dict[str, Any], sub: str) -> Document | None:
    cid = raw.get("id")
    body = raw.get("body") or ""
    if not cid or not body or body in ("[deleted]", "[removed]"):
        return None
    return Document(
        id=f"t1_{cid}",
        source="reddit",
        venue=raw.get("subreddit") or sub,
        author=raw.get("author") or "[deleted]",
        text=body,
        created_utc=float(raw.get("created_utc") or 0.0),
        score=int(raw.get("score") or 0),
        num_comments=0,
        url=f"https://reddit.com{raw.get('permalink', '')}",
        is_comment=True,
    )
