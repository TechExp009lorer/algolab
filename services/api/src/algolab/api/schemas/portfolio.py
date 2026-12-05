from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel

from algolab.api.schemas.backtests import BacktestSummaryOut
from algolab.api.schemas.common import DecimalStr
from algolab.api.schemas.paper import PaperSessionSummaryOut


class AllocationOut(BaseModel):
    label: str
    kind: str
    value: DecimalStr
    pct: DecimalStr | None


class PortfolioSummaryOut(BaseModel):
    total_value: DecimalStr
    available_cash: DecimalStr
    reserved_in_sessions: DecimalStr
    starting_balance: DecimalStr
    epoch_started_at: datetime
    net_pnl: DecimalStr
    return_pct: DecimalStr | None
    realized_pnl: DecimalStr
    unrealized_pnl: DecimalStr
    fees_paid: DecimalStr
    active_sessions: int
    open_positions: int
    completed_trades: int
    winning_trades: int
    win_rate_pct: DecimalStr | None
    allocation: list[AllocationOut]
    as_of: datetime


class PortfolioPositionOut(BaseModel):
    session_id: uuid.UUID
    session_name: str
    session_status: str
    instrument: str
    asset_class: str
    quantity: DecimalStr
    average_cost: DecimalStr
    cost_basis: DecimalStr
    mark_price: DecimalStr | None
    mark_ts: datetime | None
    market_value: DecimalStr | None
    unrealized_pnl: DecimalStr | None
    unrealized_pct: DecimalStr | None
    allocation_pct: DecimalStr | None
    opened_at: datetime | None


class LedgerEntryOut(BaseModel):
    id: int
    ts: datetime
    type: str
    amount: DecimalStr
    balance_after: DecimalStr
    description: str
    account_kind: str
    account_label: str
    session_id: uuid.UUID | None


class TradeHistoryOut(BaseModel):
    fill_id: uuid.UUID
    filled_at: datetime
    side: str
    quantity: DecimalStr
    price: DecimalStr
    notional: DecimalStr
    fee: DecimalStr
    slippage_cost: DecimalStr
    realized_pnl: DecimalStr | None
    price_source: str
    instrument: str
    strategy_id: str
    strategy_name: str
    simulation_kind: str
    simulation_id: uuid.UUID
    simulation_name: str
    signal: str


class TimePointOut(BaseModel):
    time: int
    value: float


class BacktestStatsOut(BaseModel):
    total: int
    completed: int
    running: int
    failed: int
    average_return_pct: DecimalStr | None
    best_return_pct: DecimalStr | None


class DashboardOut(BaseModel):
    portfolio: PortfolioSummaryOut
    equity_curve: list[TimePointOut]
    backtests: BacktestStatsOut
    recent_backtests: list[BacktestSummaryOut]
    recent_sessions: list[PaperSessionSummaryOut]
