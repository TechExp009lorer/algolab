"""Fixed-window rate limiting (Redis-backed so limits hold across API workers; in-memory fallback)."""

from __future__ import annotations

import contextlib
import logging
import threading
import time
from typing import Protocol

import redis

logger = logging.getLogger(__name__)


class RateLimiter(Protocol):
    def hit(self, key: str, limit: int, window_seconds: int) -> tuple[bool, int]:
        """Record one attempt. Returns (allowed, retry_after_seconds)."""

    def reset(self, key: str) -> None: ...


class MemoryRateLimiter:
    def __init__(self) -> None:
        self._data: dict[str, tuple[int, float]] = {}
        self._lock = threading.Lock()

    def hit(self, key: str, limit: int, window_seconds: int) -> tuple[bool, int]:
        now = time.monotonic()
        with self._lock:
            count, reset_at = self._data.get(key, (0, now + window_seconds))
            if now >= reset_at:
                count, reset_at = 0, now + window_seconds
            count += 1
            self._data[key] = (count, reset_at)
            if count > limit:
                return False, max(1, int(reset_at - now))
            return True, 0

    def reset(self, key: str) -> None:
        with self._lock:
            self._data.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._data.clear()


class RedisRateLimiter:
    def __init__(self, client: redis.Redis) -> None:
        self._redis = client

    def hit(self, key: str, limit: int, window_seconds: int) -> tuple[bool, int]:
        full_key = f"algolab:ratelimit:{key}"
        pipe = self._redis.pipeline()
        pipe.incr(full_key)
        pipe.expire(full_key, window_seconds, nx=True)
        pipe.ttl(full_key)
        count, _, ttl = pipe.execute()
        if int(count) > limit:
            return False, max(1, int(ttl) if int(ttl) > 0 else window_seconds)
        return True, 0

    def reset(self, key: str) -> None:
        self._redis.delete(f"algolab:ratelimit:{key}")


class FailOpenRateLimiter:
    """Uses Redis when available; falls back to per-process memory limits if Redis is unreachable."""

    def __init__(self, primary: RedisRateLimiter, fallback: MemoryRateLimiter) -> None:
        self._primary = primary
        self._fallback = fallback

    def hit(self, key: str, limit: int, window_seconds: int) -> tuple[bool, int]:
        try:
            return self._primary.hit(key, limit, window_seconds)
        except redis.RedisError:
            logger.warning("rate limiter: Redis unavailable, using in-memory limits")
            return self._fallback.hit(key, limit, window_seconds)

    def reset(self, key: str) -> None:
        with contextlib.suppress(redis.RedisError):
            self._primary.reset(key)
        self._fallback.reset(key)
