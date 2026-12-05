from __future__ import annotations

import json
from datetime import timedelta
from itertools import pairwise

import numpy as np
import pytest

from algolab.domain.enums import OrderSide
from algolab.strategies import STRATEGIES, StrategyParamsError, create_strategy, default_params
from algolab.strategies.base import describe_parameters
from tests.helpers import candles_from_closes, random_walk, signal_list
from tests.reference_indicators import macd_ref, rsi_ref, sma_ref

# ------------------------------------------------------------------ parameters -----------------


def test_registry_contains_three_strategies_with_documented_defaults():
    assert set(STRATEGIES) == {"sma_crossover", "rsi_reversion", "macd_crossover"}
    assert default_params("sma_crossover") == {"fast_period": 20, "slow_period": 50}
    assert default_params("rsi_reversion") == {"period": 14, "oversold": 30.0, "overbought": 70.0}
    assert default_params("macd_crossover") == {"fast_period": 12, "slow_period": 26, "signal_period": 9}


@pytest.mark.parametrize(
    ("strategy_id", "params", "fragment"),
    [
        ("sma_crossover", {"fast_period": 50, "slow_period": 20}, "fast_period must be less than slow_period"),
        ("sma_crossover", {"fast_period": 20, "slow_period": 20}, "fast_period must be less than slow_period"),
        ("sma_crossover", {"fast_period": 1}, "greater than or equal to 2"),
        ("sma_crossover", {"fast_period": 5, "slow_period": 1000}, "less than or equal to 400"),
        ("sma_crossover", {"bogus": 1}, "Extra inputs are not permitted"),
        ("rsi_reversion", {"oversold": 60}, "less than or equal to 49"),
        ("rsi_reversion", {"period": 1}, "greater than or equal to 2"),
        ("macd_crossover", {"fast_period": 30, "slow_period": 26}, "fast_period must be less than slow_period"),
        ("macd_crossover", {"signal_period": "x"}, "valid integer"),
    ],
)
def test_invalid_parameters_are_rejected(strategy_id, params, fragment):
    with pytest.raises(StrategyParamsError) as exc:
        create_strategy(strategy_id, params)
    assert fragment in str(exc.value)


def test_parameter_specs_are_derived_from_models():
    specs = {s.name: s for s in describe_parameters(STRATEGIES["sma_crossover"].params_model)}
    assert specs["fast_period"].minimum == 2 and specs["fast_period"].maximum == 200
    assert specs["fast_period"].type == "integer" and specs["fast_period"].default == 20
    rsi = {s.name: s for s in describe_parameters(STRATEGIES["rsi_reversion"].params_model)}
    assert rsi["oversold"].type == "number" and rsi["oversold"].maximum == 49


# ------------------------------------------------------------------ SMA crossover --------------


def test_sma_crossover_signals_exactly_at_crossings():
    # fast(2) vs slow(4): falling then rising then falling
    closes = [10, 9, 8, 7, 6, 7, 8, 9, 10, 9, 8, 7, 6]
    strat = create_strategy("sma_crossover", {"fast_period": 2, "slow_period": 4})
    candles = candles_from_closes(closes)
    steps = strat.run(candles)
    sigs = signal_list(steps)
    fast = sma_ref(np.array(closes, float), 2)
    slow = sma_ref(np.array(closes, float), 4)
    diff = fast - slow
    expected = []
    prev = 0
    for i, d in enumerate(diff):
        if np.isnan(d) or d == 0:
            continue
        sign = 1 if d > 0 else -1
        if prev and sign != prev:
            expected.append((candles[i].ts, OrderSide.BUY if sign > 0 else OrderSide.SELL))
        prev = sign
    assert sigs == expected
    assert [s for _, s in sigs] == [OrderSide.BUY, OrderSide.SELL]


def test_sma_crossover_no_signal_during_warmup_and_no_duplicates():
    closes = list(np.linspace(100, 50, 30)) + list(np.linspace(50, 150, 60))  # one regime change
    strat = create_strategy("sma_crossover", {"fast_period": 5, "slow_period": 10})
    steps = strat.run(candles_from_closes(closes))
    first_signal_index = next(i for i, s in enumerate(steps) if s.signal)
    assert first_signal_index >= strat.warmup_bars
    assert [s.signal.side for s in steps if s.signal] == [OrderSide.BUY]  # one cross -> one signal


# ------------------------------------------------------------------ RSI -----------------------


