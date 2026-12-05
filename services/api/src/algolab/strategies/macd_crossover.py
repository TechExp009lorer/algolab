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
from algolab.strategies.indicators import MACD, CrossoverDetector


class MacdCrossoverParams(StrategyParams):
    fast_period: int = Field(default=12, ge=2, le=100, title="Fast EMA period")
    slow_period: int = Field(default=26, ge=3, le=200, title="Slow EMA period")
    signal_period: int = Field(default=9, ge=2, le=100, title="Signal EMA period")

    @model_validator(mode="after")
    def _fast_below_slow(self) -> MacdCrossoverParams:
        if self.fast_period >= self.slow_period:
            raise ValueError("fast_period must be less than slow_period")
        return self


class MacdCrossoverStrategy(Strategy):
    id = "macd_crossover"
    name = "MACD Crossover"
    version = "1.0.0"
    description = (
        "Momentum strategy that buys when the MACD line crosses above its signal line and sells when it "
        "crosses back below."
    )
    params_model = MacdCrossoverParams
    info = StrategyInfo(
        objective=(
            "Follow changes in momentum: the MACD line (fast EMA minus slow EMA) crossing its own EMA "
            "suggests acceleration or deceleration of the trend."
        ),
        indicators_used=(
            "Exponential Moving Average (fast)",
            "Exponential Moving Average (slow)",
            "MACD line, signal line and histogram",
        ),
        buy_rule=(
            "BUY at the close of a completed candle when the MACD line crosses from below to above the "
            "signal line (histogram turns positive) and no position is held."
        ),
        sell_rule=(
            "SELL the entire position at the close of a completed candle when the MACD line crosses from "
            "above to below the signal line (histogram turns negative) while a position is held."
        ),
        risks=(
            "Frequent false crossovers in range-bound markets, each paying fees and slippage.",
            "Lagging: crossovers confirm momentum shifts after part of the move has happened.",
            "No stop-loss or position sizing beyond the configured allocation.",
            "Parameters tuned on past data are prone to overfitting.",
        ),
        constraints=(
            ParameterConstraint(
                left="fast_period",
                operator="<",
                right="slow_period",
                message="Fast EMA period must be less than the slow EMA period.",
            ),
        ),
        series=(
            IndicatorSeriesSpec("macd", "MACD", "macd", "line", "#38bdf8"),
            IndicatorSeriesSpec("macd_signal", "Signal", "macd", "line", "#f59e0b"),
            IndicatorSeriesSpec("macd_hist", "Histogram", "macd", "histogram", "#64748b"),
        ),
    )

    params: MacdCrossoverParams

    def reset(self) -> None:
        p = self.params
        self._macd = MACD(p.fast_period, p.slow_period, p.signal_period)
        self._cross = CrossoverDetector()

    @property
    def warmup_bars(self) -> int:
        # signal line first valid at index slow + signal - 2; that candle only establishes the regime.
        return self.params.slow_period + self.params.signal_period - 1

    @property
    def history_bars(self) -> int:
        # extra history lets both EMA seeds decay (~(1 - 2/(n+1))^k) to negligible influence.
        return self.warmup_bars + 2 * (self.params.slow_period + self.params.signal_period)

    def on_candle(self, candle: Candle) -> StrategyStep:
        macd, signal_line, hist = self._macd.update(float(candle.close))
        indicators: dict[str, float | None] = {"macd": macd, "macd_signal": signal_line, "macd_hist": hist}
        signal: Signal | None = None
        if macd is not None and signal_line is not None and hist is not None:
            cross = self._cross.update(macd, signal_line)
            values = {"macd": macd, "macd_signal": signal_line, "macd_hist": hist}
            p = self.params
            label = f"MACD({p.fast_period},{p.slow_period},{p.signal_period})"
            if cross > 0:
                signal = Signal(candle.ts, OrderSide.BUY, f"{label} line crossed above signal line", values)
            elif cross < 0:
                signal = Signal(candle.ts, OrderSide.SELL, f"{label} line crossed below signal line", values)
        return StrategyStep(candle.ts, indicators, signal)

    def to_state(self) -> dict[str, Any]:
        return {"macd": self._macd.state(), "cross": self._cross.state()}

    def load_state(self, state: dict[str, Any]) -> None:
        self.reset()
        self._macd.restore(state["macd"])
        self._cross.restore(state["cross"])
