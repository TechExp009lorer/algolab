from __future__ import annotations

import random
from datetime import UTC, datetime
from decimal import Decimal

import pytest

from algolab.domain.decimal_utils import money
from algolab.domain.enums import OrderReason, OrderSide, OrderStatus
from algolab.engine.execution import (
    CostModel,
    IgnoredSignal,
    OrderTicket,
    decide_order,
    execute_market_order,
    max_buy_quantity,
    slipped_price,
)
from algolab.engine.portfolio import InsufficientFundsError, OversellError, Portfolio
from algolab.strategies.base import Signal
from tests.helpers import CRYPTO, EQUITY, D

NOW = datetime(2024, 1, 1, tzinfo=UTC)


def order(side: OrderSide, notional=None, quantity=None, seq=1) -> OrderTicket:
    return OrderTicket(
        seq=seq,
        side=side,
        reason=OrderReason.SIGNAL,
        decision_ts=NOW,
        decision_at=NOW,
        requested_notional=None if notional is None else D(notional),
        requested_quantity=None if quantity is None else D(quantity),
        description="test",
    )


# ------------------------------------------------------------------ portfolio accounting -------


def test_initial_balance():
    p = Portfolio.with_cash(D("10000"))
    assert p.cash == D("10000") and p.quantity == 0 and p.cost_basis == 0 and p.realized_pnl == 0
    assert p.equity(D("123.45")) == D("10000")


def test_buy_capitalizes_fee_into_cost_basis():
    p = Portfolio.with_cash(D("1000"))
    p.buy(D("2"), D("200"), D("0.2"))
    assert p.cash == D("799.8")
    assert p.quantity == D("2")
    assert p.cost_basis == D("200.2")
    assert p.average_cost == D("100.1")
    assert p.fees_paid == D("0.2")


def test_sell_realizes_pnl_net_of_both_fees():
    p = Portfolio.with_cash(D("1000"))
    p.buy(D("2"), D("200"), D("0.2"))
    realized = p.sell(D("2"), D("240"), D("0.24"))
    assert realized == D("240") - D("0.24") - D("200.2")
    assert p.cash == D("1000") + realized
    assert p.quantity == 0 and p.cost_basis == 0


def test_partial_sell_uses_average_cost():
    p = Portfolio.with_cash(D("10000"))
    p.buy(D("1"), D("100"), D("0"))
    p.buy(D("1"), D("200"), D("0"))  # average cost 150
    realized = p.sell(D("1"), D("180"), D("0"))
    assert realized == D("30")
    assert p.cost_basis == D("150") and p.quantity == D("1")
    assert p.unrealized_pnl(D("160")) == D("10")


def test_oversell_and_insufficient_funds_raise():
    p = Portfolio.with_cash(D("100"))
    with pytest.raises(InsufficientFundsError):
        p.buy(D("1"), D("100"), D("0.1"))
    p.buy(D("1"), D("50"), D("0"))
    with pytest.raises(OversellError):
        p.sell(D("2"), D("100"), D("0"))


def test_equity_identity_holds_for_random_operation_sequences():
    rng = random.Random(1234)
    for _ in range(50):
        p = Portfolio.with_cash(D("50000"))
        for _ in range(40):
            price = D(str(round(rng.uniform(10, 500), 2)))
            if p.quantity == 0 or rng.random() < 0.5:
                qty = D(str(round(rng.uniform(0.001, 5), 6)))
                notional = money(qty * price)
                fee = money(notional * D("0.0015"))
                if notional + fee <= p.cash:
                    p.buy(qty, notional, fee)
            else:
                qty = min(p.quantity, D(str(round(rng.uniform(0.001, 5), 6))))
                notional = money(qty * price)
                p.sell(qty, notional, money(notional * D("0.0015")))
            mark = D(str(round(rng.uniform(10, 500), 2)))
            # equity - starting == realized + unrealized, exactly
            assert p.equity(mark) - p.starting_cash == p.realized_pnl + p.unrealized_pnl(mark)
            assert p.cash >= 0 and p.quantity >= 0


# ------------------------------------------------------------------ execution model ------------


def test_slippage_is_adverse_and_tick_rounded():
    tick = D("0.01")
    assert slipped_price(D("100"), OrderSide.BUY, D("0.0005"), tick) == D("100.05")
    assert slipped_price(D("100"), OrderSide.SELL, D("0.0005"), tick) == D("99.95")
    # rounding direction: buys round up, sells round down
    assert slipped_price(D("100.001"), OrderSide.BUY, D("0"), tick) == D("100.01")
    assert slipped_price(D("100.009"), OrderSide.SELL, D("0"), tick) == D("100.00")


