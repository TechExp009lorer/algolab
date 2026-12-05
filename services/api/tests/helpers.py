"""Shared test helpers: candle builders and a scripted strategy for exact engine tests."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any, ClassVar

import numpy as np

from algolab.domain.enums import AssetClass, OrderSide
from algolab.domain.models import Candle, InstrumentSpec
from algolab.strategies.base import Signal, Strategy, StrategyInfo, StrategyParams, StrategyStep

T0 = datetime(2024, 1, 1, tzinfo=UTC)

CRYPTO = InstrumentSpec(
    symbol="BTC-USD",
    asset_class=AssetClass.CRYPTO,
    price_increment=Decimal("0.01"),
    quantity_increment=Decimal("0.00000001"),
    min_quantity=Decimal("0.00000001"),
    min_notional=Decimal("1"),
)

EQUITY = InstrumentSpec(
    symbol="AAPL",
    asset_class=AssetClass.EQUITY,
    price_increment=Decimal("0.01"),
    quantity_increment=Decimal("1"),
    min_quantity=Decimal("1"),
    min_notional=Decimal("1"),
)


def D(x: object) -> Decimal:
    return Decimal(str(x))


def candle(
    i: int,
    o: object,
    h: object = None,
    low: object = None,
    c: object = None,
    v: object = 1,
    step: timedelta = timedelta(days=1),
    start: datetime = T0,
) -> Candle:
    o_d = D(o)
    c_d = D(c) if c is not None else o_d
    h_d = D(h) if h is not None else max(o_d, c_d)
    l_d = D(low) if low is not None else min(o_d, c_d)
    return Candle(ts=start + i * step, open=o_d, high=h_d, low=l_d, close=c_d, volume=D(v))


def candles_from_closes(
    closes: Sequence[float], step: timedelta = timedelta(days=1), start: datetime = T0
) -> list[Candle]:
    """Open = previous close (first open = first close); high/low envelope open/close."""
    out: list[Candle] = []
    prev = closes[0]
    for i, close in enumerate(closes):
        o = prev
        out.append(candle(i, round(o, 2), c=round(close, 2), step=step, start=start))
        prev = close
    return out


def random_walk(n: int, seed: int = 7, start: float = 100.0, vol: float = 0.02) -> np.ndarray:
    rng = np.random.default_rng(seed)
    returns = rng.normal(0.0, vol, size=n)
    return start * np.exp(np.cumsum(returns))


class ScriptedParams(StrategyParams):
    pass


class ScriptedStrategy(Strategy):
    """Emits predetermined signals at candle indices — lets engine tests check exact arithmetic."""

    id = "scripted"
    name = "Scripted"
    version = "test"
    description = "test only"
    params_model = ScriptedParams
    info = StrategyInfo(objective="", indicators_used=(), buy_rule="", sell_rule="", risks=())
    script: ClassVar[dict[int, OrderSide]] = {}

    def __init__(self, script: dict[int, OrderSide], warmup: int = 0) -> None:
        self._script = dict(script)
        self._warmup = warmup
        super().__init__(ScriptedParams())

    def reset(self) -> None:
        self._index = -1

    @property
    def warmup_bars(self) -> int:
        return self._warmup

    def on_candle(self, candle: Candle) -> StrategyStep:
        self._index += 1
        side = self._script.get(self._index)
        signal = Signal(candle.ts, side, f"scripted {side.value} at {self._index}", {}) if side else None
        return StrategyStep(candle.ts, {}, signal)

    def to_state(self) -> dict[str, Any]:
        return {"index": self._index}

    def load_state(self, state: dict[str, Any]) -> None:
        self._index = int(state["index"])


def signal_list(steps: Iterable[StrategyStep]) -> list[tuple[datetime, OrderSide]]:
    return [(s.signal.ts, s.signal.side) for s in steps if s.signal is not None]
