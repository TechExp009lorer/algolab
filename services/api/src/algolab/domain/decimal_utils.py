"""Decimal helpers for monetary and quantity arithmetic.

Conventions (documented in docs/ACCOUNTING.md):
* Monetary amounts (cash, notional, fees, P&L) are quantized to 8 decimal places with banker's
  rounding (ROUND_HALF_EVEN) so that rounding errors do not accumulate in one direction.
* Fill prices are rounded *adversely* to the instrument's price increment (buys up, sells down).
* Quantities are always rounded *down* to the instrument's quantity increment so an order can never
  spend more cash, or sell more units, than are available.
"""

from __future__ import annotations

import decimal
from decimal import ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_EVEN, Decimal, getcontext

# 28 significant digits (the default) is plenty for 10^12 dollars at 10^-10 precision, but we raise it
# to keep intermediate products (quantity x price x rate) exact. Decimal contexts are thread-local, so
# the template used for new threads (DefaultContext) is changed too; this module is imported from
# ``algolab/__init__.py`` so it runs before any worker/threadpool threads exist.
DECIMAL_PRECISION = 40
decimal.DefaultContext.prec = DECIMAL_PRECISION
getcontext().prec = DECIMAL_PRECISION

MONEY_QUANT = Decimal("0.00000001")
RATE_QUANT = Decimal("0.0000000001")
ZERO = Decimal("0")
ONE = Decimal("1")
HUNDRED = Decimal("100")
BPS = Decimal("10000")


def to_decimal(value: object) -> Decimal:
    """Convert numbers/strings to Decimal without going through binary floating point surprises."""
    if isinstance(value, Decimal):
        return value
    if isinstance(value, bool):
        raise TypeError("bool is not a valid numeric value")
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, float):
        # repr() gives the shortest string that round-trips, e.g. 0.1 -> "0.1" (not 0.1000000000000000055)
        return Decimal(repr(value))
    if isinstance(value, str):
        return Decimal(value.strip())
    raise TypeError(f"cannot convert {type(value).__name__} to Decimal")


def money(value: Decimal) -> Decimal:
    return value.quantize(MONEY_QUANT, rounding=ROUND_HALF_EVEN)


def floor_to_increment(value: Decimal, increment: Decimal) -> Decimal:
    if increment <= 0:
        raise ValueError("increment must be positive")
    units = (value / increment).to_integral_value(rounding=ROUND_FLOOR)
    return (units * increment).quantize(increment)


def ceil_to_increment(value: Decimal, increment: Decimal) -> Decimal:
    if increment <= 0:
        raise ValueError("increment must be positive")
    units = (value / increment).to_integral_value(rounding=ROUND_CEILING)
    return (units * increment).quantize(increment)


def bps_to_rate(bps: Decimal) -> Decimal:
    return bps / BPS


def pct(numerator: Decimal, denominator: Decimal) -> Decimal | None:
    """Percentage helper that refuses to divide by zero (returns None instead)."""
    if denominator == 0:
        return None
    return (numerator / denominator * HUNDRED).quantize(Decimal("0.0001"), rounding=ROUND_HALF_EVEN)
