"""Provider clients exercised through httpx.MockTransport (real parsing, retry and pagination code)."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import httpx
import pytest
from pydantic import SecretStr

from algolab.config import Settings
from algolab.domain.intervals import Interval
from algolab.marketdata.alpaca import AlpacaProvider
from algolab.marketdata.base import (
    InvalidResponseError,
    ProviderAuthError,
    ProviderNotConfiguredError,
    ProviderRequestError,
    RateLimitedError,
)
from algolab.marketdata.coinbase import MAX_CANDLES_PER_REQUEST, CoinbaseProvider
from algolab.marketdata.http import ProviderHttpClient, TokenBucket


def client(
    handler: Any, *, retries: int = 3, sleeps: list[float] | None = None, provider: str = "test"
) -> ProviderHttpClient:
    record = sleeps if sleeps is not None else []
    return ProviderHttpClient(
        provider=provider,
        base_url="https://example.test",
        max_retries=retries,
        transport=httpx.MockTransport(handler),
        sleep=record.append,
    )


# ------------------------------------------------------------------ resilient HTTP client ------


def test_retries_5xx_with_bounded_exponential_backoff_then_succeeds() -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] < 3:
            return httpx.Response(503, json={"message": "unavailable"})
        return httpx.Response(200, json={"ok": 1.5})

    sleeps: list[float] = []
    data = client(handler, sleeps=sleeps).get_json("/x")
    assert data == {"ok": Decimal("1.5")}  # floats parsed as Decimal
    assert calls["n"] == 3
    assert len(sleeps) == 2
    assert 0.25 <= sleeps[0] <= 0.5 and 0.5 <= sleeps[1] <= 1.0  # base 0.5 * 2^attempt with jitter
    assert all(s <= 8.0 for s in sleeps)


def test_rate_limit_honours_retry_after_and_gives_up_after_max_retries() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, headers={"Retry-After": "2"}, json={"message": "slow down"})

    sleeps: list[float] = []
    with pytest.raises(RateLimitedError):
        client(handler, retries=2, sleeps=sleeps).get_json("/x")
    assert sleeps == [2.0, 2.0]


def test_client_errors_are_not_retried() -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(400, json={"message": "bad granularity"})

    with pytest.raises(ProviderRequestError, match="bad granularity"):
        client(handler).get_json("/x")
    assert calls["n"] == 1


def test_auth_errors_surface_immediately() -> None:
    with pytest.raises(ProviderAuthError):
        client(lambda r: httpx.Response(401, json={"message": "forbidden"})).get_json("/x")


def test_network_errors_are_retried_then_reported() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("boom", request=request)

    sleeps: list[float] = []
    with pytest.raises(Exception, match="network error"):
        client(handler, retries=2, sleeps=sleeps).get_json("/x")
    assert len(sleeps) == 2


def test_invalid_json_is_rejected() -> None:
    with pytest.raises(InvalidResponseError):
        client(lambda r: httpx.Response(200, content=b"<html>")).get_json("/x")


def test_token_bucket_throttles() -> None:
    now = {"t": 0.0}
    waits: list[float] = []

    def sleep(seconds: float) -> None:
        waits.append(seconds)
        now["t"] += seconds

    bucket = TokenBucket(rate_per_second=2.0, burst=1, clock=lambda: now["t"], sleep=sleep)
    bucket.acquire()
    bucket.acquire()
    bucket.acquire()
    assert waits == [pytest.approx(0.5), pytest.approx(0.5)]


# ------------------------------------------------------------------ Coinbase ------------------


def coinbase_rows(start: datetime, count: int, step: timedelta) -> list[list[float]]:
    rows = []
    for i in range(count):
        ts = int((start + step * i).timestamp())
        rows.append([ts, 99.5 + i, 101.25 + i, 100.0 + i, 100.75 + i, 12.5])
    return list(reversed(rows))  # Coinbase returns newest first


def test_coinbase_paginates_in_300_candle_chunks_and_parses_columns() -> None:
    requests: list[httpx.Request] = []
    start = datetime(2024, 1, 1, tzinfo=UTC)

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        assert request.url.path == "/products/BTC-USD/candles"
        assert request.headers["User-Agent"]
        params = request.url.params
        chunk_start = datetime.fromisoformat(params["start"].replace("Z", "+00:00"))
        chunk_end = datetime.fromisoformat(params["end"].replace("Z", "+00:00"))
        count = int((chunk_end - chunk_start) / timedelta(hours=1)) + 1
        assert count <= MAX_CANDLES_PER_REQUEST
        return httpx.Response(200, json=coinbase_rows(chunk_start, count, timedelta(hours=1)))

    settings = Settings()
    provider = CoinbaseProvider(settings, client=client(handler, provider="coinbase"))
    provider._client._client.headers["User-Agent"] = settings.market_data_user_agent
    end = start + timedelta(hours=700)
    candles = provider.fetch_candles("BTC-USD", Interval.H1, start, end)
    assert len(requests) == 3  # 300 + 300 + 100
    assert requests[0].url.params["granularity"] == "3600"
    assert len(candles) == 700
    first = min(candles, key=lambda c: c.ts)
    # columns are [time, low, high, open, close, volume]
    assert (first.open, first.high, first.low, first.close, first.volume) == (
        Decimal("100.0"),
        Decimal("101.25"),
        Decimal("99.5"),
        Decimal("100.75"),
        Decimal("12.5"),
    )
    assert all(start <= c.ts < end for c in candles)


def test_coinbase_drops_candles_outside_the_requested_range() -> None:
    start = datetime(2024, 1, 1, 5, tzinfo=UTC)

    def handler(request: httpx.Request) -> httpx.Response:
        # the API may include buckets that start before `start`
        return httpx.Response(200, json=coinbase_rows(start - timedelta(hours=2), 6, timedelta(hours=1)))

    provider = CoinbaseProvider(Settings(), client=client(handler))
    candles = provider.fetch_candles("BTC-USD", Interval.H1, start, start + timedelta(hours=4))
    # half-open window [05:00, 09:00): the 03:00 and 04:00 buckets are dropped
    assert [c.ts.hour for c in sorted(candles, key=lambda c: c.ts)] == [5, 6, 7, 8]


def test_coinbase_rejects_malformed_payloads() -> None:
    provider = CoinbaseProvider(Settings(), client=client(lambda r: httpx.Response(200, json={"message": "NotFound"})))
    with pytest.raises(InvalidResponseError, match="NotFound"):
        provider.fetch_candles(
            "BTC-USD", Interval.D1, datetime(2024, 1, 1, tzinfo=UTC), datetime(2024, 1, 5, tzinfo=UTC)
        )
    bad_row = CoinbaseProvider(Settings(), client=client(lambda r: httpx.Response(200, json=[[1704067200, "x"]])))
    with pytest.raises(InvalidResponseError):
        bad_row.fetch_candles(
            "BTC-USD", Interval.D1, datetime(2024, 1, 1, tzinfo=UTC), datetime(2024, 1, 5, tzinfo=UTC)
        )


def test_coinbase_quote_uses_ticker_fields() -> None:
    payload = {
        "ask": "81456.23",
        "bid": "81456.22",
        "price": "81456.23",
        "size": "0.1",
        "time": "2026-10-17T14:50:49.200161611Z",
        "trade_id": 1,
        "volume": "1",
    }
    provider = CoinbaseProvider(Settings(), client=client(lambda r: httpx.Response(200, json=payload)))
    quote = provider.fetch_quote("BTC-USD")
    assert quote.bid == Decimal("81456.22") and quote.ask == Decimal("81456.23")
    assert quote.ts == datetime(2026, 10, 17, 14, 50, 49, 200161, tzinfo=UTC)  # nanoseconds truncated
    assert quote.price_for(True) == Decimal("81456.23") and quote.price_for(False) == Decimal("81456.22")
    assert quote.is_realtime and not quote.is_synthetic


# ------------------------------------------------------------------ Alpaca --------------------


def alpaca_settings(**overrides: Any) -> Settings:
    base = {
        "alpaca_api_key_id": SecretStr("key"),
        "alpaca_api_secret_key": SecretStr("secret"),
        "alpaca_subscription": "algo_trader_plus",
    }
    base.update(overrides)
    return Settings(**base)


def test_alpaca_requires_credentials() -> None:
    provider = AlpacaProvider(Settings(alpaca_api_key_id=None, alpaca_api_secret_key=None))
    assert not provider.is_configured()
    with pytest.raises(ProviderNotConfiguredError, match="ALPACA_API_KEY_ID"):
        provider.fetch_candles("AAPL", Interval.D1, datetime(2024, 1, 1, tzinfo=UTC), datetime(2024, 2, 1, tzinfo=UTC))
    assert provider.check_status().state == "not_configured"


def test_alpaca_paginates_normalizes_daily_bars_and_drops_extended_hours() -> None:
    pages = [
        {
            "bars": {
                "AAPL": [
                    {
                        "t": "2024-01-02T05:00:00Z",
                        "o": 187.15,
                        "h": 188.44,
                        "l": 183.89,
                        "c": 185.64,
                        "v": 82488700,
                        "n": 1,
                        "vw": 185.0,
                    },
                    {
                        "t": "2024-01-03T05:00:00Z",
                        "o": 184.22,
                        "h": 185.88,
                        "l": 183.43,
                        "c": 184.25,
                        "v": 58414500,
                        "n": 1,
                        "vw": 184.0,
                    },
                ]
            },
            "next_page_token": "abc",
        },
        {
            "bars": {
                "AAPL": [
                    {
                        "t": "2024-01-04T05:00:00Z",
                        "o": 182.15,
                        "h": 183.09,
                        "l": 180.88,
                        "c": 181.91,
                        "v": 71983600,
                        "n": 1,
                        "vw": 182.0,
                    },
                ]
            },
            "next_page_token": None,
        },
    ]
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, content=json.dumps(pages[len(seen) - 1]).encode())

    provider = AlpacaProvider(alpaca_settings(), client=client(handler, provider="alpaca"))
    candles = provider.fetch_candles(
        "AAPL", Interval.D1, datetime(2024, 1, 1, tzinfo=UTC), datetime(2024, 1, 5, tzinfo=UTC)
    )
    assert [c.ts for c in candles] == [datetime(2024, 1, d, tzinfo=UTC) for d in (2, 3, 4)]  # keyed by trading date
    assert seen[0].url.params["timeframe"] == "1Day" and seen[0].url.params["adjustment"] == "split"
    assert seen[1].url.params["page_token"] == "abc"

    intraday = {
        "bars": {
            "AAPL": [
                {
                    "t": "2024-01-02T13:00:00Z",
                    "o": 1,
                    "h": 1,
                    "l": 1,
                    "c": 1,
                    "v": 1,
                    "n": 1,
                    "vw": 1,
                },  # 08:00 ET pre-market -> dropped
                {
                    "t": "2024-01-02T14:00:00Z",
                    "o": 2,
                    "h": 2,
                    "l": 2,
                    "c": 2,
                    "v": 1,
                    "n": 1,
                    "vw": 2,
                },  # 09:00 ET bar overlaps 09:30 open
                {
                    "t": "2024-01-02T21:00:00Z",
                    "o": 3,
                    "h": 3,
                    "l": 3,
                    "c": 3,
                    "v": 1,
                    "n": 1,
                    "vw": 3,
                },  # 16:00 ET after close -> dropped
            ]
        },
        "next_page_token": None,
    }
    provider = AlpacaProvider(alpaca_settings(), client=client(lambda r: httpx.Response(200, json=intraday)))
    bars = provider.fetch_candles(
        "AAPL", Interval.H1, datetime(2024, 1, 2, tzinfo=UTC), datetime(2024, 1, 3, tzinfo=UTC)
    )
    assert [c.ts.hour for c in bars] == [14]


def test_alpaca_basic_plan_clamps_recent_sip_requests() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"bars": {}, "next_page_token": None})

    provider = AlpacaProvider(alpaca_settings(alpaca_subscription="basic"), client=client(handler))
    now = datetime.now(tz=UTC)
    provider.fetch_candles("AAPL", Interval.M1, now - timedelta(hours=1), now)
    requested_end = datetime.fromisoformat(seen[0].url.params["end"].replace("Z", "+00:00"))
    assert requested_end <= now - timedelta(minutes=15)


def test_alpaca_quotes_are_labeled_by_feed() -> None:
    payload = {
        "quotes": {
            "AAPL": {
                "t": "2026-10-16T19:59:59.5Z",
                "ap": 230.12,
                "as": 2,
                "bp": 230.1,
                "bs": 1,
                "ax": "V",
                "bx": "V",
                "c": ["R"],
                "z": "C",
            }
        }
    }
    provider = AlpacaProvider(
        alpaca_settings(alpaca_live_feed="delayed_sip"), client=client(lambda r: httpx.Response(200, json=payload))
    )
    quote = provider.fetch_quote("AAPL")
    assert quote.ask == Decimal("230.12") and quote.bid == Decimal("230.1")
    assert quote.is_realtime is False and quote.delay_seconds == 900
    iex = AlpacaProvider(
        alpaca_settings(alpaca_live_feed="iex"), client=client(lambda r: httpx.Response(200, json=payload))
    )
    assert iex.fetch_quote("AAPL").is_realtime is True
    zero = {"quotes": {"AAPL": {**payload["quotes"]["AAPL"], "ap": 0}}}
    no_ask = AlpacaProvider(alpaca_settings(), client=client(lambda r: httpx.Response(200, json=zero)))
    assert no_ask.fetch_quote("AAPL").ask is None  # 0 means "no active ask"
