"""Schemas shared by backtests and paper-trading sessions (ledger records and charts)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel

from algolab.api.schemas.common import ApiModel, DecimalStr, TimeValue
from algolab.api.schemas.market import CandleOut, DatasetOut
from algolab.api.schemas.strategies import SeriesSpecOut, SignalOut


class OrderOut(ApiModel):
    id: uuid.UUID
    seq: int
    side: str
    status: str
    reason: str
    decision_ts: datetime | None
    decision_at: datetime
    requested_notional: DecimalStr | None
    requested_quantity: DecimalStr | None
    description: str
    status_reason: str | None
    resolved_at: datetime | None


class FillOut(ApiModel):
    id: uuid.UUID
    seq: int
    order_id: uuid.UUID
    side: str
    quantity: DecimalStr
    price: DecimalStr
    reference_price: DecimalStr
    notional: DecimalStr
    fee: DecimalStr
    slippage_cost: DecimalStr
    realized_pnl: DecimalStr | None
    price_source: str
    source_ts: datetime
    filled_at: datetime
    cash_after: DecimalStr
    position_after: DecimalStr


class TradeOut(ApiModel):
    id: uuid.UUID
    seq: int
    entry_at: datetime
    exit_at: datetime
    quantity: DecimalStr
    entry_price: DecimalStr
    exit_price: DecimalStr
    entry_notional: DecimalStr
    exit_notional: DecimalStr
    fees: DecimalStr
    gross_pnl: DecimalStr
    net_pnl: DecimalStr
    return_pct: DecimalStr
    bars_held: int | None


class EventOut(ApiModel):
    id: int
    ts: datetime | None
    type: str
    severity: str
    message: str
    payload: dict[str, Any]
    created_at: datetime


class PositionOut(BaseModel):
    instrument: str
    quantity: DecimalStr
    cost_basis: DecimalStr
    average_cost: DecimalStr | None
    realized_pnl: DecimalStr
    mark_price: DecimalStr | None
    mark_ts: datetime | None
    market_value: DecimalStr | None
    unrealized_pnl: DecimalStr | None
    unrealized_pct: DecimalStr | None
    opened_at: datetime | None


class EquityPointOut(BaseModel):
    time: int
    equity: float
    cash: float
    position_value: float
    benchmark: float | None
    drawdown_pct: float | None


class EquityOut(BaseModel):
    starting_capital: DecimalStr
    total_points: int
    points: list[EquityPointOut]


class MarkerOut(BaseModel):
    """A chart marker for an actual simulated fill (not a mere signal)."""

    time: int
    fill_id: uuid.UUID
    side: str
    price: DecimalStr
    quantity: DecimalStr
    filled_at: datetime


class ChartOut(BaseModel):
    candles: list[CandleOut]
    indicators: dict[str, list[TimeValue]]
    indicator_specs: list[SeriesSpecOut]
    markers: list[MarkerOut]
    signals: list[SignalOut]
    params: dict[str, float]
    data_changed: bool = False
    dataset: DatasetOut | None = None
