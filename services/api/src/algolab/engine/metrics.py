"""Performance statistics computed from simulated executions.

All monetary statistics use Decimal and come from actual fills/equity snapshots. Ratios that need
statistics (Sharpe) use NumPy float64. Undefined values are returned as ``None`` with an explicit
status instead of misleading numbers (e.g. profit factor with no losing trades).
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

import numpy as np

from algolab.domain.decimal_utils import HUNDRED, ZERO, money, pct
from algolab.domain.enums import AssetClass, OrderStatus
from algolab.domain.intervals import Interval
from algolab.engine.execution import OrderTicket
from algolab.engine.records import EquityPoint, FillRecord, OpenPositionRecord, TradeRecord

MIN_SHARPE_PERIODS = 30
TRADING_DAYS_PER_YEAR = 252
US_EQUITY_SESSION_SECONDS = Decimal("23400")  # 6.5 hours regular session
RATIO_QUANT = Decimal("0.0001")


@dataclass(frozen=True, slots=True)
class DrawdownStats:
    max_drawdown_pct: Decimal
    max_drawdown_amount: Decimal
    peak_at: datetime | None
    trough_at: datetime | None


@dataclass(frozen=True, slots=True)
class SharpeStats:
    value: Decimal | None
    status: str  # ok | insufficient_data | zero_volatility
    periods_per_year: Decimal
    risk_free_rate_annual: Decimal
    return_periods: int


@dataclass(frozen=True, slots=True)
class BenchmarkStats:
    status: str  # ok | insufficient_capital | no_data
    entry_price: Decimal | None
    quantity: Decimal | None
    ending_equity: Decimal | None
    net_pnl: Decimal | None
    return_pct: Decimal | None
    max_drawdown_pct: Decimal | None


@dataclass(frozen=True, slots=True)
class Metrics:
    starting_capital: Decimal
    ending_equity: Decimal
    net_pnl: Decimal
    return_pct: Decimal | None
    realized_pnl: Decimal
    unrealized_pnl: Decimal
    total_fees: Decimal
    total_slippage: Decimal
    orders_total: int
    orders_filled: int
    orders_rejected: int
    orders_expired: int
    orders_cancelled: int
    fills_total: int
    closed_trades: int
    winning_trades: int
    losing_trades: int
    breakeven_trades: int
    win_rate_pct: Decimal | None
    gross_profit: Decimal
    gross_loss: Decimal
    profit_factor: Decimal | None
    profit_factor_status: str  # ok | no_losing_trades | no_closed_trades | undefined
    avg_win: Decimal | None
    avg_loss: Decimal | None
    largest_win: Decimal | None
    largest_loss: Decimal | None
    avg_trade_return_pct: Decimal | None
    avg_bars_held: Decimal | None
    max_drawdown_pct: Decimal
    max_drawdown_amount: Decimal
    max_drawdown_peak_at: datetime | None
    max_drawdown_trough_at: datetime | None
    sharpe_ratio: Decimal | None
    sharpe_status: str
    sharpe_periods_per_year: Decimal
    risk_free_rate_annual: Decimal
    return_periods: int
    exposure_pct: Decimal | None
    open_position: bool
    benchmark: BenchmarkStats
    excess_return_pct: Decimal | None
    window_candles: int
    warmup_candles: int


def periods_per_year(interval: Interval, asset_class: AssetClass) -> Decimal:
    """Annualization factor for per-candle returns.

    * Crypto trades 24/7/365: ``365 * 86400 / interval_seconds`` (1d -> 365, 1h -> 8760).
    * US equities: 252 trading days; intraday bars assume a 6.5h regular session
      (1h -> 1638, 15m -> 6552). Documented in docs/METRICS.md.
    """
    if asset_class is AssetClass.CRYPTO:
        return Decimal(365 * 86400) / Decimal(interval.seconds)
    if interval is Interval.D1:
        return Decimal(TRADING_DAYS_PER_YEAR)
    return Decimal(TRADING_DAYS_PER_YEAR) * US_EQUITY_SESSION_SECONDS / Decimal(interval.seconds)


def drawdown_stats(starting_equity: Decimal, points: Sequence[tuple[datetime, Decimal]]) -> DrawdownStats:
    """Largest peak-to-trough decline (percentage of the peak) of the equity series.

    The starting equity is the initial peak, so an immediate loss counts as drawdown.
    """
    peak = starting_equity
    peak_at: datetime | None = points[0][0] if points else None
    best_pct = ZERO
    best_amount = ZERO
    best_peak_at: datetime | None = None
    best_trough_at: datetime | None = None
    for ts, equity in points:
        if equity > peak:
            peak = equity
            peak_at = ts
            continue
        if peak <= 0:
            continue
        decline = peak - equity
        dd_pct = decline / peak * HUNDRED
        if dd_pct > best_pct:
            best_pct = dd_pct
            best_amount = decline
            best_peak_at = peak_at
            best_trough_at = ts
    return DrawdownStats(
        max_drawdown_pct=best_pct.quantize(RATIO_QUANT),
        max_drawdown_amount=money(best_amount),
        peak_at=best_peak_at,
        trough_at=best_trough_at,
    )


def drawdown_series(starting_equity: Decimal, equities: Sequence[Decimal]) -> list[Decimal]:
    peak = starting_equity
    out: list[Decimal] = []
    for equity in equities:
        peak = max(peak, equity)
        out.append(((peak - equity) / peak * HUNDRED).quantize(RATIO_QUANT) if peak > 0 else ZERO)
    return out


def sharpe_stats(
    starting_equity: Decimal,
    equities: Sequence[Decimal],
    periods: Decimal,
    risk_free_rate_annual: Decimal,
) -> SharpeStats:
    """Annualized Sharpe ratio of per-candle simple returns.

    ``sharpe = mean(r - rf_p) / std(r - rf_p, ddof=1) * sqrt(periods_per_year)`` where
    ``rf_p = (1 + rf_annual) ** (1 / periods_per_year) - 1``. Requires at least
    ``MIN_SHARPE_PERIODS`` returns and non-zero volatility; otherwise ``value`` is ``None``.
    """
    series = np.array([float(starting_equity), *(float(e) for e in equities)], dtype=np.float64)
    n_returns = max(len(series) - 1, 0)
    if n_returns < MIN_SHARPE_PERIODS or np.any(series[:-1] <= 0):
        return SharpeStats(None, "insufficient_data", periods, risk_free_rate_annual, n_returns)
    returns = series[1:] / series[:-1] - 1.0
    ppy = float(periods)
    rf_period = (1.0 + float(risk_free_rate_annual)) ** (1.0 / ppy) - 1.0
    excess = returns - rf_period
    std = float(np.std(excess, ddof=1))
    if not math.isfinite(std) or std < 1e-15:
        return SharpeStats(None, "zero_volatility", periods, risk_free_rate_annual, n_returns)
    value = float(np.mean(excess)) / std * math.sqrt(ppy)
    return SharpeStats(Decimal(repr(round(value, 4))), "ok", periods, risk_free_rate_annual, n_returns)


def compute_metrics(
    *,
    starting_capital: Decimal,
    equity_curve: Sequence[EquityPoint],
    orders: Sequence[OrderTicket],
    fills: Sequence[FillRecord],
    trades: Sequence[TradeRecord],
    open_position: OpenPositionRecord | None,
    realized_pnl: Decimal,
    interval: Interval,
    asset_class: AssetClass,
    risk_free_rate_annual: Decimal,
    benchmark: BenchmarkStats,
    warmup_candles: int,
) -> Metrics:
    ending_equity = equity_curve[-1].equity if equity_curve else starting_capital
    net_pnl = ending_equity - starting_capital
    return_pct = pct(net_pnl, starting_capital)
    unrealized = open_position.unrealized_pnl if open_position else ZERO

    wins = [t.net_pnl for t in trades if t.net_pnl > 0]
    losses = [t.net_pnl for t in trades if t.net_pnl < 0]
    breakeven = [t for t in trades if t.net_pnl == 0]
    gross_profit = sum(wins, ZERO)
    gross_loss = sum(losses, ZERO)
    if not trades:
        profit_factor, pf_status = None, "no_closed_trades"
    elif gross_loss == 0:
        profit_factor, pf_status = None, ("no_losing_trades" if gross_profit > 0 else "undefined")
    else:
        profit_factor, pf_status = (gross_profit / abs(gross_loss)).quantize(RATIO_QUANT), "ok"

    points = [(p.ts, p.equity) for p in equity_curve]
    dd = drawdown_stats(starting_capital, points)
    ppy = periods_per_year(interval, asset_class)
    sharpe = sharpe_stats(starting_capital, [p.equity for p in equity_curve], ppy, risk_free_rate_annual)
    exposure = (
        pct(Decimal(sum(1 for p in equity_curve if p.position_quantity > 0)), Decimal(len(equity_curve)))
        if equity_curve
        else None
    )
    bars = [t.bars_held for t in trades if t.bars_held is not None]

    excess = None
    if benchmark.return_pct is not None and return_pct is not None:
        excess = return_pct - benchmark.return_pct

    return Metrics(
        starting_capital=starting_capital,
        ending_equity=ending_equity,
        net_pnl=net_pnl,
        return_pct=return_pct,
        realized_pnl=realized_pnl,
        unrealized_pnl=unrealized,
        total_fees=sum((f.fee for f in fills), ZERO),
        total_slippage=sum((f.slippage_cost for f in fills), ZERO),
        orders_total=len(orders),
        orders_filled=sum(1 for o in orders if o.status is OrderStatus.FILLED),
        orders_rejected=sum(1 for o in orders if o.status is OrderStatus.REJECTED),
        orders_expired=sum(1 for o in orders if o.status is OrderStatus.EXPIRED),
        orders_cancelled=sum(1 for o in orders if o.status is OrderStatus.CANCELLED),
        fills_total=len(fills),
        closed_trades=len(trades),
        winning_trades=len(wins),
        losing_trades=len(losses),
        breakeven_trades=len(breakeven),
        win_rate_pct=pct(Decimal(len(wins)), Decimal(len(trades))),
        gross_profit=gross_profit,
        gross_loss=gross_loss,
        profit_factor=profit_factor,
        profit_factor_status=pf_status,
        avg_win=money(gross_profit / len(wins)) if wins else None,
        avg_loss=money(gross_loss / len(losses)) if losses else None,
        largest_win=max(wins) if wins else None,
        largest_loss=min(losses) if losses else None,
        avg_trade_return_pct=(
            (sum((t.return_pct for t in trades), ZERO) / len(trades)).quantize(RATIO_QUANT) if trades else None
        ),
        avg_bars_held=(Decimal(sum(bars)) / len(bars)).quantize(Decimal("0.01")) if bars else None,
        max_drawdown_pct=dd.max_drawdown_pct,
        max_drawdown_amount=dd.max_drawdown_amount,
        max_drawdown_peak_at=dd.peak_at,
        max_drawdown_trough_at=dd.trough_at,
        sharpe_ratio=sharpe.value,
        sharpe_status=sharpe.status,
        sharpe_periods_per_year=ppy.quantize(RATIO_QUANT),
        risk_free_rate_annual=risk_free_rate_annual,
        return_periods=sharpe.return_periods,
        exposure_pct=exposure,
        open_position=open_position is not None,
        benchmark=benchmark,
        excess_return_pct=excess,
        window_candles=len(equity_curve),
        warmup_candles=warmup_candles,
    )
