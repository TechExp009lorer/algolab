from __future__ import annotations

import math
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import numpy as np

from algolab.domain.enums import AssetClass
from algolab.domain.intervals import Interval
from algolab.engine.metrics import (
    MIN_SHARPE_PERIODS,
    drawdown_series,
    drawdown_stats,
    periods_per_year,
    sharpe_stats,
)
from tests.helpers import D

T = datetime(2024, 1, 1, tzinfo=UTC)


def pts(values):
    return [(T + timedelta(days=i), D(v)) for i, v in enumerate(values)]


def test_max_drawdown_hand_computed():
    s = drawdown_stats(D("100"), pts([120, 90, 130, 104]))
    assert s.max_drawdown_pct == D("25.0000")  # 120 -> 90
    assert s.max_drawdown_amount == D("30")
    assert s.peak_at == T and s.trough_at == T + timedelta(days=1)


def test_drawdown_counts_immediate_loss_from_starting_equity():
    s = drawdown_stats(D("100"), pts([95, 97]))
    assert s.max_drawdown_pct == D("5.0000")


def test_drawdown_zero_for_monotonic_growth():
    s = drawdown_stats(D("100"), pts([101, 102, 103]))
    assert s.max_drawdown_pct == 0 and s.peak_at is None


def test_drawdown_series():
    assert drawdown_series(D("100"), [D(110), D(99), D(121)]) == [D("0.0000"), D("10.0000"), D("0.0000")]


def test_periods_per_year():
    assert periods_per_year(Interval.D1, AssetClass.CRYPTO) == 365
    assert periods_per_year(Interval.H1, AssetClass.CRYPTO) == 8760
    assert periods_per_year(Interval.D1, AssetClass.EQUITY) == 252
    assert periods_per_year(Interval.H1, AssetClass.EQUITY) == Decimal("1638")


def test_sharpe_requires_enough_periods():
    s = sharpe_stats(D("100"), [D(100 + i) for i in range(MIN_SHARPE_PERIODS - 1)], D(365), D(0))
    assert s.value is None and s.status == "insufficient_data"


def test_sharpe_zero_volatility():
    s = sharpe_stats(D("100"), [D("100")] * 60, D(365), D(0))
    assert s.value is None and s.status == "zero_volatility"


def test_sharpe_matches_manual_formula():
    rng = np.random.default_rng(0)
    eq = 100 * np.cumprod(1 + rng.normal(0.001, 0.01, 200))
    s = sharpe_stats(D("100"), [Decimal(repr(float(x))) for x in eq], D(252), D("0.02"))
    series = np.r_[100.0, eq]
    r = series[1:] / series[:-1] - 1
    rf = (1.02) ** (1 / 252) - 1
    expected = (r - rf).mean() / (r - rf).std(ddof=1) * math.sqrt(252)
    assert s.status == "ok"
    assert float(s.value) == round(expected, 4)
