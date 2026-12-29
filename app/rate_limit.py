from __future__ import annotations

import time


class SlidingWindowRateLimiter:
    """Single-process sliding-window rate limiter.

    The limiter is intentionally simple: it records request timestamps
    inside a fixed window and rejects excess requests. It is a
    coarse protection for public live execution, not a distributed
    rate-limit service.
    """

    def __init__(self, max_requests: int, window_seconds: float) -> None:
        self.max_requests = max(1, int(max_requests))
        self.window_seconds = max(0.001, float(window_seconds))
        self._timestamps: list[float] = []

    def allow(self) -> bool:
        now = time.monotonic()
        self._timestamps = [
            timestamp
            for timestamp in self._timestamps
            if now - timestamp < self.window_seconds
        ]
        if len(self._timestamps) >= self.max_requests:
            return False
        self._timestamps.append(now)
        return True
