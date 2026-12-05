"""Alpaca Market Data API v2 for US equities (requires API keys; server-side only).

Endpoints (https://docs.alpaca.markets/):
* ``GET /v2/stocks/bars?symbols=&timeframe=&start=&end=&limit=&adjustment=&feed=&sort=&page_token=``
  -> ``{"bars": {SYM: [{t,o,h,l,c,v,n,vw}]}, "next_page_token": ...}`` (start/end inclusive)
* ``GET /v2/stocks/quotes/latest?symbols=&feed=`` -> ``{"quotes": {SYM: {t, ap, as, bp, bs, ...}}}``

Entitlements (documented in README):
* Basic (free) plan: real-time data from the IEX venue only; SIP (all exchanges) historical data
  excludes the most recent 15 minutes; 200 requests/minute.
* Algo Trader Plus: real-time SIP, 10,000 requests/minute.

The provider therefore labels quotes by feed (``iex`` = real-time but single venue, ``delayed_sip`` =
15 minutes delayed) and clamps SIP historical requests on the Basic plan.

Conventions: daily bars are keyed by trading date at 00:00 UTC; intraday bars outside the regular
session (09:30-16:00 ET) are dropped; prices are split-adjusted by default (``ALPACA_ADJUSTMENT``).
"""

from __future__ import annotations

import time
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

from algolab.config import Settings
from algolab.domain.enums import AssetClass
from algolab.domain.intervals import Interval, ensure_utc, utcnow
from algolab.domain.models import Candle, Quote
from algolab.marketdata import calendar
from algolab.marketdata.base import (
    InvalidResponseError,
    MarketDataError,
    MarketDataProvider,
    ProviderInfo,
    ProviderNotConfiguredError,
    ProviderStatus,
    UnsupportedRequestError,
)
from algolab.marketdata.http import ProviderHttpClient, TokenBucket
from algolab.marketdata.timeutil import parse_rfc3339, to_rfc3339

TIMEFRAME: dict[Interval, str] = {
    Interval.M1: "1Min",
    Interval.M5: "5Min",
    Interval.M15: "15Min",
    Interval.H1: "1Hour",
    Interval.D1: "1Day",
}
PAGE_LIMIT = 10_000
MAX_PAGES = 100
SIP_DELAY = timedelta(minutes=15)


