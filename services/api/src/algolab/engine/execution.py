"""Order management and simulated execution, shared by backtests and live paper trading.

The only difference between historical and live execution is *which reference price* is passed to
:func:`execute_market_order`:

* backtest: the open of the first candle after the decision candle (``PriceSource.NEXT_CANDLE_OPEN``)
* live: the first fresh market quote observed after the signal (``PriceSource.LIVE_QUOTE``)

Everything else — slippage, fees, sizing, minimum sizes, rejections and accounting — is identical.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from algolab.domain.decimal_utils import (
    HUNDRED,
    ONE,
    ZERO,
    bps_to_rate,
    ceil_to_increment,
    floor_to_increment,
    money,
)
from algolab.domain.enums import OrderReason, OrderSide, OrderStatus, PriceSource
from algolab.domain.models import InstrumentSpec
from algolab.engine.portfolio import Portfolio
from algolab.strategies.base import Signal


@dataclass(frozen=True, slots=True)
class CostModel:
    fee_rate: Decimal
    slippage_rate: Decimal

    @classmethod
    def from_bps(cls, fee_bps: Decimal, slippage_bps: Decimal) -> CostModel:
        if fee_bps < 0 or slippage_bps < 0:
            raise ValueError("fees and slippage cannot be negative")
        if fee_bps >= 10000 or slippage_bps >= 10000:
            raise ValueError("fees and slippage must be below 100%")
        return cls(fee_rate=bps_to_rate(fee_bps), slippage_rate=bps_to_rate(slippage_bps))


@dataclass(slots=True)
class OrderTicket:
    """A simulated market order. Mutable status; persisted by the service layer."""

    seq: int
    side: OrderSide
    reason: OrderReason
    decision_ts: datetime  # start ts of the decision candle (signal candle)
    decision_at: datetime  # simulation time the decision was made (decision candle close / stop time)
    requested_notional: Decimal | None  # BUY: cash budget
    requested_quantity: Decimal | None  # SELL: units to sell
    description: str
    status: OrderStatus = OrderStatus.PENDING
    status_reason: str | None = None
    resolved_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class FillOutcome:
    filled: bool
    reason: str | None = None
    quantity: Decimal = ZERO
    price: Decimal = ZERO
    reference_price: Decimal = ZERO
    notional: Decimal = ZERO
    fee: Decimal = ZERO
    slippage_cost: Decimal = ZERO
    realized_pnl: Decimal | None = None


@dataclass(frozen=True, slots=True)
class IgnoredSignal:
    reason: str


def slipped_price(reference: Decimal, side: OrderSide, slippage_rate: Decimal, tick: Decimal) -> Decimal:
    """Apply adverse slippage and round adversely to the instrument's price increment."""
    if reference <= 0:
        raise ValueError("reference price must be positive")
    if side is OrderSide.BUY:
        return ceil_to_increment(reference * (ONE + slippage_rate), tick)
    price = floor_to_increment(reference * (ONE - slippage_rate), tick)
    return price if price > 0 else tick


def fee_for(notional: Decimal, fee_rate: Decimal) -> Decimal:
    return money(notional * fee_rate)


def max_buy_quantity(budget: Decimal, price: Decimal, fee_rate: Decimal, instrument: InstrumentSpec) -> Decimal:
    """Largest quantity (on the increment grid) whose notional plus fee fits within ``budget``."""
    if budget <= 0 or price <= 0:
        return ZERO
    increment = instrument.quantity_increment
    quantity = floor_to_increment(budget / (price * (ONE + fee_rate)), increment)
    # Rounding of notional/fee to cents-of-cents can push the total a hair over budget; step down.
    while quantity > 0:
        notional = money(quantity * price)
        if notional + fee_for(notional, fee_rate) <= budget:
            return quantity
        quantity -= increment
    return ZERO


