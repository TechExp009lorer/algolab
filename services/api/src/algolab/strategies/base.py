"""Strategy interface shared by historical backtests and live paper trading.

A strategy consumes *completed* candles one at a time (``on_candle``) and may emit a ``Signal``. It
never sees positions, cash or future candles: signal generation is fully separated from execution,
which is handled by the engine's order manager. The same instance type is used for:

* historical backtests (candles streamed in chronological order),
* live paper trading (state persisted between worker ticks via ``to_state``/``load_state``),
* chart overlays (indicator values recorded per candle), so what is plotted is exactly what decided.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, ClassVar, Literal

from annotated_types import Ge, Gt, Le, Lt
from pydantic import BaseModel, ConfigDict

from algolab.domain.enums import OrderSide
from algolab.domain.models import Candle


class StrategyParams(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


@dataclass(frozen=True, slots=True)
class Signal:
    """A trading signal generated at the close of the decision candle starting at ``ts``."""

    ts: datetime
    side: OrderSide
    reason: str
    indicators: dict[str, float]


@dataclass(frozen=True, slots=True)
class StrategyStep:
    ts: datetime
    indicators: dict[str, float | None]
    signal: Signal | None


@dataclass(frozen=True, slots=True)
class ParameterSpec:
    name: str
    label: str
    description: str
    type: Literal["integer", "number"]
    default: float
    minimum: float | None
    maximum: float | None
    step: float


@dataclass(frozen=True, slots=True)
class ParameterConstraint:
    """Cross-field rule, e.g. ``fast_period < slow_period``. Enforced server-side by the params model."""

    left: str
    operator: Literal["<"]
    right: str
    message: str


@dataclass(frozen=True, slots=True)
class IndicatorSeriesSpec:
    key: str
    label: str
    pane: Literal["price", "rsi", "macd"]
    style: Literal["line", "histogram"]
    color: str


@dataclass(frozen=True, slots=True)
class StrategyInfo:
    objective: str
    indicators_used: tuple[str, ...]
    buy_rule: str
    sell_rule: str
    risks: tuple[str, ...]
    constraints: tuple[ParameterConstraint, ...] = ()
    series: tuple[IndicatorSeriesSpec, ...] = ()
    guide_lines: dict[str, tuple[float, ...]] = field(default_factory=dict)


class Strategy(ABC):
    id: ClassVar[str]
    name: ClassVar[str]
    version: ClassVar[str]
    description: ClassVar[str]
    params_model: ClassVar[type[StrategyParams]]
    info: ClassVar[StrategyInfo]

    def __init__(self, params: StrategyParams) -> None:
        if not isinstance(params, self.params_model):
            raise TypeError(f"{self.id} expects {self.params_model.__name__}")
        self.params = params
        self.reset()

    # -- lifecycle -------------------------------------------------------------------------------
    @abstractmethod
    def reset(self) -> None:
        """Reset all indicator state."""

    @abstractmethod
    def on_candle(self, candle: Candle) -> StrategyStep:
        """Consume one *completed* candle and return indicator values and an optional signal."""

    @property
    @abstractmethod
    def warmup_bars(self) -> int:
        """Candles consumed before the first candle on which a signal can possibly be emitted."""

    @property
    def history_bars(self) -> int:
        """Recommended warm-up history (>= warmup_bars) so recursive indicators have converged."""
        return self.warmup_bars

    # -- persistence -------------------------------------------------------------------------------
    @abstractmethod
    def to_state(self) -> dict[str, Any]: ...

    @abstractmethod
    def load_state(self, state: dict[str, Any]) -> None: ...

    # -- helpers -----------------------------------------------------------------------------------
    def run(self, candles: Iterable[Candle]) -> list[StrategyStep]:
        return [self.on_candle(c) for c in candles]

    @classmethod
    def parameter_specs(cls) -> list[ParameterSpec]:
        return describe_parameters(cls.params_model)


def _numeric_bound(value: object) -> float | None:
    # annotated_types types bounds as comparison protocols; strategy parameters only use numbers
    return float(value) if isinstance(value, int | float) else None


def describe_parameters(model: type[StrategyParams]) -> list[ParameterSpec]:
    """Derive UI/API parameter metadata from the pydantic model (single source of truth)."""
    specs: list[ParameterSpec] = []
    for name, info in model.model_fields.items():
        minimum: float | None = None
        maximum: float | None = None
        for meta in info.metadata:
            if isinstance(meta, Ge):
                minimum = _numeric_bound(meta.ge)
            elif isinstance(meta, Gt):
                minimum = _numeric_bound(meta.gt)
            elif isinstance(meta, Le):
                maximum = _numeric_bound(meta.le)
            elif isinstance(meta, Lt):
                maximum = _numeric_bound(meta.lt)
        extra = info.json_schema_extra if isinstance(info.json_schema_extra, dict) else {}
        is_int = info.annotation is int
        step_value = extra.get("step", 1 if is_int else 0.5)
        specs.append(
            ParameterSpec(
                name=name,
                label=str(info.title or name.replace("_", " ").title()),
                description=str(info.description or ""),
                type="integer" if is_int else "number",
                default=float(info.default),
                minimum=minimum,
                maximum=maximum,
                step=float(step_value) if isinstance(step_value, int | float) else 1.0,
            )
        )
    return specs


def last_values(steps: Sequence[StrategyStep]) -> dict[str, float | None]:
    return dict(steps[-1].indicators) if steps else {}
