from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from algolab.api.schemas.common import ApiModel, DecimalStr
from algolab.domain.intervals import Interval


class ProviderStatusOut(BaseModel):
    state: str
    message: str
    checked_at: datetime
    latency_ms: float | None


class SourceOut(BaseModel):
    id: str
    name: str
    description: str
    asset_classes: list[str]
    intervals: list[str]
    supports_historical: bool
    supports_live: bool
    is_synthetic: bool
    requires_credentials: bool
    configured: bool
    data_notice: str
    status: ProviderStatusOut | None = None


class InstrumentSourceOut(BaseModel):
    source_id: str
    intervals: list[str]
    live: bool


class InstrumentOut(ApiModel):
    id: int
    symbol: str
    name: str
    asset_class: str
    exchange: str
    base_currency: str
    quote_currency: str
    price_increment: DecimalStr
    quantity_increment: DecimalStr
    min_quantity: DecimalStr
    min_notional: DecimalStr
    default_source_id: str
    sources: list[InstrumentSourceOut] = Field(default_factory=list)


class DatasetOut(BaseModel):
    id: uuid.UUID
    source_id: str
    kind: str
    label: str
    instrument: str
    interval: str
    version: str
    candle_count: int
    first_ts: datetime | None
    last_ts: datetime | None
    is_demo: bool
    owned: bool
    created_at: datetime
    quality_report: dict[str, Any] | None = None


class CandleOut(BaseModel):
    time: int
    open: float
    high: float
    low: float
    close: float
    volume: float


class CandlesOut(BaseModel):
    instrument: str
    interval: str
    source: str
    dataset_id: uuid.UUID
    is_synthetic: bool
    candles: list[CandleOut]
    quality: dict[str, Any] | None = None


class QuoteOut(BaseModel):
    instrument: str
    source: str
    feed: str
    ts: datetime
    bid: DecimalStr | None
    ask: DecimalStr | None
    last: DecimalStr | None
    age_seconds: float
    freshness: Literal["fresh", "stale"]
    is_realtime: bool
    delay_seconds: int
    is_synthetic: bool
    notice: str


class CsvImportOut(BaseModel):
    dataset: DatasetOut
    report: dict[str, Any]


class CandlesQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    instrument: str
    source: str
    interval: Interval
    start_date: date
    end_date: date
    dataset_id: uuid.UUID | None = None
