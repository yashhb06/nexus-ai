"""Sliding-window rate limiting in process memory.

Enough for one backend process. Several replicas would each keep their own count, so a scaled
deployment needs a shared store such as Redis.
"""

import time
from collections import deque

from app.core.exceptions import RateLimitedError

WINDOW_SECONDS = 60
_MAX_KEYS = 10_000


class RateLimiter:
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = {}

    def check(self, key: str, limit: int) -> None:
        now = time.monotonic()
        if len(self._hits) > _MAX_KEYS:
            self._hits = {k: v for k, v in self._hits.items() if v and v[-1] > now - WINDOW_SECONDS}
        hits = self._hits.setdefault(key, deque())
        while hits and hits[0] <= now - WINDOW_SECONDS:
            hits.popleft()
        if len(hits) >= limit:
            raise RateLimitedError()
        hits.append(now)
