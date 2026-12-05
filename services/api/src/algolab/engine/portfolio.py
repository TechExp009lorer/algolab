"""Single-instrument virtual portfolio with average-cost accounting.

Accounting convention (see docs/ACCOUNTING.md):

* ``cost_basis`` is the total cost of the open position *including buy fees*.
* On a sale of ``q`` of ``Q`` units, the cost removed is ``cost_basis * q / Q`` (average cost); when
  the whole position is sold, the full remaining cost basis is removed, so rounding never leaves
  residue.
* realized P&L of a sale = proceeds - sell fee - removed cost basis (i.e. net of all trading costs).
* unrealized P&L = quantity * mark price - cost_basis (hypothetical exit costs are *not* deducted).

These definitions make the identity ``equity - starting_cash == realized_pnl + unrealized_pnl`` hold
exactly, which the test-suite asserts after every fill.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from algolab.domain.decimal_utils import ZERO, money


class AccountingError(Exception):
    pass


class InsufficientFundsError(AccountingError):
    pass


class OversellError(AccountingError):
    pass


@dataclass(slots=True)
class Portfolio:
    starting_cash: Decimal
    cash: Decimal
    quantity: Decimal = ZERO
    cost_basis: Decimal = ZERO
    realized_pnl: Decimal = ZERO
    fees_paid: Decimal = ZERO

    @classmethod
    def with_cash(cls, cash: Decimal) -> Portfolio:
        if cash < 0:
            raise ValueError("starting cash cannot be negative")
        cash = money(cash)
        return cls(starting_cash=cash, cash=cash)

    # -- mutations -------------------------------------------------------------------------------
    def buy(self, quantity: Decimal, notional: Decimal, fee: Decimal) -> None:
        if quantity <= 0:
            raise AccountingError("buy quantity must be positive")
        if notional < 0 or fee < 0:
            raise AccountingError("notional and fee must be non-negative")
        total = notional + fee
        if total > self.cash:
            raise InsufficientFundsError(f"cost {total} exceeds available cash {self.cash}")
        self.cash -= total
        self.quantity += quantity
        self.cost_basis += total
        self.fees_paid += fee

    def sell(self, quantity: Decimal, notional: Decimal, fee: Decimal) -> Decimal:
        """Reduce the position and return the realized P&L of this sale (net of costs)."""
        if quantity <= 0:
            raise AccountingError("sell quantity must be positive")
        if quantity > self.quantity:
            raise OversellError(f"cannot sell {quantity}; position is {self.quantity}")
        if notional < 0 or fee < 0:
            raise AccountingError("notional and fee must be non-negative")
        if quantity == self.quantity:
            removed_cost = self.cost_basis
        else:
            removed_cost = money(self.cost_basis * quantity / self.quantity)
        proceeds = notional - fee
        realized = proceeds - removed_cost
        self.cash += proceeds
        self.quantity -= quantity
        self.cost_basis -= removed_cost
        self.realized_pnl += realized
        self.fees_paid += fee
        return realized

    # -- valuation -------------------------------------------------------------------------------
    @property
    def is_flat(self) -> bool:
        return self.quantity == 0

    @property
    def average_cost(self) -> Decimal | None:
        if self.quantity == 0:
            return None
        return (self.cost_basis / self.quantity).quantize(Decimal("0.0000000001"))

    def market_value(self, price: Decimal) -> Decimal:
        return money(self.quantity * price)

    def equity(self, price: Decimal) -> Decimal:
        return self.cash + self.market_value(price)

    def unrealized_pnl(self, price: Decimal) -> Decimal:
        if self.quantity == 0:
            return ZERO
        return self.market_value(price) - self.cost_basis
