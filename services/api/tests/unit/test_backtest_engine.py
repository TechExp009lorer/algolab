from __future__ import annotations

from dataclasses import asdict
from datetime import timedelta
from decimal import Decimal
from itertools import pairwise

import pytest

from algolab.domain.enums import EventType, OrderSide, OrderStatus, PriceSource
from algolab.domain.intervals import Interval
from algolab.engine.backtest import BacktestConfig, BacktestInputError, run_backtest
from algolab.strategies import create_strategy
from tests.helpers import CRYPTO, EQUITY, T0, D, ScriptedStrategy, candle, candles_from_closes, random_walk

DAY = timedelta(days=1)


def config(**overrides) -> BacktestConfig:
    base = {
        "starting_capital": D("10000"),
        "allocation_pct": D("100"),
        "fee_bps": D("10"),
        "slippage_bps": D("5"),
        "interval": Interval.D1,
    }
    base.update(overrides)
    return BacktestConfig(**base)


def scenario_candles():
    return [
        candle(0, 100, c=100),
        candle(1, 100, c=101),  # BUY signal at close
        candle(2, 102, c=104),  # BUY fills at this open
        candle(3, 105, c=108),  # SELL signal at close
        candle(4, 110, c=109),  # SELL fills at this open
        candle(5, 109, c=107),
    ]


def run_scenario(script, candles=None, cfg=None, instrument=CRYPTO, window_start=T0, window_end=None):
    candles = candles or scenario_candles()
    return run_backtest(
        candles=candles,
        window_start=window_start,
        window_end=window_end or (candles[-1].ts + DAY),
        strategy=ScriptedStrategy(script),
        instrument=instrument,
        config=cfg or config(),
    )


def test_hand_computed_round_trip():
    r = run_scenario({1: OrderSide.BUY, 3: OrderSide.SELL})
    buy, sell = r.fills
    # next-candle execution: fills at the open of the candle after the signal
    assert buy.ts == T0 + 2 * DAY and buy.reference_price == D("102")
    assert sell.ts == T0 + 4 * DAY and sell.reference_price == D("110")
    assert buy.price_source is PriceSource.NEXT_CANDLE_OPEN
    # slippage and fees
    assert buy.price == D("102.06") and buy.quantity == D("97.88369576")
    assert buy.notional == D("9990.00998927") and buy.fee == D("9.99000999")
    assert sell.price == D("109.94") and sell.notional == D("10761.33351185") and sell.fee == D("10.76133351")
    # realized P&L and final cash
    assert sell.realized_pnl == D("750.57217908")
    assert r.portfolio.cash == D("10750.57217908")
    assert r.portfolio.quantity == 0
    # equity snapshots marked at closes
    eq = {p.ts: p.equity for p in r.equity_curve}
    assert eq[T0 + 2 * DAY] == D("10179.90435978")
    assert eq[T0 + 3 * DAY] == D("10571.43914282")
    assert eq[T0 + 5 * DAY] == D("10750.57217908")
    # completed trade record
    (trade,) = r.trades
    assert trade.net_pnl == D("750.57217908")
    assert trade.fees == buy.fee + sell.fee
    assert trade.return_pct == D("7.5057")
    assert trade.bars_held == 2
    # metrics
    m = r.metrics
    assert m.net_pnl == D("750.57217908") and m.return_pct == D("7.5057")
    assert m.realized_pnl == D("750.57217908") and m.unrealized_pnl == 0
    assert m.closed_trades == 1 and m.win_rate_pct == D("100.0000")
    assert m.profit_factor is None and m.profit_factor_status == "no_losing_trades"
    assert m.total_fees == buy.fee + sell.fee
    assert m.orders_total == 2 and m.orders_filled == 2 and m.fills_total == 2


def test_buy_and_hold_benchmark_uses_first_window_open_with_same_costs():
    r = run_scenario({1: OrderSide.BUY, 3: OrderSide.SELL})
    b = r.metrics.benchmark
    assert b.status == "ok"
    assert b.entry_price == D("100.05") and b.quantity == D("99.85017481")
    assert b.ending_equity == D("10683.96870494")
    assert r.metrics.excess_return_pct == r.metrics.return_pct - b.return_pct


