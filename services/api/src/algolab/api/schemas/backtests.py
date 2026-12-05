from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel

from algolab.api.schemas.common import ApiModel, DecimalStr
from algolab.api.schemas.market import DatasetOut
from algolab.api.schemas.simulation import PositionOut


class MetricsOut(ApiModel):
    starting_capital: DecimalStr
    ending_equity: DecimalStr
    net_pnl: DecimalStr
    return_pct: DecimalStr | None
    realized_pnl: DecimalStr
    unrealized_pnl: DecimalStr
    total_fees: DecimalStr
    total_slippage: DecimalStr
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
    win_rate_pct: DecimalStr | None
    gross_profit: DecimalStr
    gross_loss: DecimalStr
    profit_factor: DecimalStr | None
    profit_factor_status: str
    avg_win: DecimalStr | None
    avg_loss: DecimalStr | None
    largest_win: DecimalStr | None
    largest_loss: DecimalStr | None
    avg_trade_return_pct: DecimalStr | None
    avg_bars_held: DecimalStr | None
    max_drawdown_pct: DecimalStr
    max_drawdown_amount: DecimalStr
    max_drawdown_peak_at: datetime | None
    max_drawdown_trough_at: datetime | None
    sharpe_ratio: DecimalStr | None
    sharpe_status: str
    sharpe_periods_per_year: DecimalStr
    risk_free_rate_annual: DecimalStr
    return_periods: int
    exposure_pct: DecimalStr | None
    open_position: bool
    benchmark_status: str
    benchmark_entry_price: DecimalStr | None
    benchmark_quantity: DecimalStr | None
    benchmark_ending_equity: DecimalStr | None
    benchmark_net_pnl: DecimalStr | None
    benchmark_return_pct: DecimalStr | None
    benchmark_max_drawdown_pct: DecimalStr | None
    excess_return_pct: DecimalStr | None
    window_candles: int
    warmup_candles: int


class BacktestSummaryOut(BaseModel):
    id: uuid.UUID
    name: str
    status: str
    strategy_id: str
    strategy_name: str
    instrument: str
    asset_class: str
    source_id: str
    interval: str
    start_at: datetime
    end_at: datetime
    starting_capital: DecimalStr
    created_at: datetime
    completed_at: datetime | None
    progress_message: str | None
    error_message: str | None
    is_demo_data: bool
    return_pct: DecimalStr | None = None
    net_pnl: DecimalStr | None = None
    max_drawdown_pct: DecimalStr | None = None
    win_rate_pct: DecimalStr | None = None
    closed_trades: int | None = None
    benchmark_return_pct: DecimalStr | None = None


class BacktestDetailOut(BacktestSummaryOut):
    params: dict[str, float]
    allocation_pct: DecimalStr
    fee_bps: DecimalStr
    slippage_bps: DecimalStr
    risk_free_rate: DecimalStr
    engine_version: str
    strategy_version: str
    data_fingerprint: str | None
    candles_used: int | None
    warmup_candles: int | None
    window_candles: int | None
    data_quality: dict[str, Any] | None
    dataset: DatasetOut | None
    metrics: MetricsOut | None
    position: PositionOut | None
    started_at: datetime | None


class BacktestCreatedOut(BaseModel):
    id: uuid.UUID
    status: str


class ComparePointOut(BaseModel):
    time: int
    strategy_return_pct: float
    benchmark_return_pct: float | None


class CompareItemOut(BaseModel):
    backtest: BacktestDetailOut
    curve: list[ComparePointOut]
