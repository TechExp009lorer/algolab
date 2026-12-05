from __future__ import annotations

import uuid
from datetime import date

from pydantic import BaseModel, ConfigDict, Field

from algolab.api.schemas.common import TimeValue
from algolab.api.schemas.market import CandleOut
from algolab.domain.intervals import Interval


class ParameterOut(BaseModel):
    name: str
    label: str
    description: str
    type: str
    default: float
    minimum: float | None
    maximum: float | None
    step: float


class ConstraintOut(BaseModel):
    left: str
    operator: str
    right: str
    message: str


class SeriesSpecOut(BaseModel):
    key: str
    label: str
    pane: str
    style: str
    color: str


class StrategyOut(BaseModel):
    id: str
    name: str
    version: str
    description: str
    objective: str
    indicators_used: list[str]
    buy_rule: str
    sell_rule: str
    risks: list[str]
    parameters: list[ParameterOut]
    constraints: list[ConstraintOut]
    series: list[SeriesSpecOut]
    default_params: dict[str, float]
    warmup_bars_default: int
    history_bars_default: int


class StrategyPreviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    instrument: str = Field(max_length=32)
    source: str = Field(max_length=32)
    interval: Interval
    start_date: date
    end_date: date
    params: dict[str, float | int] = Field(default_factory=dict)
    dataset_id: uuid.UUID | None = None


class SignalOut(BaseModel):
    time: int
    side: str
    reason: str


class StrategyPreviewOut(BaseModel):
    candles: list[CandleOut]
    indicators: dict[str, list[TimeValue]]
    signals: list[SignalOut]
    warmup_bars: int
    params: dict[str, float]
