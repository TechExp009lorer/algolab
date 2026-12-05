"""Incremental (streaming) technical indicators.

These classes are the *only* indicator implementations used to make trading decisions. They consume
one completed candle close at a time, so they cannot see the future by construction, and the exact
same code runs in historical backtests and live paper trading.

Formulas (also documented in docs/STRATEGIES.md):

* SMA(n)_t   = (1/n) * sum(close_{t-n+1..t})                       first value at index n-1
* EMA(n)_t   = a * x_t + (1 - a) * EMA_{t-1},  a = 2 / (n + 1)
               seeded with the SMA of the first n inputs              first value at index n-1
* RSI(n)     = Wilder's RSI: initial average gain/loss = simple mean of the first n changes, then
               avg_t = (avg_{t-1} * (n - 1) + x_t) / n  (Wilder smoothing, i.e. RMA)
               RSI = 100 - 100 / (1 + avg_gain / avg_loss)
               avg_loss == 0 -> RSI = 100 (or 50 when there was no movement at all)
                                                                      first value at index n
* MACD(f,s,g): macd = EMA_f - EMA_s; signal = EMA_g(macd) seeded with the SMA of the first g MACD
               values; histogram = macd - signal                      signal first value at s+g-2

All state can be serialized with ``state()`` / ``restore()`` (plain JSON types) so a live session
can resume exactly where it stopped. Python floats round-trip exactly through JSON.
"""

from __future__ import annotations

import math
from collections import deque
from typing import Any

Number = float


class SMA:
    __slots__ = ("_window", "period")

    def __init__(self, period: int) -> None:
        if period < 1:
            raise ValueError("SMA period must be >= 1")
        self.period = period
        self._window: deque[float] = deque(maxlen=period)

    def update(self, value: float) -> float | None:
        self._window.append(value)
        if len(self._window) < self.period:
            return None
        # fsum is exactly rounded, so the result does not depend on accumulated rolling-sum drift.
        return math.fsum(self._window) / self.period

    def state(self) -> dict[str, Any]:
        return {"window": list(self._window)}

    def restore(self, state: dict[str, Any]) -> None:
        self._window = deque((float(v) for v in state["window"]), maxlen=self.period)


class EMA:
    __slots__ = ("_seed", "alpha", "period", "value")

    def __init__(self, period: int) -> None:
        if period < 1:
            raise ValueError("EMA period must be >= 1")
        self.period = period
        self.alpha = 2.0 / (period + 1.0)
        self._seed: list[float] = []
        self.value: float | None = None

    def update(self, x: float) -> float | None:
        if self.value is None:
            self._seed.append(x)
            if len(self._seed) < self.period:
                return None
            self.value = math.fsum(self._seed) / self.period
            self._seed = []
            return self.value
        self.value = self.alpha * x + (1.0 - self.alpha) * self.value
        return self.value

    def state(self) -> dict[str, Any]:
        return {"seed": list(self._seed), "value": self.value}

    def restore(self, state: dict[str, Any]) -> None:
        self._seed = [float(v) for v in state["seed"]]
        self.value = None if state["value"] is None else float(state["value"])


class WilderRSI:
    __slots__ = ("_avg_gain", "_avg_loss", "_gains", "_losses", "_prev", "period")

    def __init__(self, period: int) -> None:
        if period < 1:
            raise ValueError("RSI period must be >= 1")
        self.period = period
        self._prev: float | None = None
        self._gains: list[float] = []
        self._losses: list[float] = []
        self._avg_gain: float | None = None
        self._avg_loss: float | None = None

    def update(self, close: float) -> float | None:
        if self._prev is None:
            self._prev = close
            return None
        change = close - self._prev
        self._prev = close
        gain = change if change > 0.0 else 0.0
        loss = -change if change < 0.0 else 0.0
        if self._avg_gain is None or self._avg_loss is None:
            self._gains.append(gain)
            self._losses.append(loss)
            if len(self._gains) < self.period:
                return None
            self._avg_gain = math.fsum(self._gains) / self.period
            self._avg_loss = math.fsum(self._losses) / self.period
            self._gains, self._losses = [], []
        else:
            n = self.period
            self._avg_gain = (self._avg_gain * (n - 1) + gain) / n
            self._avg_loss = (self._avg_loss * (n - 1) + loss) / n
        return rsi_from_averages(self._avg_gain, self._avg_loss)

    def state(self) -> dict[str, Any]:
        return {
            "prev": self._prev,
            "gains": list(self._gains),
            "losses": list(self._losses),
            "avg_gain": self._avg_gain,
            "avg_loss": self._avg_loss,
        }

    def restore(self, state: dict[str, Any]) -> None:
        self._prev = None if state["prev"] is None else float(state["prev"])
        self._gains = [float(v) for v in state["gains"]]
        self._losses = [float(v) for v in state["losses"]]
        self._avg_gain = None if state["avg_gain"] is None else float(state["avg_gain"])
        self._avg_loss = None if state["avg_loss"] is None else float(state["avg_loss"])


def rsi_from_averages(avg_gain: float, avg_loss: float) -> float:
    if avg_loss == 0.0:
        return 100.0 if avg_gain > 0.0 else 50.0
    rs = avg_gain / avg_loss
    return 100.0 - 100.0 / (1.0 + rs)


class MACD:
    __slots__ = ("_fast", "_signal", "_slow")

    def __init__(self, fast: int, slow: int, signal: int) -> None:
        if not fast < slow:
            raise ValueError("MACD fast period must be less than slow period")
        self._fast = EMA(fast)
        self._slow = EMA(slow)
        self._signal = EMA(signal)

    def update(self, x: float) -> tuple[float | None, float | None, float | None]:
        fast = self._fast.update(x)
        slow = self._slow.update(x)
        if fast is None or slow is None:
            return None, None, None
        macd = fast - slow
        signal = self._signal.update(macd)
        if signal is None:
            return macd, None, None
        return macd, signal, macd - signal

    def state(self) -> dict[str, Any]:
        return {"fast": self._fast.state(), "slow": self._slow.state(), "signal": self._signal.state()}

    def restore(self, state: dict[str, Any]) -> None:
        self._fast.restore(state["fast"])
        self._slow.restore(state["slow"])
        self._signal.restore(state["signal"])


class CrossoverDetector:
    """Detects sign changes of ``a - b``.

    * An exact (or float-noise) tie keeps the previous regime, so "touch and continue" never produces a
      signal and a cross is reported only once, on the candle where the regime actually flips.
    * The first observed regime only *initializes* the detector; it is not a cross.
    """

    __slots__ = ("last_sign",)

    REL_TOLERANCE = 1e-12

    def __init__(self) -> None:
        self.last_sign = 0

    def update(self, a: float, b: float) -> int:
        """Return +1 for an upward cross (a moves above b), -1 for a downward cross, else 0."""
        diff = a - b
        tolerance = self.REL_TOLERANCE * max(abs(a), abs(b), 1.0)
        if math.isnan(diff) or abs(diff) <= tolerance:
            return 0
        sign = 1 if diff > 0 else -1
        previous = self.last_sign
        self.last_sign = sign
        if previous == 0 or previous == sign:
            return 0
        return sign

    def state(self) -> dict[str, Any]:
        return {"last_sign": self.last_sign}

    def restore(self, state: dict[str, Any]) -> None:
        self.last_sign = int(state["last_sign"])