class AlpacaProvider(MarketDataProvider):
    info = ProviderInfo(
        id="alpaca",
        name="Alpaca Market Data",
        description="US equities bars and quotes from Alpaca Market Data API v2 (API keys required).",
        asset_classes=frozenset({AssetClass.EQUITY}),
        intervals=tuple(TIMEFRAME),
        supports_historical=True,
        supports_live=True,
        is_synthetic=False,
        requires_credentials=True,
        data_notice=(
            "Basic plan: live quotes come from the IEX venue only (real-time, partial volume); "
            "consolidated SIP data is delayed 15 minutes. Regular session only (09:30-16:00 ET)."
        ),
    )

    def __init__(self, settings: Settings, client: ProviderHttpClient | None = None) -> None:
        self._settings = settings
        self._client = client
        if client is None and settings.alpaca_configured:
            assert settings.alpaca_api_key_id is not None
            assert settings.alpaca_api_secret_key is not None
            self._client = ProviderHttpClient(
                provider="alpaca",
                base_url=settings.alpaca_data_base_url,
                headers={
                    "APCA-API-KEY-ID": settings.alpaca_api_key_id.get_secret_value(),
                    "APCA-API-SECRET-KEY": settings.alpaca_api_secret_key.get_secret_value(),
                    "Accept": "application/json",
                    "User-Agent": settings.market_data_user_agent,
                },
                timeout_seconds=settings.http_timeout_seconds,
                max_retries=settings.http_max_retries,
                limiter=TokenBucket(settings.alpaca_requests_per_minute / 60.0, burst=3),
            )

    def is_configured(self) -> bool:
        return self._client is not None

    def _require_client(self) -> ProviderHttpClient:
        if self._client is None:
            raise ProviderNotConfiguredError(
                "Alpaca API keys are not configured. Set ALPACA_API_KEY_ID and ALPACA_API_SECRET_KEY on the "
                "server (see README), or use demo data / CSV import for equities."
            )
        return self._client

    @property
    def live_feed(self) -> str:
        return self._settings.alpaca_live_feed

    def fetch_candles(self, symbol: str, interval: Interval, start: datetime, end: datetime) -> list[Candle]:
        if interval not in TIMEFRAME:
            raise UnsupportedRequestError(f"Alpaca integration does not support the {interval.value} interval")
        client = self._require_client()
        start, end = ensure_utc(start), ensure_utc(end)
        feed = self._settings.alpaca_historical_feed
        if feed == "sip" and self._settings.alpaca_subscription == "basic":
            end = min(end, utcnow() - SIP_DELAY - timedelta(minutes=1))
        if end <= start:
            return []
        params: dict[str, Any] = {
            "symbols": symbol,
            "timeframe": TIMEFRAME[interval],
            "start": to_rfc3339(start),
            "end": to_rfc3339(end - timedelta(seconds=1)),
            "limit": PAGE_LIMIT,
            "adjustment": self._settings.alpaca_adjustment,
            "feed": feed,
            "sort": "asc",
        }
        out: list[Candle] = []
        for _ in range(MAX_PAGES):
            data = client.get_json("/v2/stocks/bars", params)
            if not isinstance(data, dict) or "bars" not in data:
                raise InvalidResponseError("alpaca: unexpected bars response")
            bars = (data.get("bars") or {}).get(symbol, [])
            for bar in bars:
                candle = _parse_bar(bar, interval)
                if candle is not None and start <= candle.ts < end:
                    out.append(candle)
            token = data.get("next_page_token")
            if not token:
                return out
            params["page_token"] = token
        raise InvalidResponseError("alpaca: too many result pages; narrow the requested date range")

    def fetch_quote(self, symbol: str) -> Quote:
        client = self._require_client()
        feed = self.live_feed
        data = client.get_json("/v2/stocks/quotes/latest", {"symbols": symbol, "feed": feed})
        try:
            q = data["quotes"][symbol]
            bid = Decimal(str(q.get("bp", 0)))
            ask = Decimal(str(q.get("ap", 0)))
            return Quote(
                symbol=symbol,
                ts=parse_rfc3339(str(q["t"])),
                bid=bid if bid > 0 else None,
                ask=ask if ask > 0 else None,
                last=None,
                source="alpaca",
                feed=feed,
                is_realtime=feed != "delayed_sip",
                delay_seconds=int(SIP_DELAY.total_seconds()) if feed == "delayed_sip" else 0,
            )
        except (KeyError, TypeError, ValueError, ArithmeticError) as exc:
            raise InvalidResponseError("alpaca: unexpected latest-quote response") from exc

    def check_status(self) -> ProviderStatus:
        if self._client is None:
            return ProviderStatus(
                "alpaca", "not_configured", "ALPACA_API_KEY_ID / ALPACA_API_SECRET_KEY not set", utcnow()
            )
        started = time.perf_counter()
        try:
            self.fetch_quote("AAPL")
        except MarketDataError as exc:
            return ProviderStatus("alpaca", "down", str(exc), utcnow())
        latency = (time.perf_counter() - started) * 1000
        return ProviderStatus(
            "alpaca", "ok", f"Alpaca Market Data reachable (live feed: {self.live_feed})", utcnow(), round(latency, 1)
        )


def _parse_bar(bar: Any, interval: Interval) -> Candle | None:
    try:
        ts = parse_rfc3339(str(bar["t"]))
        if interval is Interval.D1:
            ts = calendar.daily_key(calendar.trading_date(ts))
        elif not calendar.bar_overlaps_session(ts, interval):
            return None
        return Candle(
            ts=ts,
            open=Decimal(str(bar["o"])),
            high=Decimal(str(bar["h"])),
            low=Decimal(str(bar["l"])),
            close=Decimal(str(bar["c"])),
            volume=Decimal(str(bar["v"])),
        )
    except (KeyError, TypeError, ValueError, ArithmeticError) as exc:
        raise InvalidResponseError("alpaca: malformed bar") from exc
