"""Instrument catalog seeded into the database (precision values mirror the venues' published specs:
Coinbase BTC-USD/ETH-USD use a 0.01 USD quote increment, 1e-8 base increment and a 1 USD minimum;
US equities are simulated in whole shares with a 0.01 USD tick)."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from algolab.domain.enums import AssetClass
from algolab.domain.models import InstrumentSpec


@dataclass(frozen=True, slots=True)
class InstrumentSeed:
    symbol: str
    name: str
    asset_class: AssetClass
    exchange: str
    base_currency: str
    quote_currency: str
    price_increment: Decimal
    quantity_increment: Decimal
    min_quantity: Decimal
    min_notional: Decimal
    default_source: str

    def spec(self) -> InstrumentSpec:
        return InstrumentSpec(
            symbol=self.symbol,
            asset_class=self.asset_class,
            price_increment=self.price_increment,
            quantity_increment=self.quantity_increment,
            min_quantity=self.min_quantity,
            min_notional=self.min_notional,
            name=self.name,
        )


def _crypto(symbol: str, name: str, base: str) -> InstrumentSeed:
    return InstrumentSeed(
        symbol=symbol,
        name=name,
        asset_class=AssetClass.CRYPTO,
        exchange="Coinbase Exchange",
        base_currency=base,
        quote_currency="USD",
        price_increment=Decimal("0.01"),
        quantity_increment=Decimal("0.00000001"),
        min_quantity=Decimal("0.00000001"),
        min_notional=Decimal("1"),
        default_source="coinbase",
    )


def _equity(symbol: str, name: str, exchange: str = "NASDAQ") -> InstrumentSeed:
    return InstrumentSeed(
        symbol=symbol,
        name=name,
        asset_class=AssetClass.EQUITY,
        exchange=exchange,
        base_currency=symbol,
        quote_currency="USD",
        price_increment=Decimal("0.01"),
        quantity_increment=Decimal("1"),
        min_quantity=Decimal("1"),
        min_notional=Decimal("1"),
        default_source="alpaca",
    )


INSTRUMENTS: tuple[InstrumentSeed, ...] = (
    _crypto("BTC-USD", "Bitcoin / US Dollar", "BTC"),
    _crypto("ETH-USD", "Ether / US Dollar", "ETH"),
    _equity("AAPL", "Apple Inc."),
    _equity("MSFT", "Microsoft Corporation"),
    _equity("NVDA", "NVIDIA Corporation"),
    _equity("TSLA", "Tesla, Inc."),
    _equity("AMZN", "Amazon.com, Inc."),
)

INSTRUMENTS_BY_SYMBOL = {i.symbol: i for i in INSTRUMENTS}
