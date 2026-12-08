import asyncio
import time
from collections import defaultdict, deque

from fastapi import HTTPException, status


class InMemoryRateLimiter:
    """
    Sliding-window rate limiter.

    Suitable for local development and a single API process.
    Use Redis-backed rate limiting for multi-worker production.
    """

    def __init__(
        self,
        max_requests: int = 30,
        window_seconds: int = 60,
    ) -> None:
        self._max_requests = max_requests
        self._window_seconds = window_seconds
        self._requests: dict[str, deque[float]] = defaultdict(deque)
        self._lock = asyncio.Lock()

    async def check(self, tenant_id: str) -> None:
        now = time.monotonic()
        cutoff = now - self._window_seconds

        async with self._lock:
            requests = self._requests[tenant_id]

            while requests and requests[0] <= cutoff:
                requests.popleft()

            if len(requests) >= self._max_requests:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Rate limit exceeded. Try again later.",
                    headers={"Retry-After": str(self._window_seconds)},
                )

            requests.append(now)