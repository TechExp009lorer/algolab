from __future__ import annotations

import json
import math

import numpy as np
import pytest

from algolab.strategies.indicators import EMA, MACD, SMA, CrossoverDetector, WilderRSI
from tests.helpers import random_walk
from tests.reference_indicators import ema_ref, macd_ref, rsi_ref, sma_ref


def feed(indicator, values):
    return [indicator.update(float(v)) for v in values]


def as_array(values) -> np.ndarray:
    return np.array([np.nan if v is None else v for v in values], dtype=float)


# --- hand-computed values ------------------------------------------------------------------------


def test_sma_hand_computed():
    assert feed(SMA(3), [1, 2, 3, 4, 5, 6]) == [None, None, 2.0, 3.0, 4.0, 5.0]


def test_ema_seeded_with_sma_hand_computed():
    # alpha = 2 / (3 + 1) = 0.5; seed = mean(1, 2, 3) = 2
    assert feed(EMA(3), [1, 2, 3, 4, 5]) == [None, None, 2.0, 3.0, 4.0]


def test_rsi_wilder_hand_computed():
    # closes 10, 11, 12, 11, 13, 12 -> changes +1, +1, -1, +2, -1 (period 3)
    out = feed(WilderRSI(3), [10, 11, 12, 11, 13, 12])
    assert out[:3] == [None, None, None]
    # avg_gain = 2/3, avg_loss = 1/3 -> RS = 2 -> RSI = 66.666...
    assert out[3] == pytest.approx(100 - 100 / 3, abs=1e-12)
    # avg_gain = (2/3*2 + 2)/3 = 10/9 ; avg_loss = (1/3*2 + 0)/3 = 2/9 -> RS = 5 -> 83.333...
    assert out[4] == pytest.approx(100 - 100 / 6, abs=1e-12)
    # avg_gain = 20/27 ; avg_loss = 13/27 -> RS = 20/13 -> 60.606...
    assert out[5] == pytest.approx(100 - 100 / (1 + 20 / 13), abs=1e-12)


def test_rsi_edge_cases():
    assert feed(WilderRSI(3), [1, 2, 3, 4])[-1] == 100.0  # only gains
    assert feed(WilderRSI(3), [5, 5, 5, 5])[-1] == 50.0  # no movement at all
    assert feed(WilderRSI(3), [4, 3, 2, 1])[-1] == pytest.approx(0.0)  # only losses


def test_macd_first_valid_indices():
    m = MACD(3, 5, 2)
    out = [m.update(float(x)) for x in range(1, 12)]
    # MACD line first valid at slow-1 = 4, signal at slow+signal-2 = 5
    assert all(v == (None, None, None) for v in out[:4])
    assert out[4][0] is not None and out[4][1] is None
    assert all(v[1] is not None and v[2] is not None for v in out[5:])


def test_invalid_periods():
    with pytest.raises(ValueError):
        SMA(0)
    with pytest.raises(ValueError):
        EMA(0)
    with pytest.raises(ValueError):
        WilderRSI(0)
    with pytest.raises(ValueError):
        MACD(26, 12, 9)


# --- cross-check against independent pandas implementations ----------------------------------


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_incremental_matches_vectorized_reference(seed):
    closes = random_walk(1500, seed=seed)
    np.testing.assert_allclose(as_array(feed(SMA(20), closes)), sma_ref(closes, 20), rtol=1e-10, equal_nan=True)
    np.testing.assert_allclose(as_array(feed(EMA(26), closes)), ema_ref(closes, 26), rtol=1e-10, equal_nan=True)
    np.testing.assert_allclose(
        as_array(feed(WilderRSI(14), closes)), rsi_ref(closes, 14), rtol=1e-9, atol=1e-9, equal_nan=True
    )
    m = MACD(12, 26, 9)
    out = [m.update(float(c)) for c in closes]
    macd, sig, hist = macd_ref(closes, 12, 26, 9)
    np.testing.assert_allclose(as_array([o[0] for o in out]), macd, rtol=1e-9, atol=1e-9, equal_nan=True)
    np.testing.assert_allclose(as_array([o[1] for o in out]), sig, rtol=1e-9, atol=1e-9, equal_nan=True)
    np.testing.assert_allclose(as_array([o[2] for o in out]), hist, rtol=1e-9, atol=1e-9, equal_nan=True)


# --- state persistence (live trading resumes exactly) -------------------------------------------


@pytest.mark.parametrize(
    "factory",
    [lambda: SMA(10), lambda: EMA(10), lambda: WilderRSI(14), lambda: MACD(12, 26, 9)],
)
def test_state_round_trip_is_exact(factory):
    closes = random_walk(400, seed=11)
    reference = factory()
    expected = [reference.update(float(c)) for c in closes]
    for split in (5, 20, 150, 399):
        first = factory()
        got = [first.update(float(c)) for c in closes[:split]]
        state = json.loads(json.dumps(first.state()))  # through JSON like the DB does
        second = factory()
        second.restore(state)
        got += [second.update(float(c)) for c in closes[split:]]
        assert got == expected  # bit-for-bit identical


# --- crossover detector -------------------------------------------------------------------------


def test_crossover_detector_first_regime_is_not_a_cross():
    d = CrossoverDetector()
    assert d.update(2.0, 1.0) == 0
    assert d.update(3.0, 1.0) == 0
    assert d.update(0.5, 1.0) == -1
    assert d.update(0.4, 1.0) == 0
    assert d.update(1.5, 1.0) == 1


def test_crossover_detector_ignores_ties_and_reports_once():
    d = CrossoverDetector()
    seq = [(1.0, 2.0), (2.0, 2.0), (1.0, 2.0), (2.0, 2.0), (3.0, 2.0), (3.0, 2.0), (2.0, 2.0), (3.0, 2.0)]
    results = [d.update(a, b) for a, b in seq]
    # below, tie (keeps below), below, tie, above -> one upward cross; tie then above again -> nothing
    assert results == [0, 0, 0, 0, 1, 0, 0, 0]


def test_crossover_detector_float_noise_is_a_tie():
    d = CrossoverDetector()
    d.update(1.0, 2.0)
    assert d.update(100.0 + 1e-13, 100.0) == 0
    assert d.last_sign == -1
    assert not math.isnan(d.update(101.0, 100.0))
