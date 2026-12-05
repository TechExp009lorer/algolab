"""Coinbase Exchange public market data (no credentials required).

Endpoints (https://docs.cdp.coinbase.com/exchange/):
* ``GET /products/{id}/candles?granularity=&start=&end=`` -> ``[[time, low, high, open, close, volume]]``
  newest first, at most 300 buckets per request, ``start``/``end`` inclusive; no candle is published
  for intervals without trades (gaps are reported, never filled).
* ``GET /products/{id}/ticker`` -> best bid/ask and last trade (``time`` = last trade time).
* ``GET /products/{id}`` -> product status and increments.

Public endpoints are limited to 10 requests/second per IP (bursts of 15); the client is throttled to a
configurable lower rate (default 5/s) and retries 429/5xx with bounded exponential backoff.
"""

from __future__ import annotations

import time
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

from algolab.config import Settings
from algolab.domain.enums import AssetClass
from algolab.domain.intervals import Interval, ensure_utc, utcnow
from algolab.domain.models import Candle, Quote
from algolab.marketdata.base import (
    InvalidResponseError,
    MarketDataError,
    MarketDataProvider,
    ProviderInfo,
    ProviderStatus,
    UnsupportedRequestError,
)
from algolab.marketdata.http import ProviderHttpClient, TokenBucket
from algolab.marketdata.timeutil import parse_rfc3339, to_rfc3339

GRANULARITY: dict[Interval, int] = {
    Interval.M1: 60,
    Interval.M5: 300,
    Interval.M15: 900,
    Interval.H1: 3600,
    Interval.H6: 21600,
    Interval.D1: 86400,
}
MAX_CANDLES_PER_REQUEST = 300


class CoinbaseProvider(MarketDataProvider):
    info = ProviderInfo(
        id="coinbase",
        name="Coinbase Exchange",
        description="Public Coinbase Exchange market data for crypto spot products (no API key needed).",
        asset_classes=frozenset({AssetClass.CRYPTO}),
        intervals=tuple(GRANULARITY),
        supports_historical=True,
        supports_live=True,
        is_synthetic=False,
        requires_credentials=False,
        data_notice=(
            "Real-time public data from Coinbase Exchange. Candles are published with a short delay "
            "(typically 1-3 minutes) and only for intervals that contained trades."
        ),
    )

    def __init__(self, settings: Settings, client: ProviderHttpClient | None = None) -> None:
        self._client = client or ProviderHttpClient(
            provider="coinbase",
            base_url=settings.coinbase_base_url,
            headers={"User-Agent": settings.market_data_user_agent, "Accept": "application/json"},
            timeout_seconds=settings.http_timeout_seconds,
            max_retries=settings.http_max_retries,
            limiter=TokenBucket(settings.coinbase_requests_per_second, burst=2),
        )

    def fetch_candles(self, symbol: str, interval: Interval, start: datetime, end: datetime) -> list[Candle]:
        if interval not in GRANULARITY:
            raise UnsupportedRequestError(f"Coinbase does not support the {interval.value} interval")
        start, end = ensure_utc(start), ensure_utc(end)
        step = interval.delta
        cursor = interval.floor(start)
        if cursor < start:
            cursor += step
        out: list[Candle] = []
        while cursor < end:
            chunk_end = min(cursor + step * (MAX_CANDLES_PER_REQUEST - 1), end - timedelta(seconds=1))
            data = self._client.get_json(
                f"/products/{symbol}/candles",
                {"granularity": GRANULARITY[interval], "start": to_rfc3339(cursor), "end": to_rfc3339(chunk_end)},
            )
            out.extend(c for c in _parse_candles(data) if start <= c.ts < end)
            cursor += step * MAX_CANDLES_PER_REQUEST
        return out

    def fetch_quote(self, symbol: str) -> Quote:
        data = self._client.get_json(f"/products/{symbol}/ticker")
        if not isinstance(data, dict) or "time" not in data:
            raise InvalidResponseError("coinbase: unexpected ticker response")
        try:
            return Quote(
                symbol=symbol,
                ts=parse_rfc3339(str(data["time"])),
                bid=_dec_or_none(data.get("bid")),
                ask=_dec_or_none(data.get("ask")),
                last=_dec_or_none(data.get("price")),
                source="coinbase",
                feed="coinbase-exchange",
                is_realtime=True,
            )
        except (ValueError, ArithmeticError) as exc:
            raise InvalidResponseError("coinbase: malformed ticker values") from exc

    def check_status(self) -> ProviderStatus:
        started = time.perf_counter()
        try:
            data = self._client.get_json("/products/BTC-USD")
        except MarketDataError as exc:
            return ProviderStatus("coinbase", "down", str(exc), utcnow())
        latency = (time.perf_counter() - started) * 1000
        state = "ok" if isinstance(data, dict) and data.get("status") == "online" else "degraded"
        message = "Coinbase Exchange public API reachable" if state == "ok" else "Product status is not online"
        return ProviderStatus("coinbase", state, message, utcnow(), round(latency, 1))


def _dec_or_none(value: Any) -> Decimal | None:
    if value in (None, ""):
        return None
    d = Decimal(str(value))
    return d if d > 0 else None


def _parse_candles(data: Any) -> list[Candle]:
    if not isinstance(data, list):
        message = data.get("message") if isinstance(data, dict) else None
        raise InvalidResponseError(f"coinbase: unexpected candles response{': ' + str(message) if message else ''}")
    candles: list[Candle] = []
    for row in data:
        if not isinstance(row, list) or len(row) < 6:
            raise InvalidResponseError("coinbase: malformed candle row")
        ts_raw, low, high, open_, close, volume = row[:6]
        try:
            candles.append(
                Candle(
                    ts=datetime.fromtimestamp(int(ts_raw), tz=UTC),
                    open=Decimal(str(open_)),
                    high=Decimal(str(high)),
                    low=Decimal(str(low)),
                    close=Decimal(str(close)),
                    volume=Decimal(str(volume)),
                )
            )
        except (ValueError, ArithmeticError, TypeError) as exc:
            raise InvalidResponseError("coinbase: non-numeric candle values") from exc
    return candles
