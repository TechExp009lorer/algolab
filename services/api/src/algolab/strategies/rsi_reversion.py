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
from algolab.strategies.indicators import WilderRSI


class RsiReversionParams(StrategyParams):
    period: int = Field(default=14, ge=2, le=100, title="RSI period", description="Wilder RSI lookback.")
    oversold: float = Field(
        default=30.0,
        ge=1.0,
        le=49.0,
        title="Oversold threshold",
        description="BUY when RSI rises back above this level.",
        json_schema_extra={"step": 1},
    )
    overbought: float = Field(
        default=70.0,
        ge=51.0,
        le=99.0,
        title="Overbought threshold",
        description="SELL when RSI falls back below this level.",
        json_schema_extra={"step": 1},
    )

    @model_validator(mode="after")
    def _ordered_thresholds(self) -> RsiReversionParams:
        if self.oversold >= self.overbought:
            raise ValueError("oversold must be less than overbought")
        return self


class RsiReversionStrategy(Strategy):
    id = "rsi_reversion"
    name = "RSI Mean Reversion"
    version = "1.0.0"
    description = (
        "Mean-reversion strategy that buys when the Relative Strength Index recovers from oversold levels "
        "and sells when it falls back from overbought levels."
    )
    params_model = RsiReversionParams
    info = StrategyInfo(
        objective=(
            "Profit from short-term overreactions by buying after selling pressure exhausts and exiting "
            "after buying pressure exhausts."
        ),
        indicators_used=("Relative Strength Index (Wilder smoothing)",),
        buy_rule=(
            "BUY at the close of a completed candle when RSI crosses upward out of the oversold region "
            "(previous RSI < oversold and current RSI >= oversold) and no position is held."
        ),
        sell_rule=(
            "SELL the entire position at the close of a completed candle when RSI crosses downward out of "
            "the overbought region (previous RSI > overbought and current RSI <= overbought) while a "
            "position is held."
        ),
        risks=(
            "Strong trends can keep RSI oversold for long periods; buying early can compound losses.",
            "Exits only on an overbought reversal, so a position may be held through a deep decline.",
            "Thresholds are arbitrary conventions and behave differently across assets and intervals.",
            "Parameters tuned on past data are prone to overfitting.",
        ),
        constraints=(
            ParameterConstraint(
                left="oversold",
                operator="<",
                right="overbought",
                message="Oversold threshold must be below the overbought threshold.",
            ),
        ),
        series=(IndicatorSeriesSpec("rsi", "RSI", "rsi", "line", "#a78bfa"),),
    )

    params: RsiReversionParams

    def reset(self) -> None:
        self._rsi = WilderRSI(self.params.period)
        self._prev_rsi: float | None = None

    @property
    def warmup_bars(self) -> int:
        # first RSI value at index `period`; a crossing needs the previous value as well.
        return self.params.period + 1

    @property
    def history_bars(self) -> int:
        # Wilder smoothing has long memory; ~10x the period lets the seed effect decay (<1e-4).
        return max(self.warmup_bars, self.params.period * 10)

    def on_candle(self, candle: Candle) -> StrategyStep:
        rsi = self._rsi.update(float(candle.close))
        signal: Signal | None = None
        p = self.params
        prev = self._prev_rsi
        if rsi is not None and prev is not None:
            values = {"rsi": rsi, "rsi_previous": prev}
            if prev < p.oversold <= rsi:
                signal = Signal(
                    candle.ts,
                    OrderSide.BUY,
                    f"RSI({p.period}) crossed up out of oversold ({prev:.2f} -> {rsi:.2f}, threshold {p.oversold:g})",
                    values,
                )
            elif prev > p.overbought >= rsi:
                signal = Signal(
                    candle.ts,
                    OrderSide.SELL,
                    f"RSI({p.period}) crossed down out of overbought ({prev:.2f} -> {rsi:.2f}, threshold "
                    f"{p.overbought:g})",
                    values,
                )
        if rsi is not None:
            self._prev_rsi = rsi
        return StrategyStep(candle.ts, {"rsi": rsi}, signal)

    def to_state(self) -> dict[str, Any]:
        return {"rsi": self._rsi.state(), "prev_rsi": self._prev_rsi}

    def load_state(self, state: dict[str, Any]) -> None:
        self.reset()
        self._rsi.restore(state["rsi"])
        self._prev_rsi = None if state["prev_rsi"] is None else float(state["prev_rsi"])
