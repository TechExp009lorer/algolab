# Accounting conventions

Every amount in AlgoLab is **virtual money**. These conventions apply identically to historical
backtests and live paper sessions (both use `engine/portfolio.py` and `engine/execution.py`).

## 1. Numbers

| Kind | Representation | Rounding |
|---|---|---|
| Cash, notional, fees, P&L | Python `Decimal` (40 significant digits), DB `NUMERIC(30,10)`, API: decimal **strings** | quantized to 8 decimals, banker's rounding (`ROUND_HALF_EVEN`) so errors do not accumulate in one direction |
| Fill prices | `Decimal` | **adverse** to the trader, on the instrument's price increment (0.01 USD): buys round **up**, sells round **down** |
| Quantities | `Decimal` | always rounded **down** to the quantity increment (1e-8 for BTC/ETH, whole shares for equities), so an order can never spend more cash or sell more units than available |
| Indicators, chart series, Sharpe | `float64` | not money; never used for balances |

Provider JSON is parsed directly into `Decimal`, so prices never pass through binary floating point.
Percentages are quantized to 4 decimals; division by zero yields `null` instead of a number.

## 2. Execution costs

For a market order with reference price `P` (backtest: next candle open; live: ask for buys / bid
for sells of the first fresh quote after the signal):

```
slippage_rate = slippage_bps / 10 000          fee_rate = fee_bps / 10 000
buy  price = ceil_to_tick (P · (1 + slippage_rate))
sell price = floor_to_tick(P · (1 − slippage_rate))      (never below one tick)
notional   = round8(quantity · price)
fee        = round8(notional · fee_rate)
slippage cost (reported) = |price − P| · quantity          (includes the adverse tick rounding)
```

Defaults: **10 bps fee** and **5 bps slippage** (both configurable per simulation, 0–500 bps).

**Sizing (BUY):** `budget = round8(cash · allocation_pct / 100)`, then the largest quantity on the
increment grid such that `notional + fee ≤ budget` (`max_buy_quantity`; it steps down one increment
if rounding pushes the total a hair over). **SELL** always sells the whole position.

**Rejections** (recorded with the reason, no balance change): budget cannot buy the minimum quantity
including fees; notional below the instrument minimum ($1); selling more than the position
(overselling prevented); no position; invalid reference price.

## 3. Average-cost position accounting

```
on BUY  (q units, notional N, fee F):   cash −= N + F
                                         quantity += q
                                         cost_basis += N + F                   (buy fees are capitalized)
on SELL (q of Q units, notional N, fee F):
                                         removed_cost = cost_basis · q / Q      (all of it when q = Q)
                                         realized_pnl += N − F − removed_cost   (net of all trading costs)
                                         cash += N − F
                                         quantity −= q;  cost_basis −= removed_cost
mark to market at price M:               market_value  = quantity · M
                                         unrealized_pnl = market_value − cost_basis
                                         equity         = cash + market_value
```

* Average entry price shown in the UI = `cost_basis / quantity` (therefore includes the buy fee).
* Unrealized P&L does **not** deduct hypothetical exit fees or slippage.
* Because buy fees sit in the cost basis and sell fees reduce proceeds, the identity

  **`equity − starting_cash = realized_pnl + unrealized_pnl`**

  holds exactly; the test-suite asserts it after every fill (`test_portfolio_execution.py`).

A **round trip** (`completed_trades`) is one entry and the exit that closes it. Its net P&L equals the
realized P&L of the exit (entry fee included through the cost basis); its return % is
`net_pnl / (entry notional + entry fee) · 100`; `bars_held` = index of the exit candle − index of the
entry candle.

## 4. Ledger

Every account (`virtual_accounts`) has kind `main` (one per user, funds paper sessions), `backtest`
(one per run, isolated historical capital) or `paper` (one per session). Every cash movement is a
`virtual_cash_transactions` row with the resulting balance:

| Type | When |
|---|---|
| `initial_deposit` | main account opened (default $100,000, `DEFAULT_VIRTUAL_BALANCE`) or backtest capital |
| `allocation_out` / `allocation_in` | paper session created: main → session |
| `buy` / `sell` / `fee` | fills (notional and fee are separate entries) |
| `release_out` / `release_in` | session stopped and flat: session → main |
| `reset_adjustment` | the user reset the main balance (Settings) |

`cash_balance >= 0` is a database `CHECK` constraint, so a bug can never create negative cash. The
main balance can be reset only when no paper session still holds capital (all stopped and released).

### Portfolio totals

`portfolio value = main cash + Σ (session cash + position market value)` over sessions still holding
capital. `net P&L = portfolio value − starting balance = realized + unrealized` for the current epoch
(since the account was created or last reset). Backtests are isolated and reported separately.

## 5. End-of-data and benchmark rules (backtests)

* An order created at the close of the **last** candle has no next candle to fill on: it is marked
  `expired`, never filled at an earlier or invented price.
* A position still open at the end is reported explicitly (quantity, average cost, last close,
  unrealized P&L) and included in ending equity; it is **not** silently closed.
* **Buy-and-hold benchmark**: buys at the first window candle's open with the same slippage, fee and
  sizing rules as the strategy (100 % of capital), then is valued at each close (no exit costs).
