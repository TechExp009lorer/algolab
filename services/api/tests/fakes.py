"""Deterministic in-memory market-data providers for tests (no network)."""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from algolab.domain.enums import AssetClass
from algolab.domain.intervals import Interval, ensure_utc
from algolab.domain.models import Candle, Quote
from algolab.marketdata.base import (
    MarketDataProvider,
    ProviderInfo,
    ProviderStatus,
    ProviderUnavailableError,
)


def wave_price(ts: datetime, base: float = 100.0) -> Decimal:
    """Deterministic oscillating price (produces regular crossovers)."""
    hours = ts.timestamp() / 3600.0
    value = base * (1 + 0.08 * math.sin(hours / 9.0) + 0.03 * math.sin(hours / 2.3))
    return Decimal(f"{value:.2f}")


def make_candle(ts: datetime, interval: Interval, price_fn: Callable[[datetime], Decimal] = wave_price) -> Candle:
    o = price_fn(ts)
    c = price_fn(ts + interval.delta)
    return Candle(
        ts=ts, open=o, high=max(o, c) + Decimal("0.05"), low=min(o, c) - Decimal("0.05"), close=c, volume=Decimal("10")
    )


@dataclass
class FakeProvider(MarketDataProvider):
    """Configurable fake: deterministic candles, controllable clock, outages, gaps and quotes."""

    provider_id: str = "coinbase"
    asset_classes: frozenset[AssetClass] = frozenset({AssetClass.CRYPTO})
    clock: Callable[[], datetime] = field(default=lambda: datetime.now(tz=UTC))
    fail: bool = False
    missing: set[datetime] = field(default_factory=set)
    quote_age: timedelta = timedelta(seconds=1)
    quote_override: Decimal | None = None
    publish_lag: timedelta = timedelta(0)
    price_fn: Callable[[datetime], Decimal] = wave_price
    calls: list[tuple[str, datetime, datetime]] = field(default_factory=list)
    quote_calls: int = 0

    def __post_init__(self) -> None:
        self.info = ProviderInfo(
            id=self.provider_id,
            name=f"Fake {self.provider_id}",
            description="test provider",
            asset_classes=self.asset_classes,
            intervals=(Interval.M1, Interval.M5, Interval.M15, Interval.H1, Interval.D1),
            supports_historical=True,
            supports_live=True,
            is_synthetic=False,
            requires_credentials=False,
            data_notice="test",
        )

    def fetch_candles(self, symbol: str, interval: Interval, start: datetime, end: datetime) -> list[Candle]:
        self.calls.append((symbol, start, end))
        if self.fail:
            raise ProviderUnavailableError("fake provider is down")
        now = self.clock()
        cursor = interval.floor(ensure_utc(start))
        if cursor < start:
            cursor += interval.delta
        out = []
        while cursor < end and cursor + interval.delta + self.publish_lag <= now:
            if cursor not in self.missing:
                out.append(make_candle(cursor, interval, self.price_fn))
            cursor += interval.delta
        return out

    def fetch_quote(self, symbol: str) -> Quote:
        self.quote_calls += 1
        if self.fail:
            raise ProviderUnavailableError("fake provider is down")
        ts = self.clock() - self.quote_age
        price = self.quote_override if self.quote_override is not None else self.price_fn(ts)
        return Quote(
            symbol=symbol,
            ts=ts,
            bid=price - Decimal("0.01"),
            ask=price + Decimal("0.01"),
            last=price,
            source=self.provider_id,
            feed="fake",
            is_realtime=True,
        )

    def check_status(self) -> ProviderStatus:
        return ProviderStatus(self.provider_id, "down" if self.fail else "ok", "fake", self.clock(), 1.0)


def fast_wave(ts: datetime) -> Decimal:
    """Price with a 12-minute cycle: SMA(2,5) crosses every few 1-minute candles."""
    minutes = ts.timestamp() / 60.0
    return Decimal(f"{100 + 5 * math.sin(2 * math.pi * minutes / 12.0):.2f}")


class MutableClock:
    def __init__(self, start: datetime) -> None:
        self.now = start

    def __call__(self) -> datetime:
        return self.now

    def advance(self, delta: timedelta) -> None:
        self.now += delta
