"""Provider registry: maps data-source ids to provider instances (one per process)."""

from __future__ import annotations

import threading

from algolab.config import Settings, get_settings
from algolab.marketdata.alpaca import AlpacaProvider
from algolab.marketdata.base import MarketDataError, MarketDataProvider
from algolab.marketdata.coinbase import CoinbaseProvider
from algolab.marketdata.demo import DemoDataProvider
from algolab.marketdata.simulated import SimulatedFeedProvider

CSV_SOURCE_ID = "csv"


class UnknownSourceError(MarketDataError):
    pass


class ProviderRegistry:
    def __init__(self, settings: Settings, providers: dict[str, MarketDataProvider] | None = None) -> None:
        self.settings = settings
        if providers is not None:
            self._providers = dict(providers)
            return
        self._providers = {
            "coinbase": CoinbaseProvider(settings),
            "alpaca": AlpacaProvider(settings),
            "demo": DemoDataProvider(),
        }
        if settings.enable_simulated_feed:
            self._providers["simulated"] = SimulatedFeedProvider()

    def get(self, source_id: str) -> MarketDataProvider:
        try:
            return self._providers[source_id]
        except KeyError as exc:
            if source_id == "simulated":
                raise UnknownSourceError("The simulated feed is disabled on this server") from exc
            raise UnknownSourceError(f"Unknown market-data source '{source_id}'") from exc

    def all(self) -> list[MarketDataProvider]:
        return list(self._providers.values())

    def ids(self) -> list[str]:
        return list(self._providers)


_registry: ProviderRegistry | None = None
_lock = threading.Lock()


def get_registry() -> ProviderRegistry:
    global _registry
    with _lock:
        if _registry is None:
            _registry = ProviderRegistry(get_settings())
        return _registry


def set_registry(registry: ProviderRegistry | None) -> None:
    """Override the process-wide registry (used by tests)."""
    global _registry
    with _lock:
        _registry = registry
