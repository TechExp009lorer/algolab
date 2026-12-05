# Performance metrics

Computed by `services/api/src/algolab/engine/metrics.py` from the persisted fills, round trips and
equity snapshots of a simulation (never from signals). Monetary values are `Decimal`; statistics
that need floating point (Sharpe) use NumPy `float64`. When a value is mathematically undefined it is
returned as `null` with a **status** explaining why, instead of a misleading number.

The equity curve has one point per candle **inside the backtest window**, marked to market at the
candle's close (`equity = cash + quantity · close`). Live sessions record a point at start, at each
processed candle's close and at each fill.

| Metric | Definition |
|---|---|
| Starting capital | Virtual cash at the start |
| Ending equity | Last equity point (cash + open position at the last close) |
| Net P&L | `ending equity − starting capital` (= realized + unrealized, see [ACCOUNTING.md](ACCOUNTING.md)) |
| Return % | `net P&L / starting capital · 100` |
| Realized P&L | Σ realized P&L of sells (net of all fees, average cost) |
| Unrealized P&L | Open position at the last close − its cost basis (no hypothetical exit costs) |
| Total fees / slippage | Σ over fills (slippage = adverse distance from the reference price × quantity) |
| Orders | total, filled, rejected, expired, cancelled |
| Fills | number of executions |
| Closed trades | completed round trips (entry + exit) |
| Win rate % | `winning trades / closed trades · 100` — a win has net P&L > 0, a loss < 0, exactly 0 is *breakeven* (counted in the denominator, not as a win); `null` with no closed trades |
| Gross profit / gross loss | Σ net P&L of winning / losing trades |
| Profit factor | `gross profit / |gross loss|`; status `no_losing_trades` (and `null`) when there are wins but no losses, `no_closed_trades` without trades, `undefined` when all trades break even |
| Average win / average loss | `gross profit / wins`, `gross loss / losses` |
| Largest win / loss | max / min trade net P&L |
| Average trade return % | mean of round-trip returns (`net P&L / (entry notional + entry fee)`) |
| Average bars held | mean candles between entry and exit fills |
| Max drawdown % / amount | largest peak-to-trough decline of the equity curve: `max over t of (peak_t − equity_t) / peak_t · 100`, where `peak_t` is the running maximum **including the starting capital** (an immediate loss counts); peak and trough timestamps are reported |
| Exposure % | share of window candles with an open position at the close |
| Sharpe ratio | see below |
| Buy-and-hold return %, P&L, max drawdown | benchmark that buys at the first window candle's open with the same slippage, fee and sizing, valued at each close |
| Excess return % | `strategy return % − buy-and-hold return %` (percentage points) |

## Sharpe ratio

```
r_t   = equity_t / equity_{t−1} − 1           per-candle simple returns (equity_0 = starting capital)
rf_p  = (1 + RISK_FREE_RATE_ANNUAL)^(1 / N) − 1
sharpe = mean(r − rf_p) / std(r − rf_p, ddof = 1) · √N
```

* **Annualization factor `N` (periods per year)** depends on the asset class and interval:
  * crypto trades 24/7/365: `N = 365 · 86 400 / interval_seconds` → 1d: 365, 6h: 1 460, 1h: 8 760,
    15m: 35 040, 5m: 105 120, 1m: 525 600;
  * US equities: 252 trading days; intraday bars assume the 6.5 h regular session →
    1d: 252, 1h: 1 638, 15m: 6 552, 5m: 19 656, 1m: 98 280.
* **Risk-free rate** defaults to **0 %** (`RISK_FREE_RATE_ANNUAL=0`); set e.g. `0.04` for 4 %. The
  rate and `N` used are stored with every result and shown in the UI.
* Status `insufficient_data` (value `null`) with fewer than **30** returns or non-positive equity;
  `zero_volatility` when the excess returns have no variance (e.g. no trades).
* Intraday equity bars only exist during the regular session, so the overnight move is folded into the
  return of each session's first bar; `N` counts bars, not hours (a standard simplification).

## Verification

`services/api/tests/unit/test_metrics.py` checks drawdown against hand-computed values (including an
immediate loss from the starting capital and the drawdown series), the annualization factors, and the
Sharpe ratio against the formula above plus its `insufficient_data` / `zero_volatility` statuses.
`test_backtest_engine.py` checks win rate, profit factor (value and `no_losing_trades` status),
drawdown and P&L of complete backtests against hand-computed fills.
