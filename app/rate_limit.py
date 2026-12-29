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


class DeliberationCapacityError(RuntimeError):
    """Raised when simultaneous and queued run capacity is exhausted."""


class BoundedConcurrencyLimiter:
    """Asyncio limiter with bounded active runs and bounded waiting queue.

    Excess requests are rejected immediately rather than waiting without
    a bound. A rejected request never reaches the orchestrator or provider.
    """

    def __init__(self, max_active: int, max_queued: int = 0) -> None:
        import asyncio

        self.max_active = max(1, int(max_active))
        self.max_queued = max(0, int(max_queued))
        self._active = 0
        self._waiting = 0
        self._condition = asyncio.Condition()

    async def acquire(self) -> None:
        async with self._condition:
            if self._active < self.max_active:
                self._active += 1
                return
            if self._waiting >= self.max_queued:
                raise DeliberationCapacityError(
                    "simultaneous run capacity is exhausted"
                )
            self._waiting += 1
            try:
                await self._condition.wait_for(
                    lambda: self._active < self.max_active
                )
            except BaseException:
                self._waiting -= 1
                self._condition.notify(1)
                raise
            self._waiting -= 1
            self._active += 1

    async def release(self) -> None:
        async with self._condition:
            if self._active > 0:
                self._active -= 1
            self._condition.notify(1)

    @property
    def active(self) -> int:
        return self._active

    @property
    def waiting(self) -> int:
        return self._waiting
