"""
Sliding-window rate limiter for endpoints worth protecting from scripts (login, signup, password reset, refresh).

Counts are kept in memory per process, so with several app instances the effective limit is multiplied by
the instance count. Put a limiter in the reverse proxy when you need a hard global cap.
"""
from __future__ import annotations

import time
from collections import defaultdict, deque
from threading import Lock

from fastapi import HTTPException, Request

MAX_TRACKED = 20_000
_buckets: dict[str, deque[float]] = defaultdict(deque)
_lock = Lock()


def rate_limit(key_prefix: str, limit: int, window_seconds: int):
    """FastAPI dependency: 429 after `limit` calls from one client IP within the window. Prefixes don't share counts."""
    def dep(request: Request) -> None:
        ip = request.client.host if request.client else "unknown"
        now = time.monotonic()
        with _lock:
            bucket = _buckets[f"{key_prefix}:{ip}"]
            while bucket and bucket[0] < now - window_seconds:
                bucket.popleft()
            if len(bucket) >= limit:
                raise HTTPException(429, "Too many attempts. Wait a few minutes and try again.")
            bucket.append(now)
            if len(_buckets) > MAX_TRACKED:   # forget clients that have been idle for a day
                for key in [k for k, v in _buckets.items() if not v or v[-1] < now - 86_400]:
                    del _buckets[key]
    return dep


def reset() -> None:
    with _lock:
        _buckets.clear()
