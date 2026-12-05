"""Deterministic generator for the versioned DEMO DATA fixtures.

The fixtures are **synthetic** (not real market prices). They are produced by a regime-switching
geometric Brownian motion with slow mean reversion toward a cyclical trend, simulated on a 5-minute
grid and aggregated into hourly and daily OHLCV bars. This yields realistic-looking structure —
bull/bear phases, volatility clustering by regime, overnight gaps for equities, U-shaped intraday
volume — with enough movement to exercise every strategy's buy *and* sell rules.

Output is committed under ``fixtures/<version>/`` together with a manifest of SHA-256 checksums.
Because NumPy does not guarantee identical random streams across versions, the committed CSV files
(not this generator) are the source of truth; regenerating with different library versions must be
published as a new fixture version.

Run: ``python -m algolab.cli generate-demo-data`` (see README).
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import zlib
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import numpy as np

from algolab.domain.enums import AssetClass
from algolab.domain.intervals import Interval
from algolab.marketdata import calendar

FIXTURE_VERSION = "v1"
GENERATOR_VERSION = "1"
BASE_SEED = 20240601
STEP_MINUTES = 5
DAILY_START = date(2021, 1, 1)
DAILY_END = date(2026, 1, 1)  # exclusive
HOURLY_START = date(2025, 7, 1)
CSV_HEADER = ("timestamp", "open", "high", "low", "close", "volume")


@dataclass(frozen=True, slots=True)
class SeriesSpec:
    symbol: str
    asset_class: AssetClass
    start_price: float
    annual_vol: float
    trend: float  # annual log drift of the anchor
    cycle_days: float
    cycle_amp: float  # log amplitude of the anchor cycle
    step_volume: float  # mean volume per 5-minute step
    volume_decimals: int
    overnight_vol: float = 0.0  # equities only


SPECS: tuple[SeriesSpec, ...] = (
    SeriesSpec("BTC-USD", AssetClass.CRYPTO, 29_000.0, 0.62, 0.30, 520.0, 0.42, 38.0, 6),
    SeriesSpec("ETH-USD", AssetClass.CRYPTO, 730.0, 0.78, 0.38, 470.0, 0.48, 520.0, 5),
    SeriesSpec("AAPL", AssetClass.EQUITY, 132.0, 0.27, 0.10, 410.0, 0.16, 760_000.0, 0, 0.009),
    SeriesSpec("MSFT", AssetClass.EQUITY, 222.0, 0.26, 0.13, 450.0, 0.15, 330_000.0, 0, 0.008),
    SeriesSpec("NVDA", AssetClass.EQUITY, 13.1, 0.52, 0.55, 380.0, 0.35, 4_200_000.0, 0, 0.018),
    SeriesSpec("TSLA", AssetClass.EQUITY, 240.0, 0.58, 0.05, 360.0, 0.38, 1_350_000.0, 0, 0.022),
    SeriesSpec("AMZN", AssetClass.EQUITY, 162.0, 0.33, 0.06, 430.0, 0.20, 640_000.0, 0, 0.011),
)

# regime: (annual drift, volatility multiplier, volume multiplier)
REGIMES = ((0.85, 0.95, 1.10), (-0.75, 1.25, 1.35), (0.0, 0.70, 0.80))
REGIME_SWITCH_PROB_PER_DAY = 1.0 / 55.0
MEAN_REVERSION_PER_YEAR = 1.6


@dataclass(slots=True)
class Bar:
    ts: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float


class _Path:
    """Sequential log-price simulator shared by crypto and equity generation."""

    def __init__(self, spec: SeriesSpec, seed: int) -> None:
        self.spec = spec
        self.rng = np.random.default_rng(seed)
        self.logp = math.log(spec.start_price)
        self.regime = 2
        self.t0 = datetime.combine(DAILY_START, datetime.min.time(), tzinfo=UTC)

    def maybe_switch_regime(self) -> None:
        if self.rng.random() < REGIME_SWITCH_PROB_PER_DAY:
            choices = [r for r in range(len(REGIMES)) if r != self.regime]
            self.regime = int(self.rng.choice(choices))

    def anchor(self, ts: datetime) -> float:
        days = (ts - self.t0).total_seconds() / 86400.0
        return (
            math.log(self.spec.start_price)
            + self.spec.trend * days / 365.0
            + self.spec.cycle_amp * math.sin(2 * math.pi * days / self.spec.cycle_days)
        )

    def steps(self, ts: datetime, count: int, minutes_per_year: float) -> list[float]:
        drift, vol_mult, _ = REGIMES[self.regime]
        sigma = self.spec.annual_vol * vol_mult
        dt = STEP_MINUTES / minutes_per_year
        anchor = self.anchor(ts)
        shocks = self.rng.standard_normal(count)
        prices: list[float] = []
        for z in shocks:
            self.logp += (
                (drift - 0.5 * sigma * sigma) * dt
                + MEAN_REVERSION_PER_YEAR * (anchor - self.logp) * dt
                + sigma * math.sqrt(dt) * float(z)
            )
            prices.append(math.exp(self.logp))
        return prices

    def volume(self, abs_return: float, seasonal: float, steps: int) -> float:
        _, _, vol_mult = REGIMES[self.regime]
        noise = float(self.rng.lognormal(0.0, 0.35))
        return self.spec.step_volume * steps * vol_mult * seasonal * noise * (1.0 + 30.0 * abs_return)


def _bar_from_path(ts: datetime, open_price: float, path: list[float], volume: float) -> Bar:
    return Bar(ts, open_price, max(open_price, *path), min(open_price, *path), path[-1], volume)


def generate_crypto(spec: SeriesSpec) -> tuple[list[Bar], list[Bar]]:
    """Return (hourly bars, daily bars) covering DAILY_START..DAILY_END (UTC, 24/7)."""
    path = _Path(spec, BASE_SEED + zlib.crc32(spec.symbol.encode()))
    minutes_per_year = 365.0 * 24 * 60
    hourly: list[Bar] = []
    daily: list[Bar] = []
    day = DAILY_START
    prev_close = spec.start_price
    while day < DAILY_END:
        path.maybe_switch_regime()
        day_bars: list[Bar] = []
        for hour in range(24):
            ts = datetime(day.year, day.month, day.day, hour, tzinfo=UTC)
            prices = path.steps(ts, 60 // STEP_MINUTES, minutes_per_year)
            seasonal = 1.0 + 0.25 * math.sin(2 * math.pi * (hour - 9) / 24.0)
            volume = path.volume(abs(prices[-1] / prev_close - 1.0), seasonal, 60 // STEP_MINUTES)
            bar = _bar_from_path(ts, prev_close, prices, volume)
            day_bars.append(bar)
            prev_close = bar.close
        hourly.extend(day_bars)
        daily.append(_aggregate(datetime(day.year, day.month, day.day, tzinfo=UTC), day_bars))
        day += timedelta(days=1)
    return hourly, daily


def generate_equity(spec: SeriesSpec) -> tuple[list[Bar], list[Bar]]:
    """Return (hourly bars, daily bars) for regular sessions between DAILY_START and DAILY_END."""
    path = _Path(spec, BASE_SEED + zlib.crc32(spec.symbol.encode()))
    minutes_per_year = 252.0 * 390
    hourly: list[Bar] = []
    daily: list[Bar] = []
    prev_close = spec.start_price
    for day in calendar.trading_days(DAILY_START, DAILY_END):
        bounds = calendar.session_bounds(day)
        assert bounds is not None
        path.maybe_switch_regime()
        # overnight gap
        path.logp += float(path.rng.normal(0.0, spec.overnight_vol))
        day_open = math.exp(path.logp)
        steps = int((bounds[1] - bounds[0]).total_seconds() // (STEP_MINUTES * 60))
        prices = path.steps(bounds[0], steps, minutes_per_year)
        step_times = [bounds[0] + timedelta(minutes=STEP_MINUTES * i) for i in range(steps)]
        day_bars: list[Bar] = []
        cursor_open = day_open
        for hour_start in calendar.expected_intraday_starts(day, Interval.H1):
            idx = [i for i, t in enumerate(step_times) if hour_start <= t < hour_start + timedelta(hours=1)]
            if not idx:
                continue
            seg = [prices[i] for i in idx]
            minute_of_day = (step_times[idx[0]] - bounds[0]).total_seconds() / 60.0
            seasonal = 1.0 + 0.9 * (((minute_of_day / 390.0) - 0.5) * 2) ** 2  # U-shaped volume
            volume = path.volume(abs(seg[-1] / cursor_open - 1.0), seasonal, len(idx))
            bar = _bar_from_path(hour_start, cursor_open, seg, volume)
            day_bars.append(bar)
            cursor_open = bar.close
        prev_close = day_bars[-1].close
        hourly.extend(day_bars)
        daily.append(_aggregate(calendar.daily_key(day), day_bars))
    del prev_close
    return hourly, daily


def _aggregate(ts: datetime, bars: list[Bar]) -> Bar:
    return Bar(
        ts=ts,
        open=bars[0].open,
        high=max(b.high for b in bars),
        low=min(b.low for b in bars),
        close=bars[-1].close,
        volume=sum(b.volume for b in bars),
    )


def to_csv(bars: list[Bar], volume_decimals: int) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(CSV_HEADER)
    for b in bars:
        writer.writerow(
            (
                b.ts.strftime("%Y-%m-%dT%H:%M:%SZ"),
                f"{b.open:.2f}",
                f"{b.high:.2f}",
                f"{b.low:.2f}",
                f"{b.close:.2f}",
                f"{b.volume:.{volume_decimals}f}",
            )
        )
    return buf.getvalue().encode()


def generate_all(output_dir: Path) -> dict[str, object]:
    """Generate every fixture file plus ``manifest.json`` into ``output_dir``."""
    output_dir.mkdir(parents=True, exist_ok=True)
    hourly_cutoff = datetime.combine(HOURLY_START, datetime.min.time(), tzinfo=UTC)
    datasets: list[dict[str, object]] = []
    for spec in SPECS:
        if spec.asset_class is AssetClass.CRYPTO:
            hourly, daily = generate_crypto(spec)
        else:
            hourly, daily = generate_equity(spec)
        hourly = [b for b in hourly if b.ts >= hourly_cutoff]
        for interval, bars in ((Interval.D1, daily), (Interval.H1, hourly)):
            filename = f"{spec.symbol}_{interval.value}.csv"
            content = to_csv(bars, spec.volume_decimals)
            (output_dir / filename).write_bytes(content)
            datasets.append(
                {
                    "symbol": spec.symbol,
                    "asset_class": spec.asset_class.value,
                    "interval": interval.value,
                    "file": filename,
                    "rows": len(bars),
                    "first": bars[0].ts.isoformat(),
                    "last": bars[-1].ts.isoformat(),
                    "sha256": hashlib.sha256(content).hexdigest(),
                }
            )
    manifest: dict[str, object] = {
        "version": FIXTURE_VERSION,
        "label": "DEMO DATA",
        "description": (
            "Synthetic, deterministic OHLCV data for offline demonstrations and tests. NOT real market "
            "prices. Generated by algolab.marketdata.demo_generator."
        ),
        "generator_version": GENERATOR_VERSION,
        "seed": BASE_SEED,
        "numpy_version": np.__version__,
        "datasets": datasets,
    }
    (output_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest
