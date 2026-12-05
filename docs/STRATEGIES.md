# Strategies and indicators

All three strategies implement one interface (`services/api/src/algolab/strategies/base.py`) and use
one set of **streaming indicators** (`strategies/indicators.py`). The same code runs in historical
backtests, live paper sessions, strategy previews and chart overlays, so the plotted indicator values
are exactly the values that made each decision.

## 1. Common model

* A strategy receives **completed candles only**, one at a time, in chronological order
  (`on_candle`). It never sees future candles, cash, positions or orders.
* It may emit a `Signal` (BUY or SELL) **at the close** of the candle being processed, with a reason
  and the indicator values that triggered it. Signal generation is separate from execution.
* Execution happens later and elsewhere:
  * backtest — at the **open of the next candle** (adverse slippage + fee);
  * live paper trading — at the **first fresh quote observed after the signal** (ask for buys, bid for
    sells, plus slippage + fee).
* **Order policy** (`engine/execution.py → decide_order`): long-only, single entry, no leverage.
  * BUY while flat → market order sized to `allocation_pct` % of available cash, fees included,
    rounded *down* to the instrument's quantity increment (whole shares for equities).
  * BUY while long → ignored ("scaling in is disabled"); SELL while flat → ignored ("short selling is
    disabled"); any signal while an order is pending → ignored. Ignored signals are logged as events.
  * SELL while long → sells the **entire** position.
  * Orders below the instrument minimum (one whole share for equities, 0.00000001 units for crypto,
    and $1 notional for both), or unaffordable, are **rejected** and recorded with the reason.
* **Warm-up.** `warmup_bars` is the number of candles before the first possible signal;
  `history_bars` (≥ warm-up) is how much history is loaded before the backtest window or live start
  so recursive indicators (EMA, Wilder RSI) have converged. History candles are never traded; the
  first possible fill is the open of the first candle inside the window.
* **State.** Every indicator can serialize its state to JSON (`state()` / `restore()`); live
  sessions persist it after each tick and resume exactly where they stopped.

## 2. Indicator formulas

| Indicator | Definition | First value (0-based index) |
|---|---|---|
| SMA(n) | `SMA_t = (1/n) · Σ close_{t-n+1..t}` | `n − 1` |
| EMA(n) | `EMA_t = α·x_t + (1 − α)·EMA_{t−1}`, `α = 2 / (n + 1)`, seeded with the SMA of the first `n` inputs | `n − 1` |
| RSI(n) (Wilder) | changes `Δ_t = close_t − close_{t−1}`; initial average gain/loss = simple mean of the first `n` gains/losses; then `avg_t = (avg_{t−1}·(n − 1) + x_t) / n` (Wilder smoothing / RMA); `RSI = 100 − 100 / (1 + avg_gain / avg_loss)` | `n` |
| MACD(f, s, g) | `MACD = EMA_f − EMA_s`; `signal = EMA_g(MACD)` seeded with the SMA of the first `g` MACD values; `histogram = MACD − signal` | MACD `s − 1`, signal `s + g − 2` |

RSI edge cases: `avg_loss = 0` gives RSI 100, or **50** when there was no movement at all (both
averages zero). Invalid periods (< 1, or fast ≥ slow) raise errors.

### Crossover detection

`CrossoverDetector` tracks the sign of `a − b`:

* the **first** observed regime only initializes the detector (it is not a cross);
* a cross is reported once, on the candle where the sign actually flips (+1 up, −1 down);
* an exact tie, or a difference within float noise (`|a − b| ≤ 1e-12 · max(|a|, |b|, 1)`), keeps the
  previous regime, so "touch and continue" never generates a signal and no signal is duplicated.

## 3. The strategies

### Moving Average Crossover — `sma_crossover`

| Parameter | Default | Range |
|---|---|---|
| `fast_period` | 20 | 2–200 |
| `slow_period` | 50 | 3–400 |

Constraint: `fast_period < slow_period`.

* **BUY**: at the close of a completed candle where the fast SMA crosses from below to above the slow SMA.
* **SELL**: at the close of a completed candle where the fast SMA crosses from above to below the slow SMA.
* Warm-up: `slow_period` candles (the slow SMA's first value only establishes the regime).
* Chart: both SMAs on the price pane.
* Risks: lagging entries/exits, whipsaws in sideways markets, no stop-loss, overfitting.

### RSI Mean Reversion — `rsi_reversion`

| Parameter | Default | Range |
|---|---|---|
| `period` | 14 | 2–100 |
| `oversold` | 30 | 1–49 |
| `overbought` | 70 | 51–99 |

Constraint: `oversold < overbought`.

* **BUY**: RSI crosses *up out of* oversold — previous RSI `< oversold` and current RSI `≥ oversold`.
* **SELL**: RSI crosses *down out of* overbought — previous RSI `> overbought` and current RSI `≤ overbought`.
* Merely being below 30 or above 70 is not a signal; the RSI must leave the zone.
* Warm-up: `period + 1` candles (a crossing needs two RSI values). History: `max(period + 1, 10 · period)`
  so the Wilder seed's influence has decayed below 1e-4.
* Chart: RSI pane with dashed oversold/overbought lines.
* Risks: strong trends keep RSI oversold for long periods; exits only on an overbought reversal, so a
  position can be held through a deep decline.

### MACD Crossover — `macd_crossover`

| Parameter | Default | Range |
|---|---|---|
| `fast_period` | 12 | 2–100 |
| `slow_period` | 26 | 3–200 |
| `signal_period` | 9 | 2–100 |

Constraint: `fast_period < slow_period`.

* **BUY**: the MACD line crosses from below to above the signal line (histogram turns positive).
* **SELL**: the MACD line crosses from above to below the signal line (histogram turns negative).
* Warm-up: `slow + signal − 1` candles. History: warm-up `+ 2 · (slow + signal)` so both EMA seeds decay.
* Chart: MACD pane with MACD line, signal line and histogram.
* Risks: false crossovers in ranges (each paying fees and slippage), lag.

## 4. How correctness is verified

`services/api/tests/unit/test_indicators.py` and `test_strategies.py`:

* hand-computed SMA, EMA (SMA seed), Wilder RSI and MACD first-valid indices;
* the streaming indicators match **independent vectorized pandas/NumPy reference implementations**
  (`tests/reference_indicators.py`) on random walks;
* RSI edge cases, invalid periods and invalid parameter combinations (rejected with field errors);
* signals occur exactly at the crossings / threshold exits, never during warm-up, never duplicated;
* **no lookahead**: appending future candles never changes earlier signals; identical input gives
  identical output; a serialized state resumes identically.

The engine tests (`test_backtest_engine.py`) additionally verify next-candle execution, that no fill
happens when the next candle is missing, fees, slippage, sizing, rejections and deterministic replay.

## 5. Adding a strategy

1. Create `strategies/<name>.py` with a pydantic `StrategyParams` subclass (defaults, bounds,
   cross-field validators) and a `Strategy` subclass implementing `reset`, `warmup_bars`,
   `on_candle`, `to_state` and `load_state`, plus `info` (rules, risks, constraints, chart series).
2. Register it in `strategies/registry.py` and run `python -m algolab.cli seed` (idempotent).
3. Regenerate the frontend API types (`npm run generate:api-types`). The UI builds the parameter
   form, its validation and the chart overlays from the API's strategy definition, so these need no
   frontend changes.

The engine depends only on the `Strategy` interface; no engine changes are needed.
