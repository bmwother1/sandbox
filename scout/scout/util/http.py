"""A small HTTP client built on urllib.

Deliberately dependency-free. It provides the three things that actually matter
when scraping public endpoints on a schedule: polite rate limiting, retry with
exponential backoff on transient failures, and an on-disk response cache so that
re-running a screen during development does not re-hammer the source.
"""

from __future__ import annotations

import contextlib
import gzip
import hashlib
import json
import logging
import os
import random
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)

# Status codes worth trying again: rate limits and the 5xx family. Anything
# else (401, 403, 404) is a real answer and retrying just wastes the budget.
RETRYABLE_STATUS = {408, 425, 429, 500, 502, 503, 504}


class HttpError(RuntimeError):
    def __init__(self, status: int, url: str, body: str = "") -> None:
        super().__init__(f"HTTP {status} for {url}: {body[:200]}")
        self.status = status
        self.url = url
        self.body = body


@dataclass
class RateLimiter:
    """Token-bucket limiter, shared across threads.

    Sources publish limits per minute (Reddit's OAuth tier is 100/min), so the
    bucket is sized in requests per period and refills continuously rather than
    resetting on a boundary — that avoids the thundering herd at the top of
    each minute.
    """

    rate_per_sec: float
    burst: float = 5.0
    _tokens: float = field(default=0.0, init=False)
    _last: float = field(default_factory=time.monotonic, init=False)
    _lock: threading.Lock = field(default_factory=threading.Lock, init=False)

    def __post_init__(self) -> None:
        self._tokens = self.burst

    def acquire(self) -> None:
        with self._lock:
            now = time.monotonic()
            self._tokens = min(self.burst, self._tokens + (now - self._last) * self.rate_per_sec)
            self._last = now
            if self._tokens < 1.0:
                wait = (1.0 - self._tokens) / self.rate_per_sec if self.rate_per_sec > 0 else 0.0
                time.sleep(wait)
                self._tokens = 0.0
                self._last = time.monotonic()
            else:
                self._tokens -= 1.0


class ResponseCache:
    """Content-addressed cache of response bodies with a TTL.

    Keyed on the full URL so that different query windows do not collide.
    """

    def __init__(self, directory: Path, ttl_seconds: int = 900) -> None:
        self.dir = Path(directory)
        self.ttl = ttl_seconds
        self.dir.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        digest = hashlib.sha256(key.encode("utf-8")).hexdigest()[:32]
        return self.dir / f"{digest}.json.gz"

    def get(self, key: str) -> bytes | None:
        if self.ttl <= 0:
            return None
        p = self._path(key)
        if not p.exists():
            return None
        if time.time() - p.stat().st_mtime > self.ttl:
            return None
        try:
            with gzip.open(p, "rb") as fh:
                return fh.read()
        except OSError:
            return None

    def put(self, key: str, body: bytes) -> None:
        if self.ttl <= 0:
            return
        tmp = self._path(key).with_suffix(".tmp")
        try:
            with gzip.open(tmp, "wb") as fh:
                fh.write(body)
            tmp.replace(self._path(key))
        except OSError as exc:
            log.debug("cache write failed for %s: %s", key, exc)


class HttpClient:
    def __init__(
        self,
        user_agent: str,
        rate_per_sec: float = 1.0,
        timeout: float = 20.0,
        max_retries: int = 4,
        cache: ResponseCache | None = None,
    ) -> None:
        self.user_agent = user_agent
        self.limiter = RateLimiter(rate_per_sec=rate_per_sec)
        self.timeout = timeout
        self.max_retries = max_retries
        self.cache = cache

    def get_bytes(
        self,
        url: str,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        use_cache: bool = True,
    ) -> bytes:
        if params:
            sep = "&" if "?" in url else "?"
            url = f"{url}{sep}{urllib.parse.urlencode(params)}"

        if use_cache and self.cache is not None:
            hit = self.cache.get(url)
            if hit is not None:
                log.debug("cache hit %s", url)
                return hit

        merged = {
            "User-Agent": self.user_agent,
            "Accept": "application/json, text/plain, */*",
            "Accept-Encoding": "gzip",
        }
        if headers:
            merged.update(headers)

        last_exc: Exception | None = None
        for attempt in range(self.max_retries + 1):
            self.limiter.acquire()
            req = urllib.request.Request(url, headers=merged, method="GET")
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    raw = resp.read()
                    if resp.headers.get("Content-Encoding") == "gzip":
                        raw = gzip.decompress(raw)
                    if use_cache and self.cache is not None:
                        self.cache.put(url, raw)
                    return raw
            except urllib.error.HTTPError as exc:
                body = ""
                # The body is context for the error message only; a socket that
                # died mid-read must not mask the HTTP status we came here for.
                with contextlib.suppress(Exception):
                    body = exc.read().decode("utf-8", "replace")
                if exc.code not in RETRYABLE_STATUS or attempt == self.max_retries:
                    raise HttpError(exc.code, url, body) from exc
                last_exc = exc
                # Honour Retry-After when the server sends one; it is more
                # accurate than our own guess about how long to wait.
                retry_after = exc.headers.get("Retry-After") if exc.headers else None
                delay = float(retry_after) if retry_after and retry_after.isdigit() else self._backoff(attempt)
                log.warning("HTTP %s on %s, retrying in %.1fs", exc.code, url, delay)
                time.sleep(delay)
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                if attempt == self.max_retries:
                    raise
                last_exc = exc
                delay = self._backoff(attempt)
                log.warning("network error on %s (%s), retrying in %.1fs", url, exc, delay)
                time.sleep(delay)

        raise RuntimeError(f"exhausted retries for {url}") from last_exc

    def get_json(self, url: str, **kwargs: Any) -> Any:
        raw = self.get_bytes(url, **kwargs)
        return json.loads(raw.decode("utf-8", "replace"))

    def post_form(self, url: str, data: dict[str, str], headers: dict[str, str] | None = None) -> Any:
        """Only used for OAuth token exchange, so it is intentionally minimal."""
        self.limiter.acquire()
        merged = {"User-Agent": self.user_agent}
        if headers:
            merged.update(headers)
        body = urllib.parse.urlencode(data).encode("utf-8")
        req = urllib.request.Request(url, data=body, headers=merged, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return json.loads(resp.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as exc:
            raise HttpError(exc.code, url, exc.read().decode("utf-8", "replace")) from exc

    def _backoff(self, attempt: int) -> float:
        # Full jitter. Without the random term, every worker that got rate
        # limited at the same moment retries at the same moment.
        return min(30.0, (2.0 ** attempt)) * (0.5 + random.random() * 0.5)


def default_client(cache_dir: Path | None = None, rate_per_sec: float = 1.0) -> HttpClient:
    ua = os.environ.get("SCOUT_USER_AGENT", "scout/1.0 (research screener; +https://github.com)")
    cache = ResponseCache(cache_dir) if cache_dir else None
    return HttpClient(user_agent=ua, rate_per_sec=rate_per_sec, cache=cache)
