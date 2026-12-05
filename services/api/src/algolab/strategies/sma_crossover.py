from __future__ import annotations

from typing import Any

from pydantic import Field, model_validator

from algolab.domain.enums import OrderSide
from algolab.domain.models import Candle
from algolab.strategies.base import (
    IndicatorSeriesSpec,
    ParameterConstraint,
    Signal,
    Strategy,
    StrategyInfo,
    StrategyParams,
    StrategyStep,
)
from algolab.strategies.indicators import SMA, CrossoverDetector


class SmaCrossoverParams(StrategyParams):
    fast_period: int = Field(
        default=20, ge=2, le=200, title="Fast SMA period", description="Candles in the fast moving average."
    )
    slow_period: int = Field(
        default=50, ge=3, le=400, title="Slow SMA period", description="Candles in the slow moving average."
    )

    @model_validator(mode="after")
    def _fast_below_slow(self) -> SmaCrossoverParams:
        if self.fast_period >= self.slow_period:
            raise ValueError("fast_period must be less than slow_period")
        return self


class SmaCrossoverStrategy(Strategy):
    id = "sma_crossover"
    name = "Moving Average Crossover"
    version = "1.0.0"
    description = (
        "Trend-following strategy that buys when a fast simple moving average crosses above a slow one "
        "and exits when it crosses back below."
    )
    params_model = SmaCrossoverParams
    info = StrategyInfo(
        objective=(
            "Capture sustained trends by entering after short-term momentum overtakes the longer-term "
            "average and exiting when it fades."
        ),
        indicators_used=("Simple Moving Average (fast)", "Simple Moving Average (slow)"),
        buy_rule=(
            "BUY at the close of a completed candle when the fast SMA crosses from below to above the "
            "slow SMA (and no position is held). The order fills at the next candle's open."
        ),
        sell_rule=(
            "SELL the entire position at the close of a completed candle when the fast SMA crosses from "
            "above to below the slow SMA while a long position is held."
        ),
        risks=(
            "Lagging indicator: entries and exits occur after the trend has already moved.",
            "Whipsaws in sideways markets generate repeated small losses and fees.",
            "No stop-loss: a position is held until the opposite crossover occurs.",
            "Parameters tuned on past data are prone to overfitting.",
        ),
        constraints=(
            ParameterConstraint(
                left="fast_period",
                operator="<",
                right="slow_period",
                message="Fast SMA period must be less than the slow SMA period.",
            ),
        ),
        series=(
            IndicatorSeriesSpec("sma_fast", "Fast SMA", "price", "line", "#38bdf8"),
            IndicatorSeriesSpec("sma_slow", "Slow SMA", "price", "line", "#f59e0b"),
        ),
    )

    params: SmaCrossoverParams

    def reset(self) -> None:
        self._fast = SMA(self.params.fast_period)
        self._slow = SMA(self.params.slow_period)
        self._cross = CrossoverDetector()

    @property
    def warmup_bars(self) -> int:
        # slow SMA first valid at index slow-1; that candle only establishes the regime.
        return self.params.slow_period

    def on_candle(self, candle: Candle) -> StrategyStep:
        close = float(candle.close)
        fast = self._fast.update(close)
        slow = self._slow.update(close)
        indicators: dict[str, float | None] = {"sma_fast": fast, "sma_slow": slow}
        signal: Signal | None = None
        if fast is not None and slow is not None:
            cross = self._cross.update(fast, slow)
            values = {"sma_fast": fast, "sma_slow": slow}
            p = self.params
            if cross > 0:
                signal = Signal(
                    candle.ts,
                    OrderSide.BUY,
                    f"Fast SMA({p.fast_period}) crossed above slow SMA({p.slow_period})",
                    values,
                )
            elif cross < 0:
                signal = Signal(
                    candle.ts,
                    OrderSide.SELL,
                    f"Fast SMA({p.fast_period}) crossed below slow SMA({p.slow_period})",
                    values,
                )
        return StrategyStep(candle.ts, indicators, signal)

    def to_state(self) -> dict[str, Any]:
        return {"fast": self._fast.state(), "slow": self._slow.state(), "cross": self._cross.state()}

    def load_state(self, state: dict[str, Any]) -> None:
        self.reset()
        self._fast.restore(state["fast"])
        self._slow.restore(state["slow"])
        self._cross.restore(state["cross"])
