"""Virtual account ledger operations. Every cash movement goes through :func:`post_cash`, which keeps
``cash_balance`` and the transaction log consistent and refuses to overdraw (also enforced by a CHECK
constraint in the database)."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from algolab.domain.decimal_utils import money
from algolab.domain.enums import AccountKind, CashTransactionType
from algolab.domain.intervals import utcnow
from algolab.models import EquitySnapshot, User, VirtualAccount, VirtualCashTransaction
from algolab.services.errors import ConflictError, NotFoundError


def create_main_account(db: Session, user: User, balance: Decimal, ts: datetime | None = None) -> VirtualAccount:
    ts = ts or utcnow()
    account = VirtualAccount(
        user_id=user.id,
        kind=AccountKind.MAIN.value,
        starting_balance=money(balance),
        cash_balance=Decimal("0"),
        epoch_started_at=ts,
    )
    db.add(account)
    db.flush()
    post_cash(
        db,
        account,
        ts=ts,
        type=CashTransactionType.INITIAL_DEPOSIT,
        amount=money(balance),
        description="Initial virtual balance (no real money)",
    )
    db.add(
        EquitySnapshot(
            account_id=account.id,
            ts=ts.replace(second=0, microsecond=0),
            cash=account.cash_balance,
            position_quantity=Decimal(0),
            position_value=Decimal(0),
            equity=account.cash_balance,
        )
    )
    return account


def get_main_account(db: Session, user_id: object, *, lock: bool = False) -> VirtualAccount:
    stmt = select(VirtualAccount).where(
        VirtualAccount.user_id == user_id, VirtualAccount.kind == AccountKind.MAIN.value
    )
    if lock:
        stmt = stmt.with_for_update()
    account = db.scalar(stmt)
    if account is None:
        raise NotFoundError("Virtual account not found")
    return account


def post_cash(
    db: Session,
    account: VirtualAccount,
    *,
    ts: datetime,
    type: CashTransactionType,
    amount: Decimal,
    description: str,
    fill_id: object | None = None,
    related_account_id: object | None = None,
) -> VirtualCashTransaction:
    new_balance = account.cash_balance + amount
    if new_balance < 0:
        raise ConflictError(
            f"Insufficient virtual cash: available {account.cash_balance:.2f}, required {abs(amount):.2f}"
        )
    account.cash_balance = new_balance
    txn = VirtualCashTransaction(
        account_id=account.id,
        ts=ts,
        type=type.value,
        amount=amount,
        balance_after=new_balance,
        description=description[:255],
        fill_id=fill_id,
        related_account_id=related_account_id,
    )
    db.add(txn)
    return txn


def transfer(
    db: Session,
    *,
    source: VirtualAccount,
    target: VirtualAccount,
    amount: Decimal,
    ts: datetime,
    out_type: CashTransactionType,
    in_type: CashTransactionType,
    description: str,
) -> None:
    if amount <= 0:
        return
    post_cash(db, source, ts=ts, type=out_type, amount=-amount, description=description, related_account_id=target.id)
    post_cash(db, target, ts=ts, type=in_type, amount=amount, description=description, related_account_id=source.id)
