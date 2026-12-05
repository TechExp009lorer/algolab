"""Opt-in checks against the real market-data services (``make test-network``).

They confirm that the live APIs still match the request and response shapes the providers implement.
Skipped unless ``ALGOLAB_RUN_NETWORK_TESTS=1``; the Alpaca checks also need
``ALGOLAB_NETWORK_ALPACA_KEY_ID`` / ``ALGOLAB_NETWORK_ALPACA_SECRET_KEY`` (the regular ``ALPACA_*``
variables are removed for the hermetic suite; ``make test-network`` maps them from ``.env``).
"""

from __future__ import annotations

import os
from datetime import timedelta

import pytest

from algolab.config import Settings, get_settings
from algolab.domain.enums import AssetClass
from algolab.domain.intervals import Interval, utcnow
from algolab.marketdata.alpaca import AlpacaProvider
from algolab.marketdata.coinbase import CoinbaseProvider
from algolab.marketdata.validation import validate_candles

pytestmark = [
    pytest.mark.network,
    pytest.mark.skipif(
        os.environ.get("ALGOLAB_RUN_NETWORK_TESTS") != "1", reason="set ALGOLAB_RUN_NETWORK_TESTS=1 (calls real APIs)"
    ),
]

ALPACA_KEY_ID = os.environ.get("ALGOLAB_NETWORK_ALPACA_KEY_ID", "")
ALPACA_SECRET = os.environ.get("ALGOLAB_NETWORK_ALPACA_SECRET_KEY", "")


def test_coinbase_hourly_candles_quote_and_status() -> None:
    provider = CoinbaseProvider(get_settings())
    end = Interval.H1.floor(utcnow())  # completed candles only
    start = end - timedelta(hours=24)
    candles = provider.fetch_candles("BTC-USD", Interval.H1, start, end)
    assert len(candles) >= 20  # BTC trades around the clock; Coinbase omits only trade-less buckets
    assert all(start <= c.ts < end for c in candles)
    valid, report = validate_candles(candles, Interval.H1, AssetClass.CRYPTO)
    assert report.rejected_count == 0 and len(valid) == len(candles)

    quote = provider.fetch_quote("BTC-USD")
    assert quote.bid is not None and quote.ask is not None and 0 < quote.bid <= quote.ask
    assert quote.is_realtime and not quote.is_synthetic
    assert utcnow() - quote.ts < timedelta(minutes=10)

    assert provider.check_status().state == "ok"


@pytest.mark.skipif(not (ALPACA_KEY_ID and ALPACA_SECRET), reason="Alpaca keys not provided")
def test_alpaca_daily_bars_and_quote() -> None:
    settings = Settings(alpaca_api_key_id=ALPACA_KEY_ID, alpaca_api_secret_key=ALPACA_SECRET)
    provider = AlpacaProvider(settings)
    end = Interval.D1.floor(utcnow())
    candles = provider.fetch_candles("AAPL", Interval.D1, end - timedelta(days=14), end)
    assert len(candles) >= 5  # trading days in two weeks
    _, report = validate_candles(candles, Interval.D1, AssetClass.EQUITY)
    assert report.rejected_count == 0

    quote = provider.fetch_quote("AAPL")
    assert quote.source == "alpaca" and quote.feed == settings.alpaca_live_feed and not quote.is_synthetic
    assert provider.check_status().state == "ok"