def test_rsi_signals_match_threshold_crossings():
    closes = random_walk(800, seed=5, vol=0.03)
    params = {"period": 14, "oversold": 30, "overbought": 70}
    steps = create_strategy("rsi_reversion", params).run(candles_from_closes(list(closes)))
    rounded = np.array([round(c, 2) for c in closes])
    rsi = rsi_ref(rounded, 14)
    expected = []
    for i in range(1, len(rsi)):
        a, b = rsi[i - 1], rsi[i]
        if np.isnan(a) or np.isnan(b):
            continue
        if a < 30 <= b:
            expected.append((i, OrderSide.BUY))
        elif a > 70 >= b:
            expected.append((i, OrderSide.SELL))
    got = [(i, s.signal.side) for i, s in enumerate(steps) if s.signal]
    assert got == expected
    assert any(side is OrderSide.BUY for _, side in got) and any(side is OrderSide.SELL for _, side in got)


def test_rsi_buy_requires_crossing_out_of_oversold():
    # steady decline pushes RSI to ~0, then a rebound lifts it above 30 exactly once
    closes = [100 - i for i in range(20)] + [80 + 3 * i for i in range(1, 6)]
    steps = create_strategy("rsi_reversion", {"period": 5}).run(candles_from_closes(closes))
    sides = [s.signal.side for s in steps if s.signal]
    assert sides == [OrderSide.BUY]
    idx = next(i for i, s in enumerate(steps) if s.signal)
    assert steps[idx - 1].indicators["rsi"] < 30 <= steps[idx].indicators["rsi"]


# ------------------------------------------------------------------ MACD ----------------------


def test_macd_signals_match_histogram_sign_changes():
    closes = random_walk(600, seed=9)
    steps = create_strategy("macd_crossover", {}).run(candles_from_closes(list(closes)))
    rounded = np.array([round(c, 2) for c in closes])
    _, _, hist = macd_ref(rounded, 12, 26, 9)
    expected, prev = [], 0
    for i, h in enumerate(hist):
        if np.isnan(h) or abs(h) <= 1e-12 * max(abs(rounded[i]), 1):
            continue
        sign = 1 if h > 0 else -1
        if prev and sign != prev:
            expected.append((i, OrderSide.BUY if sign > 0 else OrderSide.SELL))
        prev = sign
    got = [(i, s.signal.side) for i, s in enumerate(steps) if s.signal]
    assert got == expected
    assert len(got) > 10
    sides = [s for _, s in got]
    assert all(a != b for a, b in pairwise(sides))  # strictly alternating


# ------------------------------------------------------------------ properties ----------------


@pytest.mark.parametrize("strategy_id", sorted(STRATEGIES))
def test_identical_input_produces_identical_signals(strategy_id):
    candles = candles_from_closes(list(random_walk(500, seed=21)), step=timedelta(hours=1))
    a = create_strategy(strategy_id).run(candles)
    b = create_strategy(strategy_id).run(candles)
    assert a == b


@pytest.mark.parametrize("strategy_id", sorted(STRATEGIES))
def test_no_lookahead_future_candles_do_not_change_past_signals(strategy_id):
    closes = list(random_walk(600, seed=33))
    base = create_strategy(strategy_id).run(candles_from_closes(closes))
    cut = 300
    altered = closes[:cut] + [c * 3.0 for c in closes[cut:]]  # wildly different future
    other = create_strategy(strategy_id).run(candles_from_closes(altered))
    assert base[:cut] == other[:cut]


@pytest.mark.parametrize("strategy_id", sorted(STRATEGIES))
def test_state_round_trip_resumes_identically(strategy_id):
    candles = candles_from_closes(list(random_walk(400, seed=44)))
    expected = create_strategy(strategy_id).run(candles)
    first = create_strategy(strategy_id)
    got = first.run(candles[:173])
    state = json.loads(json.dumps(first.to_state()))
    second = create_strategy(strategy_id)
    second.load_state(state)
    got += second.run(candles[173:])
    assert got == expected


@pytest.mark.parametrize("strategy_id", sorted(STRATEGIES))
def test_no_signals_before_warmup(strategy_id):
    candles = candles_from_closes(list(random_walk(400, seed=55, vol=0.05)))
    strat = create_strategy(strategy_id)
    steps = strat.run(candles)
    assert all(s.signal is None for s in steps[: strat.warmup_bars])
    assert strat.history_bars >= strat.warmup_bars
