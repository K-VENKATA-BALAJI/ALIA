"""Simple in-process sliding-window rate limiter.

Good for a single-instance deployment. When running several instances, move this to Redis.
"""

import threading
import time
from collections import defaultdict, deque
from collections.abc import Callable

from fastapi import HTTPException, Request, status


class RateLimiter:
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str, limit: int, window_seconds: int) -> bool:
        now = time.monotonic()
        with self._lock:
            hits = self._hits[key]
            while hits and hits[0] <= now - window_seconds:
                hits.popleft()
            if len(hits) >= limit:
                return False
            hits.append(now)
            return True


def rate_limit(scope: str, limit: int, window_seconds: int) -> Callable[[Request], None]:
    """Dependency limiting requests per client IP for the given scope."""

    def dependency(request: Request) -> None:
        client = request.client.host if request.client else "unknown"
        limiter: RateLimiter = request.app.state.rate_limiter
        if not limiter.allow(f"{scope}:{client}", limit, window_seconds):
            raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many requests. Please wait a moment.")

    return dependency
