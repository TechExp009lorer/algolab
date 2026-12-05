"""Result records produced by the engine (pure data; mapped to DB rows by the service layer)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any

from algolab.domain.decimal_utils import HUNDRED, ZERO
from algolab.domain.enums import EventSeverity, EventType, OrderSide, PriceSource

PRICE_QUANT = Decimal("0.0000000001")
PCT_QUANT = Decimal("0.0001")


@dataclass(frozen=True, slots=True)
class FillRecord:
    seq: int
    order_seq: int
    side: OrderSide
    ts: datetime
    quantity: Decimal
    price: Decimal
    reference_price: Decimal
    notional: Decimal
    fee: Decimal
    slippage_cost: Decimal
    realized_pnl: Decimal | None
    price_source: PriceSource
    source_ts: datetime
    cash_after: Decimal
    position_after: Decimal


@dataclass(frozen=True, slots=True)
class TradeRecord:
    """A completed round trip: position opened from flat and closed back to flat.

    ``net_pnl`` equals the sum of realized P&L of the exit fills (net of buy *and* sell fees);
    ``return_pct`` is ``net_pnl / (entry notional + entry fees)``.
    """

    seq: int
    entry_order_seq: int
    exit_order_seq: int
    entry_ts: datetime
    exit_ts: datetime
    quantity: Decimal
    entry_price: Decimal
    exit_price: Decimal
    entry_notional: Decimal
    exit_notional: Decimal
    fees: Decimal
    gross_pnl: Decimal
    net_pnl: Decimal
    return_pct: Decimal
    bars_held: int | None


@dataclass(frozen=True, slots=True)
class OpenPositionRecord:
    entry_ts: datetime
    entry_order_seq: int
    quantity: Decimal
    average_cost: Decimal
    cost_basis: Decimal
    mark_price: Decimal
    mark_ts: datetime
    market_value: Decimal
    unrealized_pnl: Decimal
    unrealized_pct: Decimal | None


@dataclass(frozen=True, slots=True)
class EquityPoint:
    ts: datetime
    cash: Decimal
    position_quantity: Decimal
    position_value: Decimal
    equity: Decimal
    mark_price: Decimal
    benchmark_equity: Decimal | None
    drawdown_pct: Decimal


@dataclass(frozen=True, slots=True)
class EventRecord:
    ts: datetime | None
    type: EventType
    message: str
    severity: EventSeverity = EventSeverity.INFO
    payload: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class OpenTrade:
    entry_ts: datetime
    entry_order_seq: int
    entry_bar: int | None
    buy_qty: Decimal = ZERO
    buy_notional: Decimal = ZERO
    buy_fees: Decimal = ZERO
    sell_qty: Decimal = ZERO
    sell_notional: Decimal = ZERO
    sell_fees: Decimal = ZERO
    realized: Decimal = ZERO


class TradeTracker:
    """Builds round-trip trade records from the fill stream (works for partial exits too)."""

    def __init__(self, start_seq: int = 1) -> None:
        self._open: OpenTrade | None = None
        self._next_seq = start_seq
        self.trades: list[TradeRecord] = []

    @property
    def open_trade(self) -> OpenTrade | None:
        return self._open

    def restore_open_trade(self, trade: OpenTrade | None) -> None:
        self._open = trade

    def on_fill(self, fill: FillRecord, bar_index: int | None = None) -> TradeRecord | None:
        if fill.side is OrderSide.BUY:
            if self._open is None:
                self._open = OpenTrade(entry_ts=fill.ts, entry_order_seq=fill.order_seq, entry_bar=bar_index)
            self._open.buy_qty += fill.quantity
            self._open.buy_notional += fill.notional
            self._open.buy_fees += fill.fee
            return None
        if self._open is None:  # pragma: no cover - guarded by accounting (cannot sell when flat)
            raise RuntimeError("sell fill without an open trade")
        t = self._open
        t.sell_qty += fill.quantity
        t.sell_notional += fill.notional
        t.sell_fees += fill.fee
        t.realized += fill.realized_pnl or ZERO
        if fill.position_after != 0:
            return None
        entry_cost = t.buy_notional + t.buy_fees
        record = TradeRecord(
            seq=self._next_seq,
            entry_order_seq=t.entry_order_seq,
            exit_order_seq=fill.order_seq,
            entry_ts=t.entry_ts,
            exit_ts=fill.ts,
            quantity=t.buy_qty,
            entry_price=(t.buy_notional / t.buy_qty).quantize(PRICE_QUANT),
            exit_price=(t.sell_notional / t.sell_qty).quantize(PRICE_QUANT),
            entry_notional=t.buy_notional,
            exit_notional=t.sell_notional,
            fees=t.buy_fees + t.sell_fees,
            gross_pnl=t.sell_notional - t.buy_notional,
            net_pnl=t.realized,
            return_pct=(t.realized / entry_cost * HUNDRED).quantize(PCT_QUANT) if entry_cost else ZERO,
            bars_held=(bar_index - t.entry_bar) if bar_index is not None and t.entry_bar is not None else None,
        )
        self._next_seq += 1
        self.trades.append(record)
        self._open = None
        return record