def decide_order(
    signal: Signal,
    portfolio: Portfolio,
    *,
    has_pending_order: bool,
    allocation_pct: Decimal,
    seq: int,
    decision_at: datetime,
) -> OrderTicket | IgnoredSignal:
    """Translate a strategy signal into an order according to the long-only, single-entry policy."""
    if has_pending_order:
        return IgnoredSignal("an order is already pending execution")
    if signal.side is OrderSide.BUY:
        if not portfolio.is_flat:
            return IgnoredSignal("a long position is already open (scaling in is disabled)")
        budget = money(portfolio.cash * allocation_pct / HUNDRED)
        return OrderTicket(
            seq=seq,
            side=OrderSide.BUY,
            reason=OrderReason.SIGNAL,
            decision_ts=signal.ts,
            decision_at=decision_at,
            requested_notional=budget,
            requested_quantity=None,
            description=signal.reason,
        )
    if portfolio.is_flat:
        return IgnoredSignal("no position is held, so there is nothing to sell (short selling is disabled)")
    return OrderTicket(
        seq=seq,
        side=OrderSide.SELL,
        reason=OrderReason.SIGNAL,
        decision_ts=signal.ts,
        decision_at=decision_at,
        requested_notional=None,
        requested_quantity=portfolio.quantity,
        description=signal.reason,
    )


def execute_market_order(
    order: OrderTicket,
    reference_price: Decimal,
    portfolio: Portfolio,
    instrument: InstrumentSpec,
    costs: CostModel,
) -> FillOutcome:
    """Simulate a market order at ``reference_price`` and apply it to ``portfolio`` if it fills."""
    if order.status is not OrderStatus.PENDING:
        raise ValueError(f"order {order.seq} is not pending")
    if reference_price <= 0:
        return FillOutcome(filled=False, reason="invalid reference price")

    price = slipped_price(reference_price, order.side, costs.slippage_rate, instrument.price_increment)

    if order.side is OrderSide.BUY:
        requested = order.requested_notional or ZERO
        budget = min(requested, portfolio.cash)
        quantity = max_buy_quantity(budget, price, costs.fee_rate, instrument)
        if quantity <= 0 or quantity < instrument.min_quantity:
            return FillOutcome(
                filled=False,
                reason=(
                    f"insufficient cash: budget {budget:.2f} cannot buy the minimum quantity "
                    f"{instrument.min_quantity.normalize():f} at {price:f} including fees"
                ),
                reference_price=reference_price,
                price=price,
            )
        notional = money(quantity * price)
        if notional < instrument.min_notional:
            return FillOutcome(
                filled=False,
                reason=f"order notional {notional:.2f} is below the instrument minimum {instrument.min_notional:f}",
                reference_price=reference_price,
                price=price,
            )
        fee = fee_for(notional, costs.fee_rate)
        portfolio.buy(quantity, notional, fee)
        return FillOutcome(
            filled=True,
            quantity=quantity,
            price=price,
            reference_price=reference_price,
            notional=notional,
            fee=fee,
            slippage_cost=money((price - reference_price) * quantity),
        )

    # SELL
    requested_qty = order.requested_quantity or ZERO
    if portfolio.quantity <= 0:
        return FillOutcome(filled=False, reason="no position to sell", reference_price=reference_price, price=price)
    if requested_qty <= 0:
        return FillOutcome(filled=False, reason="sell quantity must be positive", reference_price=reference_price)
    if requested_qty > portfolio.quantity:
        return FillOutcome(
            filled=False,
            reason=(
                f"requested quantity {requested_qty.normalize():f} exceeds position "
                f"{portfolio.quantity.normalize():f} (overselling prevented)"
            ),
            reference_price=reference_price,
            price=price,
        )
    notional = money(requested_qty * price)
    fee = fee_for(notional, costs.fee_rate)
    realized = portfolio.sell(requested_qty, notional, fee)
    return FillOutcome(
        filled=True,
        quantity=requested_qty,
        price=price,
        reference_price=reference_price,
        notional=notional,
        fee=fee,
        slippage_cost=money((reference_price - price) * requested_qty),
        realized_pnl=realized,
    )


__all__ = [
    "CostModel",
    "FillOutcome",
    "IgnoredSignal",
    "OrderTicket",
    "PriceSource",
    "decide_order",
    "execute_market_order",
    "fee_for",
    "max_buy_quantity",
    "slipped_price",
]
