"""Immutable value objects used across layers (no persistence concerns)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from algolab.domain.enums import AssetClass
from algolab.domain.intervals import ensure_utc


@dataclass(frozen=True, slots=True)
class Candle:
    """A completed OHLCV bar. ``ts`` is the UTC start of the bar."""

    ts: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: Decimal

    def __post_init__(self) -> None:
        object.__setattr__(self, "ts", ensure_utc(self.ts))


@dataclass(frozen=True, slots=True)
class InstrumentSpec:
    """Trading constraints for an instrument (precision and minimum sizes)."""

    symbol: str
    asset_class: AssetClass
    price_increment: Decimal
    quantity_increment: Decimal
    min_quantity: Decimal
    min_notional: Decimal
    name: str = ""


@dataclass(frozen=True, slots=True)
class Quote:
    """A market quote used for live paper-trading execution.

    ``is_realtime`` / ``delay_seconds`` describe the feed honestly so the UI never presents delayed or
    venue-limited data as consolidated real-time prices.
    """

    symbol: str
    ts: datetime
    bid: Decimal | None
    ask: Decimal | None
    last: Decimal | None
    source: str
    feed: str
    is_realtime: bool
    delay_seconds: int = 0
    is_synthetic: bool = False

    def __post_init__(self) -> None:
        object.__setattr__(self, "ts", ensure_utc(self.ts))

    def price_for(self, side_is_buy: bool) -> Decimal | None:
        """Executable reference price: ask for buys, bid for sells, falling back to last trade."""
        primary = self.ask if side_is_buy else self.bid
        if primary is not None and primary > 0:
            return primary
        if self.last is not None and self.last > 0:
            return self.last
        return None
