"""Offline DEMO DATA provider backed by the versioned, checksummed fixture files.

Clearly labeled synthetic data: usable for historical backtests without credentials or internet
access. It never provides live quotes, so a live session can never silently fall back to it.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
from datetime import datetime
from decimal import Decimal
from functools import cached_property
from importlib import resources
from typing import Any

from algolab.domain.enums import AssetClass
from algolab.domain.intervals import Interval, ensure_utc, utcnow
from algolab.domain.models import Candle
from algolab.marketdata.base import (
    InvalidResponseError,
    MarketDataProvider,
    ProviderInfo,
    ProviderStatus,
    UnsupportedRequestError,
)
from algolab.marketdata.demo_generator import FIXTURE_VERSION
from algolab.marketdata.timeutil import parse_rfc3339

DEMO_NOTICE = "DEMO DATA — synthetic, deterministic prices for demonstration and testing. Not real market data."


class FixtureIntegrityError(InvalidResponseError):
    pass


class DemoDataProvider(MarketDataProvider):
    info = ProviderInfo(
        id="demo",
        name="Demo Data (synthetic)",
        description="Versioned synthetic OHLCV fixtures bundled with AlgoLab for offline backtesting.",
        asset_classes=frozenset({AssetClass.CRYPTO, AssetClass.EQUITY}),
        intervals=(Interval.H1, Interval.D1),
        supports_historical=True,
        supports_live=False,
        is_synthetic=True,
        requires_credentials=False,
        data_notice=DEMO_NOTICE,
    )

    def __init__(self, version: str = FIXTURE_VERSION) -> None:
        self.version = version
        self._cache: dict[tuple[str, Interval], list[Candle]] = {}

    def _root(self) -> Any:
        return resources.files("algolab.marketdata").joinpath("fixtures", self.version)

    @cached_property
    def manifest(self) -> dict[str, Any]:
        data: dict[str, Any] = json.loads(self._root().joinpath("manifest.json").read_text())
        return data

    def datasets(self) -> list[dict[str, Any]]:
        return list(self.manifest["datasets"])

    def has_dataset(self, symbol: str, interval: Interval) -> bool:
        return any(d["symbol"] == symbol and d["interval"] == interval.value for d in self.datasets())

    def supports(self, symbol: str, asset_class: AssetClass, interval: Interval) -> bool:
        return super().supports(symbol, asset_class, interval) and self.has_dataset(symbol, interval)

    def load(self, symbol: str, interval: Interval) -> list[Candle]:
        key = (symbol, interval)
        if key in self._cache:
            return self._cache[key]
        entry = next((d for d in self.datasets() if d["symbol"] == symbol and d["interval"] == interval.value), None)
        if entry is None:
            raise UnsupportedRequestError(f"No demo dataset for {symbol} at {interval.value}")
        raw = self._root().joinpath(entry["file"]).read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        if digest != entry["sha256"]:
            raise FixtureIntegrityError(f"demo fixture {entry['file']} failed checksum verification")
        candles = [
            Candle(
                ts=parse_rfc3339(row["timestamp"]),
                open=Decimal(row["open"]),
                high=Decimal(row["high"]),
                low=Decimal(row["low"]),
                close=Decimal(row["close"]),
                volume=Decimal(row["volume"]),
            )
            for row in csv.DictReader(io.StringIO(raw.decode()))
        ]
        self._cache[key] = candles
        return candles

    def checksum(self, symbol: str, interval: Interval) -> str:
        for d in self.datasets():
            if d["symbol"] == symbol and d["interval"] == interval.value:
                return str(d["sha256"])
        raise UnsupportedRequestError(f"No demo dataset for {symbol} at {interval.value}")

    def fetch_candles(self, symbol: str, interval: Interval, start: datetime, end: datetime) -> list[Candle]:
        start, end = ensure_utc(start), ensure_utc(end)
        return [c for c in self.load(symbol, interval) if start <= c.ts < end]

    def check_status(self) -> ProviderStatus:
        try:
            count = len(self.datasets())
        except (OSError, ValueError) as exc:
            return ProviderStatus("demo", "down", f"Demo fixtures unavailable: {exc}", utcnow())
        return ProviderStatus("demo", "ok", f"{count} demo datasets available ({self.version})", utcnow(), 0.0)