def test_max_buy_quantity_never_exceeds_budget():
    for budget in ("10000", "999.99", "123.45", "1"):
        q = max_buy_quantity(D(budget), D("102.06"), D("0.001"), CRYPTO)
        notional = money(q * D("102.06"))
        assert notional + money(notional * D("0.001")) <= D(budget)
        q_next = q + CRYPTO.quantity_increment
        n_next = money(q_next * D("102.06"))
        assert n_next + money(n_next * D("0.001")) > D(budget)


def test_whole_share_sizing_for_equities():
    assert max_buy_quantity(D("1000"), D("190.10"), D("0"), EQUITY) == D("5")


def test_buy_fill_applies_fee_and_slippage():
    p = Portfolio.with_cash(D("10000"))
    costs = CostModel.from_bps(D("10"), D("5"))
    out = execute_market_order(order(OrderSide.BUY, notional="10000"), D("102"), p, CRYPTO, costs)
    assert out.filled
    assert out.price == D("102.06")
    assert out.quantity == D("97.88369576")
    assert out.notional == D("9990.00998927")
    assert out.fee == D("9.99000999")
    assert out.slippage_cost == money(D("0.06") * out.quantity)
    assert p.cash == D("10000") - out.notional - out.fee


def test_insufficient_balance_rejection():
    p = Portfolio.with_cash(D("100"))
    out = execute_market_order(
        order(OrderSide.BUY, notional="100"), D("190"), p, EQUITY, CostModel.from_bps(D("10"), D("0"))
    )
    assert not out.filled
    assert "insufficient cash" in (out.reason or "")
    assert p.cash == D("100") and p.quantity == 0


def test_min_notional_rejection():
    p = Portfolio.with_cash(D("0.50"))
    out = execute_market_order(
        order(OrderSide.BUY, notional="0.50"), D("100"), p, CRYPTO, CostModel.from_bps(D("0"), D("0"))
    )
    assert not out.filled and "below the instrument minimum" in (out.reason or "")


def test_overselling_prevented():
    p = Portfolio.with_cash(D("1000"))
    p.buy(D("1"), D("100"), D("0"))
    out = execute_market_order(
        order(OrderSide.SELL, quantity="2"), D("110"), p, EQUITY, CostModel.from_bps(D("0"), D("0"))
    )
    assert not out.filled and "overselling prevented" in (out.reason or "")
    assert p.quantity == D("1")


def test_sell_without_position_rejected():
    p = Portfolio.with_cash(D("1000"))
    out = execute_market_order(
        order(OrderSide.SELL, quantity="1"), D("110"), p, EQUITY, CostModel.from_bps(D("0"), D("0"))
    )
    assert not out.filled and out.reason == "no position to sell"


def test_cost_model_validation():
    with pytest.raises(ValueError):
        CostModel.from_bps(D("-1"), D("0"))
    with pytest.raises(ValueError):
        CostModel.from_bps(D("10000"), D("0"))


# ------------------------------------------------------------------ order decisions ------------


def sig(side: OrderSide) -> Signal:
    return Signal(NOW, side, "test", {})


def test_buy_signal_when_flat_creates_order_with_allocation():
    p = Portfolio.with_cash(D("10000"))
    d = decide_order(sig(OrderSide.BUY), p, has_pending_order=False, allocation_pct=D("25"), seq=1, decision_at=NOW)
    assert isinstance(d, OrderTicket)
    assert d.requested_notional == D("2500") and d.status is OrderStatus.PENDING


def test_redundant_signals_are_ignored():
    p = Portfolio.with_cash(D("10000"))
    assert isinstance(
        decide_order(sig(OrderSide.SELL), p, has_pending_order=False, allocation_pct=D("100"), seq=1, decision_at=NOW),
        IgnoredSignal,
    )
    p.buy(D("1"), D("100"), D("0"))
    assert isinstance(
        decide_order(sig(OrderSide.BUY), p, has_pending_order=False, allocation_pct=D("100"), seq=1, decision_at=NOW),
        IgnoredSignal,
    )
    sell = decide_order(
        sig(OrderSide.SELL), p, has_pending_order=False, allocation_pct=D("100"), seq=1, decision_at=NOW
    )
    assert isinstance(sell, OrderTicket) and sell.requested_quantity == D("1")
    assert isinstance(
        decide_order(sig(OrderSide.SELL), p, has_pending_order=True, allocation_pct=D("100"), seq=2, decision_at=NOW),
        IgnoredSignal,
    )


def test_decimal_amounts_are_exact():
    assert Decimal("0.1") + Decimal("0.2") == Decimal("0.3")
