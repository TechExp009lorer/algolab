from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel

from algolab.api.schemas.common import DecimalStr
from algolab.api.schemas.simulation import OrderOut, PositionOut

LIVE_DISCLAIMER = (
    "Paper trading simulates fills at the first fresh market quote after each signal, plus configured "
    "slippage and fees. Real broker fills, liquidity, queue position and latency differ. No orders are "
    "ever sent to an exchange or broker and no real money is involved."
)


class SessionAccountOut(BaseModel):
    starting_capital: DecimalStr
    cash: DecimalStr
    position_value: DecimalStr
    equity: DecimalStr
    realized_pnl: DecimalStr
    unrealized_pnl: DecimalStr
    fees_paid: DecimalStr
    net_pnl: DecimalStr
    return_pct: DecimalStr | None
    capital_released: bool
    released_at: datetime | None


class SessionStatsOut(BaseModel):
    orders_total: int
    fills_total: int
    closed_trades: int
    winning_trades: int
    win_rate_pct: DecimalStr | None


class PaperSessionSummaryOut(BaseModel):
    id: uuid.UUID
    name: str
    status: str
    strategy_id: str
    strategy_name: str
    instrument: str
    asset_class: str
    source_id: str
    source_name: str
    is_synthetic_feed: bool
    interval: str
    starting_capital: DecimalStr
    equity: DecimalStr
    net_pnl: DecimalStr
    return_pct: DecimalStr | None
    data_status: str
    created_at: datetime
    started_at: datetime | None
    stopped_at: datetime | None
    last_tick_at: datetime | None


class PaperSessionDetailOut(PaperSessionSummaryOut):
    params: dict[str, float]
    allocation_pct: DecimalStr
    fee_bps: DecimalStr
    slippage_bps: DecimalStr
    max_quote_age_seconds: int
    data_status_detail: str | None
    last_processed_candle_ts: datetime | None
    last_candle_received_at: datetime | None
    last_quote_at: datetime | None
    last_quote_price: DecimalStr | None
    warmup_candles: int | None
    warmup_start_ts: datetime | None
    error_message: str | None
    paused_at: datetime | None
    resumed_at: datetime | None
    capital_released_at: datetime | None
    account: SessionAccountOut
    position: PositionOut | None
    pending_order: OrderOut | None
    stats: SessionStatsOut
    feed_notice: str
    disclaimer: str = LIVE_DISCLAIMER
