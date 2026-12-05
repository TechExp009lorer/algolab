"""Deterministic *simulated* live feed — for testing the paper-trading pipeline end-to-end.

Prices are a smooth deterministic function of wall-clock time (sum of incommensurate sine waves in
log space), so the feed produces new candles as real time passes, frequent indicator crossovers, and
identical values for any given timestamp. It is NOT market data: the source is labeled
"Simulated feed" everywhere, must be chosen explicitly when creating a session, can be disabled with
``ENABLE_SIMULATED_FEED=false``, and is never used as an automatic fallback.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import ROUND_HALF_EVEN, Decimal

from algolab.domain.enums import AssetClass
from algolab.domain.intervals import Interval, ensure_utc, utcnow
from algolab.domain.models import Candle, Quote
from algolab.marketdata.base import MarketDataProvider, ProviderInfo, ProviderStatus, UnsupportedRequestError

CENT = Decimal("0.01")
SAMPLES_PER_CANDLE = 12
MAX_CANDLES_PER_CALL = 20_000
SPREAD = 0.0001


@dataclass(frozen=True, slots=True)
class _Wave:
    period_minutes: float
    amplitude: float
    phase: float


@dataclass(frozen=True, slots=True)
class _SimSpec:
    base: float
    waves: tuple[_Wave, ...]
    base_volume: float


SIM_SPECS: dict[str, _SimSpec] = {
    "BTC-USD": _SimSpec(
        60_000.0,
        (
            _Wave(1440.0, 0.030, 0.3),
            _Wave(97.0, 0.012, 1.1),
            _Wave(23.0, 0.005, 2.0),
            _Wave(7.3, 0.0025, 0.7),
            _Wave(2.9, 0.0012, 2.6),
        ),
        3.5,
    ),
    "ETH-USD": _SimSpec(
        3_000.0,
        (
            _Wave(1440.0, 0.035, 1.9),
            _Wave(83.0, 0.014, 0.4),
            _Wave(19.0, 0.006, 1.6),
            _Wave(6.1, 0.003, 2.2),
            _Wave(2.3, 0.0015, 0.9),
        ),
        45.0,
    ),
}


class SimulatedFeedProvider(MarketDataProvider):
    info = ProviderInfo(
        id="simulated",
        name="Simulated feed (synthetic)",
        description="Deterministic synthetic real-time feed for testing paper trading. Not market data.",
        asset_classes=frozenset({AssetClass.CRYPTO}),
        intervals=(Interval.M1, Interval.M5, Interval.M15, Interval.H1),
        supports_historical=True,
        supports_live=True,
        is_synthetic=True,
        requires_credentials=False,
        data_notice="SIMULATED FEED — synthetic prices generated from the clock for testing. Not market data.",
        symbols=frozenset(SIM_SPECS),
    )

    def __init__(self, clock: Callable[[], datetime] = utcnow) -> None:
        self._clock = clock

    @staticmethod
    def price_at(symbol: str, ts: datetime) -> float:
        spec = SIM_SPECS.get(symbol)
        if spec is None:
            raise UnsupportedRequestError(f"The simulated feed does not cover {symbol}")
        minutes = ensure_utc(ts).timestamp() / 60.0
        log_dev = sum(w.amplitude * math.sin(2.0 * math.pi * minutes / w.period_minutes + w.phase) for w in spec.waves)
        return spec.base * math.exp(log_dev)

    def _candle(self, symbol: str, start: datetime, interval: Interval) -> Candle:
        step = interval.delta / SAMPLES_PER_CANDLE
        samples = [self.price_at(symbol, start + step * i) for i in range(SAMPLES_PER_CANDLE + 1)]
        spec = SIM_SPECS[symbol]
        activity = abs(samples[-1] / samples[0] - 1.0)
        volume = spec.base_volume * (interval.seconds / 60.0) * (1.0 + 400.0 * activity)
        q = _q
        return Candle(
            ts=start,
            open=q(samples[0]),
            high=q(max(samples)),
            low=q(min(samples)),
            close=q(samples[-1]),
            volume=Decimal(f"{volume:.6f}"),
        )

    def fetch_candles(self, symbol: str, interval: Interval, start: datetime, end: datetime) -> list[Candle]:
        """Completed candles only (a candle exists once its end time has passed)."""
        if interval not in self.info.intervals:
            raise UnsupportedRequestError(f"The simulated feed does not support {interval.value}")
        if symbol not in SIM_SPECS:
            raise UnsupportedRequestError(f"The simulated feed does not cover {symbol}")
        now = self._clock()
        cursor = interval.floor(ensure_utc(start))
        if cursor < start:
            cursor += interval.delta
        end = min(ensure_utc(end), interval.floor(now))  # exclude the in-progress candle
        out: list[Candle] = []
        while cursor < end and len(out) < MAX_CANDLES_PER_CALL:
            out.append(self._candle(symbol, cursor, interval))
            cursor += interval.delta
        return out

    def fetch_quote(self, symbol: str) -> Quote:
        now = self._clock().replace(microsecond=0)
        mid = self.price_at(symbol, now)
        return Quote(
            symbol=symbol,
            ts=now,
            bid=_q(mid * (1 - SPREAD)),
            ask=_q(mid * (1 + SPREAD)),
            last=_q(mid),
            source="simulated",
            feed="simulated",
            is_realtime=True,
            is_synthetic=True,
        )

    def check_status(self) -> ProviderStatus:
        return ProviderStatus("simulated", "ok", "Synthetic feed generated locally (not market data)", utcnow(), 0.0)


def _q(value: float) -> Decimal:
    return Decimal(repr(value)).quantize(CENT, rounding=ROUND_HALF_EVEN)


def candle_end(candle: Candle, interval: Interval) -> datetime:
    return candle.ts + interval.delta


__all__ = ["SIM_SPECS", "SimulatedFeedProvider", "candle_end", "timedelta"]