def test_fees_and_slippage_reduce_results():
    free = run_scenario({1: OrderSide.BUY, 3: OrderSide.SELL}, cfg=config(fee_bps=D("0"), slippage_bps=D("0")))
    costly = run_scenario({1: OrderSide.BUY, 3: OrderSide.SELL}, cfg=config(fee_bps=D("50"), slippage_bps=D("20")))
    assert free.metrics.net_pnl > costly.metrics.net_pnl
    assert free.metrics.total_fees == 0 and costly.metrics.total_fees > 0
    assert costly.metrics.total_slippage > 0


def test_signal_on_final_candle_is_never_filled():
    r = run_scenario({5: OrderSide.BUY})
    (o,) = r.orders
    assert o.status is OrderStatus.EXPIRED and not r.fills
    assert any(e.type is EventType.ORDER_EXPIRED for e in r.events)
    assert r.metrics.orders_expired == 1


def test_open_position_at_end_is_reported_not_closed():
    r = run_scenario({1: OrderSide.BUY})
    assert r.portfolio.quantity > 0
    op = r.open_position
    assert op is not None and op.mark_price == D("107")
    assert op.unrealized_pnl == r.portfolio.unrealized_pnl(D("107"))
    m = r.metrics
    assert m.open_position and m.closed_trades == 0 and m.win_rate_pct is None
    assert m.realized_pnl == 0 and m.unrealized_pnl == op.unrealized_pnl
    assert m.net_pnl == m.realized_pnl + m.unrealized_pnl
    assert any(e.type is EventType.POSITION_OPEN_AT_END for e in r.events)


def test_insufficient_capital_rejection_is_recorded():
    candles = [candle(i, 500, c=500) for i in range(5)]
    r = run_scenario({1: OrderSide.BUY}, candles=candles, cfg=config(starting_capital=D("100")), instrument=EQUITY)
    (o,) = r.orders
    assert o.status is OrderStatus.REJECTED and "insufficient cash" in o.status_reason
    assert r.metrics.orders_rejected == 1 and not r.fills
    assert r.metrics.benchmark.status == "insufficient_capital"


def test_no_lookahead_future_prices_do_not_change_past_decisions():
    closes = list(random_walk(400, seed=3))
    base = candles_from_closes(closes)
    altered = base[:250] + candles_from_closes([c * 2.5 for c in closes[250:]], start=base[250].ts)
    kwargs = {"window_start": T0, "window_end": T0 + 400 * DAY, "instrument": CRYPTO, "config": config()}
    a = run_backtest(
        candles=base, strategy=create_strategy("sma_crossover", {"fast_period": 5, "slow_period": 20}), **kwargs
    )
    b = run_backtest(
        candles=altered, strategy=create_strategy("sma_crossover", {"fast_period": 5, "slow_period": 20}), **kwargs
    )
    cutoff = base[249].ts
    # every order decided on or before candle 249 (and filled by candle 250's open) is identical
    early_a = [o for o in a.orders if o.decision_ts < cutoff]
    early_b = [o for o in b.orders if o.decision_ts < cutoff]
    assert early_a == early_b and early_a
    assert [f for f in a.fills if f.ts <= cutoff] == [f for f in b.fills if f.ts <= cutoff]


def test_orders_never_execute_before_their_signal():
    candles = candles_from_closes(list(random_walk(500, seed=8)))
    r = run_backtest(
        candles=candles,
        window_start=T0,
        window_end=T0 + 500 * DAY,
        strategy=create_strategy("rsi_reversion", {}),
        instrument=CRYPTO,
        config=config(),
    )
    orders = {o.seq: o for o in r.orders}
    assert r.fills
    for f in r.fills:
        o = orders[f.order_seq]
        assert f.ts > o.decision_ts  # strictly after the decision candle
        assert f.ts == o.decision_ts + DAY  # the very next candle


def test_deterministic_replay():
    candles = candles_from_closes(list(random_walk(700, seed=13)))

    def once():
        return run_backtest(
            candles=candles,
            window_start=T0 + 100 * DAY,
            window_end=T0 + 700 * DAY,
            strategy=create_strategy("macd_crossover", {}),
            instrument=CRYPTO,
            config=config(),
        )

    a, b = once(), once()
    assert asdict(a.metrics) == asdict(b.metrics)
    assert a.fills == b.fills and a.trades == b.trades and a.equity_curve == b.equity_curve


