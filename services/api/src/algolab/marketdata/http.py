"""Resilient HTTP client for market-data providers.

* client-side token-bucket rate limiting (kept below documented provider limits),
* bounded exponential backoff with jitter for 429 / 5xx / network errors, honouring ``Retry-After``,
* no retries for client errors (4xx) or authentication failures,
* JSON parsed with ``Decimal`` so prices never pass through binary floating point.
"""

from __future__ import annotations

import json
import logging
import random
import threading
import time
from collections.abc import Callable, Mapping
from decimal import Decimal
from typing import Any

import httpx

from algolab.marketdata.base import (
    InvalidResponseError,
    ProviderAuthError,
    ProviderRequestError,
    ProviderUnavailableError,
    RateLimitedError,
)

logger = logging.getLogger(__name__)

RETRYABLE_STATUS = {429, 500, 502, 503, 504}


class TokenBucket:
    """Thread-safe token bucket. ``acquire`` blocks until a token is available."""

    def __init__(
        self,
        rate_per_second: float,
        burst: int = 1,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if rate_per_second <= 0:
            raise ValueError("rate must be positive")
        self.rate = rate_per_second
        self.capacity = max(burst, 1)
        self._tokens = float(self.capacity)
        self._clock = clock
        self._sleep = sleep
        self._updated = clock()
        self._lock = threading.Lock()

    def acquire(self) -> None:
        while True:
            with self._lock:
                now = self._clock()
                self._tokens = min(self.capacity, self._tokens + (now - self._updated) * self.rate)
                self._updated = now
                if self._tokens >= 1:
                    self._tokens -= 1
                    return
                wait = (1 - self._tokens) / self.rate
            self._sleep(wait)


class ProviderHttpClient:
    def __init__(
        self,
        *,
        provider: str,
        base_url: str,
        headers: Mapping[str, str] | None = None,
        timeout_seconds: float = 15.0,
        max_retries: int = 4,
        limiter: TokenBucket | None = None,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
        backoff_base: float = 0.5,
        backoff_max: float = 8.0,
    ) -> None:
        self.provider = provider
        self.max_retries = max_retries
        self._limiter = limiter
        self._sleep = sleep
        self._backoff_base = backoff_base
        self._backoff_max = backoff_max
        self._client = httpx.Client(
            base_url=base_url,
            headers=dict(headers or {}),
            timeout=httpx.Timeout(timeout_seconds, connect=min(5.0, timeout_seconds)),
            transport=transport,
            follow_redirects=False,
        )

    def close(self) -> None:
        self._client.close()

    def _backoff(self, attempt: int, retry_after: float | None) -> float:
        if retry_after is not None:
            return min(max(retry_after, 0.0), self._backoff_max)
        delay = min(self._backoff_max, self._backoff_base * (2**attempt))
        return float(delay * (0.5 + random.random() / 2))  # noqa: S311 - jitter, not cryptography

    def get_json(self, path: str, params: Mapping[str, Any] | None = None) -> Any:
        last_error: Exception | None = None
        for attempt in range(self.max_retries + 1):
            if self._limiter is not None:
                self._limiter.acquire()
            retry_after: float | None = None
            try:
                response = self._client.get(path, params=dict(params or {}))
            except httpx.TimeoutException as exc:
                last_error = ProviderUnavailableError(f"{self.provider}: request timed out")
                logger.warning("market data request timed out", extra={"provider": self.provider, "path": path})
                del exc
            except httpx.TransportError as exc:
                last_error = ProviderUnavailableError(f"{self.provider}: network error ({type(exc).__name__})")
                logger.warning("market data network error", extra={"provider": self.provider, "path": path})
            else:
                status = response.status_code
                if status == 200:
                    try:
                        return json.loads(response.content, parse_float=Decimal)
                    except (ValueError, UnicodeDecodeError) as exc:
                        raise InvalidResponseError(f"{self.provider}: response is not valid JSON") from exc
                if status in (401, 403):
                    raise ProviderAuthError(
                        f"{self.provider}: request not authorized (HTTP {status}): {_error_text(response)}"
                    )
                if status not in RETRYABLE_STATUS:
                    raise ProviderRequestError(f"{self.provider}: HTTP {status}: {_error_text(response)}")
                retry_after = _retry_after_seconds(response)
                if status == 429:
                    last_error = RateLimitedError(f"{self.provider}: rate limit exceeded (HTTP 429)")
                else:
                    last_error = ProviderUnavailableError(f"{self.provider}: upstream error (HTTP {status})")
                logger.warning(
                    "market data request failed; will retry",
                    extra={"provider": self.provider, "path": path, "status": status, "attempt": attempt},
                )
            if attempt < self.max_retries:
                self._sleep(self._backoff(attempt, retry_after))
        assert last_error is not None
        raise last_error


def _retry_after_seconds(response: httpx.Response) -> float | None:
    value = response.headers.get("Retry-After")
    if value:
        try:
            return float(value)
        except ValueError:
            return None
    reset = response.headers.get("X-RateLimit-Reset")
    if reset:
        try:
            return max(float(reset) - time.time(), 0.0)
        except ValueError:
            return None
    return None


def _error_text(response: httpx.Response) -> str:
    try:
        body = response.json()
    except ValueError:
        return response.text[:200]
    if isinstance(body, dict):
        for key in ("message", "error", "msg"):
            if key in body:
                return str(body[key])[:200]
    return str(body)[:200]
