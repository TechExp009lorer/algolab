"""Market-data provider abstraction.

Every provider normalizes its responses into :class:`~algolab.domain.models.Candle` (UTC bar start,
Decimal OHLCV) and :class:`~algolab.domain.models.Quote`. The service layer adds caching, validation
and persistence on top of this interface.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime

from algolab.domain.enums import AssetClass
from algolab.domain.intervals import Interval
from algolab.domain.models import Candle, Quote


class MarketDataError(Exception):
    """Base error for market-data problems (safe to show to users)."""


class ProviderNotConfiguredError(MarketDataError):
    pass


class ProviderAuthError(MarketDataError):
    pass


class ProviderRequestError(MarketDataError):
    pass


class ProviderUnavailableError(MarketDataError):
    pass


class RateLimitedError(ProviderUnavailableError):
    pass


class InvalidResponseError(MarketDataError):
    pass


class UnsupportedRequestError(MarketDataError):
    pass


@dataclass(frozen=True, slots=True)
class ProviderStatus:
    source: str
    state: str  # ok | degraded | down | not_configured | disabled
    message: str
    checked_at: datetime
    latency_ms: float | None = None


@dataclass(frozen=True, slots=True)
class ProviderInfo:
    id: str
    name: str
    description: str
    asset_classes: frozenset[AssetClass]
    intervals: tuple[Interval, ...]
    supports_historical: bool
    supports_live: bool
    is_synthetic: bool
    requires_credentials: bool
    data_notice: str
    symbols: frozenset[str] | None = field(default=None)  # None = any instrument of the asset class


class MarketDataProvider(ABC):
    info: ProviderInfo

    @property
    def id(self) -> str:
        return self.info.id

    def is_configured(self) -> bool:
        return True

    def supports(self, symbol: str, asset_class: AssetClass, interval: Interval) -> bool:
        if asset_class not in self.info.asset_classes or interval not in self.info.intervals:
            return False
        return self.info.symbols is None or symbol in self.info.symbols

    @abstractmethod
    def fetch_candles(self, symbol: str, interval: Interval, start: datetime, end: datetime) -> list[Candle]:
        """Candles whose start is in [start, end). May include the in-progress candle; callers filter."""

    def fetch_quote(self, symbol: str) -> Quote:
        raise UnsupportedRequestError(f"{self.info.name} does not provide live quotes")

    @abstractmethod
    def check_status(self) -> ProviderStatus: ...