def test_warmup_candles_are_not_traded_but_last_warmup_signal_executes_at_window_open():
    candles = [candle(i, 100 + i, c=100 + i) for i in range(10)]
    # window starts at candle 5: signal at 2 (warm-up) ignored, signal at 4 (last warm-up) trades at open of 5
    r = run_scenario({2: OrderSide.BUY, 4: OrderSide.BUY}, candles=candles, window_start=T0 + 5 * DAY)
    assert r.warmup_candles == 5 and r.window_candles == 5
    (fill,) = r.fills
    assert fill.ts == T0 + 5 * DAY and fill.reference_price == D("105")
    assert r.metrics.benchmark.entry_price == D("105.06")  # same first eligible execution price (+slippage)
    assert r.equity_curve[0].ts == T0 + 5 * DAY


def test_window_validation():
    with pytest.raises(BacktestInputError):
        run_scenario({}, window_start=T0 + 100 * DAY, window_end=T0 + 200 * DAY)
    with pytest.raises(BacktestInputError):
        run_backtest(
            candles=list(reversed(scenario_candles())),
            window_start=T0,
            window_end=T0 + 9 * DAY,
            strategy=ScriptedStrategy({}),
            instrument=CRYPTO,
            config=config(),
        )
    with pytest.raises(BacktestInputError):
        config(allocation_pct=D("0"))


def test_allocation_percentage_limits_position_size():
    r = run_scenario({1: OrderSide.BUY}, cfg=config(allocation_pct=D("25"), fee_bps=D("0"), slippage_bps=D("0")))
    (fill,) = r.fills
    assert fill.notional <= D("2500") and fill.notional > D("2499")
    assert r.portfolio.cash >= D("7500")


def test_win_rate_and_drawdown_on_multiple_trades():
    closes = [100, 100, 110, 120, 120, 100, 90, 95, 95, 100, 100]
    # trade 1: buy fills @110 (open of 2), sell fills @120 (open 4) -> win
    # trade 2: buy fills @100 (open 5), sell fills @95 (open 7)     -> loss
    candles = [candle(i, o, c=o) for i, o in enumerate(closes)]
    r = run_scenario(
        {1: OrderSide.BUY, 3: OrderSide.SELL, 4: OrderSide.BUY, 6: OrderSide.SELL},
        candles=candles,
        cfg=config(fee_bps=D("0"), slippage_bps=D("0")),
    )
    m = r.metrics
    assert m.closed_trades == 2 and m.winning_trades == 1 and m.losing_trades == 1
    assert m.win_rate_pct == D("50.0000")
    assert m.profit_factor == (r.trades[0].net_pnl / abs(r.trades[1].net_pnl)).quantize(Decimal("0.0001"))
    assert m.avg_win == r.trades[0].net_pnl and m.avg_loss == r.trades[1].net_pnl
    peak = max(p.equity for p in r.equity_curve)
    trough_after_peak = min(
        p.equity for p in r.equity_curve if p.ts >= next(q.ts for q in r.equity_curve if q.equity == peak)
    )
    assert m.max_drawdown_pct == ((peak - trough_after_peak) / peak * 100).quantize(Decimal("0.0001"))


def test_real_strategies_run_end_to_end_on_hourly_data():
    candles = candles_from_closes(list(random_walk(3000, seed=99, vol=0.01)), step=timedelta(hours=1))
    for sid in ("sma_crossover", "rsi_reversion", "macd_crossover"):
        r = run_backtest(
            candles=candles,
            window_start=candles[200].ts,
            window_end=candles[-1].ts + timedelta(hours=1),
            strategy=create_strategy(sid, {}),
            instrument=CRYPTO,
            config=config(interval=Interval.H1),
        )
        assert r.fills, sid
        m = r.metrics
        assert m.net_pnl == m.realized_pnl + m.unrealized_pnl
        assert m.ending_equity == r.equity_curve[-1].equity
        assert m.sharpe_status == "ok" and m.sharpe_periods_per_year == Decimal("8760.0000")
        sides = [f.side for f in r.fills]
        assert all(a != b for a, b in pairwise(sides))  # buy/sell alternate
