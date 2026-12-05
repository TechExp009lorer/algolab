"""Event-driven historical backtesting engine (pure: no I/O, no database).

Processing order for every candle ``t`` (chronological):

1. Execute the order created at the close of candle ``t-1`` at the **open** of candle ``t``
   (adverse slippage, fee). The fill timestamp is candle ``t``'s start, which is where chart markers
   are drawn.
2. Feed the *completed* candle ``t`` to the strategy, which may emit a signal.
3. Mark the portfolio to market at candle ``t``'s close and record an equity snapshot.
4. Turn the signal into an order (long-only, single entry) that waits for candle ``t+1``.

Window semantics: candles before ``window_start`` are warm-up only. Trading is enabled from the close
of the last warm-up candle, so the earliest possible execution is the open of the first window candle
— the same price the buy-and-hold benchmark uses. Orders still pending when data ends are **expired**
(never filled with an earlier or non-existent price). An open position at the end is reported
explicitly and valued at the last close (unrealized P&L), never silently closed.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from itertools import pairwise

from algolab.domain.decimal_utils import HUNDRED, ZERO, money
from algolab.domain.enums import AssetClass, EventSeverity, EventType, OrderSide, OrderStatus, PriceSource
from algolab.domain.intervals import Interval
from algolab.domain.models import Candle, InstrumentSpec
from algolab.engine.execution import (
    CostModel,
    IgnoredSignal,
    OrderTicket,
    decide_order,
    execute_market_order,
    max_buy_quantity,
    slipped_price,
)
from algolab.engine.metrics import BenchmarkStats, Metrics, compute_metrics, drawdown_stats
from algolab.engine.portfolio import Portfolio
from algolab.engine.records import (
    EquityPoint,
    EventRecord,
    FillRecord,
    OpenPositionRecord,
    TradeRecord,
    TradeTracker,
)
from algolab.strategies.base import Signal, Strategy

CANCEL_CHECK_EVERY = 500


class BacktestInputError(ValueError):
    pass


class BacktestCancelled(Exception):
    pass


@dataclass(frozen=True, slots=True)
class BacktestConfig:
    starting_capital: Decimal
    allocation_pct: Decimal
    fee_bps: Decimal
    slippage_bps: Decimal
    interval: Interval
    risk_free_rate_annual: Decimal = ZERO

    def __post_init__(self) -> None:
        if self.starting_capital <= 0:
            raise BacktestInputError("starting capital must be positive")
        if not (0 < self.allocation_pct <= 100):
            raise BacktestInputError("allocation must be within (0, 100] percent")


@dataclass(slots=True)
class BacktestResult:
    orders: list[OrderTicket]
    fills: list[FillRecord]
    trades: list[TradeRecord]
    open_position: OpenPositionRecord | None
    equity_curve: list[EquityPoint]
    events: list[EventRecord]
    signals: list[Signal]
    metrics: Metrics
    portfolio: Portfolio
    warmup_candles: int
    window_candles: int
    first_window_ts: datetime
    last_window_ts: datetime


@dataclass(slots=True)
class _Benchmark:
    entry_price: Decimal | None
    quantity: Decimal
    cash: Decimal
    status: str

    def equity(self, close: Decimal) -> Decimal:
        return self.cash + money(self.quantity * close)


def _open_benchmark(first_open: Decimal, capital: Decimal, instrument: InstrumentSpec, costs: CostModel) -> _Benchmark:
    price = slipped_price(first_open, OrderSide.BUY, costs.slippage_rate, instrument.price_increment)
    qty = max_buy_quantity(capital, price, costs.fee_rate, instrument)
    if qty <= 0 or qty < instrument.min_quantity or money(qty * price) < instrument.min_notional:
        return _Benchmark(entry_price=None, quantity=ZERO, cash=capital, status="insufficient_capital")
    notional = money(qty * price)
    fee = money(notional * costs.fee_rate)
    return _Benchmark(entry_price=price, quantity=qty, cash=capital - notional - fee, status="ok")


def run_backtest(
    *,
    candles: Sequence[Candle],
    window_start: datetime,
    window_end: datetime,
    strategy: Strategy,
    instrument: InstrumentSpec,
    config: BacktestConfig,
    cancel_check: Callable[[], bool] | None = None,
) -> BacktestResult:
    """Run a backtest over ``candles`` (warm-up + window) and return all records and metrics.

    ``window_start`` is inclusive and ``window_end`` exclusive (compared to candle start times).
    """
    if window_end <= window_start:
        raise BacktestInputError("window end must be after window start")
    for prev, cur in pairwise(candles):
        if cur.ts <= prev.ts:
            raise BacktestInputError("candles must be strictly increasing in time (validate data first)")

    usable = [c for c in candles if c.ts < window_end]
    first_window_idx = next((i for i, c in enumerate(usable) if c.ts >= window_start), None)
    if first_window_idx is None:
        raise BacktestInputError("no candles fall inside the selected backtest window")

    strategy.reset()
    costs = CostModel.from_bps(config.fee_bps, config.slippage_bps)
    portfolio = Portfolio.with_cash(config.starting_capital)
    tracker = TradeTracker()
    orders: list[OrderTicket] = []
    fills: list[FillRecord] = []
    equity_curve: list[EquityPoint] = []
    events: list[EventRecord] = []
    signals: list[Signal] = []
    pending: OrderTicket | None = None
    benchmark: _Benchmark | None = None
    peak = portfolio.starting_cash
    warmup_signals_ignored = 0
    warmup_reported = False
    interval_delta = config.interval.delta

    for idx, candle in enumerate(usable):
        if cancel_check is not None and idx % CANCEL_CHECK_EVERY == 0 and cancel_check():
            raise BacktestCancelled()
        in_window = idx >= first_window_idx

        # 1) execute the pending order at this candle's open ------------------------------------
        if pending is not None:
            order = pending
            pending = None
            outcome = execute_market_order(order, candle.open, portfolio, instrument, costs)
            order.resolved_at = candle.ts
            if outcome.filled:
                order.status = OrderStatus.FILLED
                fill = FillRecord(
                    seq=len(fills) + 1,
                    order_seq=order.seq,
                    side=order.side,
                    ts=candle.ts,
                    quantity=outcome.quantity,
                    price=outcome.price,
                    reference_price=outcome.reference_price,
                    notional=outcome.notional,
                    fee=outcome.fee,
                    slippage_cost=outcome.slippage_cost,
                    realized_pnl=outcome.realized_pnl,
                    price_source=PriceSource.NEXT_CANDLE_OPEN,
                    source_ts=candle.ts,
                    cash_after=portfolio.cash,
                    position_after=portfolio.quantity,
                )
                fills.append(fill)
                tracker.on_fill(fill, bar_index=idx)
                events.append(
                    EventRecord(
                        candle.ts,
                        EventType.ORDER_FILLED,
                        f"{order.side.value.upper()} {fill.quantity.normalize():f} @ {fill.price:f} "
                        f"(open {fill.reference_price:f}, fee {fill.fee:.2f})",
                        payload={"order_seq": order.seq, "fill_seq": fill.seq},
                    )
                )
            else:
                order.status = OrderStatus.REJECTED
                order.status_reason = outcome.reason
                events.append(
                    EventRecord(
                        candle.ts,
                        EventType.ORDER_REJECTED,
                        f"{order.side.value.upper()} order rejected: {outcome.reason}",
                        EventSeverity.WARNING,
                        {"order_seq": order.seq},
                    )
                )

        # 2) benchmark entry at the first window candle's open -----------------------------------
        if in_window and benchmark is None:
            benchmark = _open_benchmark(candle.open, portfolio.starting_cash, instrument, costs)

        # 3) strategy on the completed candle ------------------------------------------------------
        step = strategy.on_candle(candle)
        if not warmup_reported and idx + 1 >= strategy.warmup_bars:
            warmup_reported = True
            events.append(
                EventRecord(
                    candle.ts,
                    EventType.WARMUP_COMPLETE,
                    f"Indicator warm-up complete after {idx + 1} candles; signals can be generated from "
                    f"the next candle.",
                    payload={"candles": idx + 1, "in_window": in_window},
                )
            )

        # 4) mark to market at the close ----------------------------------------------------------
        if in_window:
            equity = portfolio.equity(candle.close)
            peak = max(peak, equity)
            equity_curve.append(
                EquityPoint(
                    ts=candle.ts,
                    cash=portfolio.cash,
                    position_quantity=portfolio.quantity,
                    position_value=portfolio.market_value(candle.close),
                    equity=equity,
                    mark_price=candle.close,
                    benchmark_equity=benchmark.equity(candle.close) if benchmark else None,
                    drawdown_pct=((peak - equity) / peak * HUNDRED).quantize(Decimal("0.0001")),
                )
            )

        # 5) signal -> order (executes at the next candle's open) -------------------------------
        signal = step.signal
        if signal is None:
            continue
        trading_enabled = in_window or idx == first_window_idx - 1
        if not trading_enabled:
            warmup_signals_ignored += 1
            continue
        signals.append(signal)
        decision_at = candle.ts + interval_delta
        events.append(
            EventRecord(
                candle.ts,
                EventType.SIGNAL,
                f"{signal.side.value.upper()} signal: {signal.reason}",
                payload={"side": signal.side.value, "indicators": signal.indicators},
            )
        )
        decision = decide_order(
            signal,
            portfolio,
            has_pending_order=pending is not None,
            allocation_pct=config.allocation_pct,
            seq=len(orders) + 1,
            decision_at=decision_at,
        )
        if isinstance(decision, IgnoredSignal):
            events.append(
                EventRecord(
                    candle.ts,
                    EventType.SIGNAL_IGNORED,
                    f"{signal.side.value.upper()} signal ignored: {decision.reason}",
                    payload={"side": signal.side.value},
                )
            )
            continue
        orders.append(decision)
        pending = decision
        events.append(
            EventRecord(
                candle.ts,
                EventType.ORDER_CREATED,
                f"{decision.side.value.upper()} market order #{decision.seq} created; executes at the next "
                f"candle's open",
                payload={"order_seq": decision.seq},
            )
        )

    last_candle = usable[-1]
    if pending is not None:
        pending.status = OrderStatus.EXPIRED
        pending.status_reason = "no subsequent candle available in the backtest window to execute the order"
        pending.resolved_at = last_candle.ts + interval_delta
        events.append(
            EventRecord(
                last_candle.ts,
                EventType.ORDER_EXPIRED,
                f"{pending.side.value.upper()} order #{pending.seq} expired: signal on the final candle has "
                f"no later candle to execute against",
                EventSeverity.WARNING,
                {"order_seq": pending.seq},
            )
        )

    open_position: OpenPositionRecord | None = None
    open_trade = tracker.open_trade
    if not portfolio.is_flat and open_trade is not None:
        mark = last_candle.close
        unrealized = portfolio.unrealized_pnl(mark)
        open_position = OpenPositionRecord(
            entry_ts=open_trade.entry_ts,
            entry_order_seq=open_trade.entry_order_seq,
            quantity=portfolio.quantity,
            average_cost=portfolio.average_cost or ZERO,
            cost_basis=portfolio.cost_basis,
            mark_price=mark,
            mark_ts=last_candle.ts,
            market_value=portfolio.market_value(mark),
            unrealized_pnl=unrealized,
            unrealized_pct=(
                (unrealized / portfolio.cost_basis * HUNDRED).quantize(Decimal("0.0001"))
                if portfolio.cost_basis
                else None
            ),
        )
        events.append(
            EventRecord(
                last_candle.ts,
                EventType.POSITION_OPEN_AT_END,
                f"Position of {portfolio.quantity.normalize():f} units remains open at the end of the test; "
                f"valued at the last close {mark:f} (unrealized P&L {unrealized:.2f}). It was not closed.",
                EventSeverity.WARNING,
            )
        )

    if warmup_signals_ignored:
        events.append(
            EventRecord(
                usable[first_window_idx].ts,
                EventType.SIGNAL_IGNORED,
                f"{warmup_signals_ignored} signal(s) during the warm-up period (before the backtest window) "
                f"were not traded.",
            )
        )

    bench_stats = _benchmark_stats(benchmark, equity_curve, portfolio.starting_cash)
    metrics = compute_metrics(
        starting_capital=portfolio.starting_cash,
        equity_curve=equity_curve,
        orders=orders,
        fills=fills,
        trades=tracker.trades,
        open_position=open_position,
        realized_pnl=portfolio.realized_pnl,
        interval=config.interval,
        asset_class=instrument.asset_class,
        risk_free_rate_annual=config.risk_free_rate_annual,
        benchmark=bench_stats,
        warmup_candles=first_window_idx,
    )
    events.sort(key=lambda e: (e.ts is None, e.ts or last_candle.ts))
    return BacktestResult(
        orders=orders,
        fills=fills,
        trades=tracker.trades,
        open_position=open_position,
        equity_curve=equity_curve,
        events=events,
        signals=signals,
        metrics=metrics,
        portfolio=portfolio,
        warmup_candles=first_window_idx,
        window_candles=len(equity_curve),
        first_window_ts=usable[first_window_idx].ts,
        last_window_ts=last_candle.ts,
    )


def _benchmark_stats(
    benchmark: _Benchmark | None, equity_curve: Sequence[EquityPoint], capital: Decimal
) -> BenchmarkStats:
    if benchmark is None or not equity_curve:
        return BenchmarkStats("no_data", None, None, None, None, None, None)
    if benchmark.status != "ok":
        return BenchmarkStats(benchmark.status, None, None, None, None, None, None)
    series = [(p.ts, p.benchmark_equity) for p in equity_curve if p.benchmark_equity is not None]
    ending = series[-1][1]
    net = ending - capital
    dd = drawdown_stats(capital, series)
    return BenchmarkStats(
        status="ok",
        entry_price=benchmark.entry_price,
        quantity=benchmark.quantity,
        ending_equity=ending,
        net_pnl=net,
        return_pct=(net / capital * HUNDRED).quantize(Decimal("0.0001")),
        max_drawdown_pct=dd.max_drawdown_pct,
    )


__all__ = [
    "AssetClass",
    "BacktestCancelled",
    "BacktestConfig",
    "BacktestInputError",
    "BacktestResult",
    "run_backtest",
]
