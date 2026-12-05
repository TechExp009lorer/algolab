"""Virtual accounts and the trading ledger (orders, fills, cash movements, positions, trades,
equity snapshots and events). Every backtest and paper session owns exactly one virtual account;
each user also has one *main* account that funds paper sessions."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ForeignKey,
    Identity,
    Index,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from algolab.db.base import Base, CreatedAtMixin, TimestampMixin, enum_check
from algolab.domain.enums import (
    AccountKind,
    CashTransactionType,
    EventSeverity,
    OrderReason,
    OrderSide,
    OrderStatus,
    PriceSource,
)
from algolab.models.market import Instrument


class VirtualAccount(TimestampMixin, Base):
    __tablename__ = "virtual_accounts"
    __table_args__ = (
        CheckConstraint(enum_check("kind", AccountKind), name="kind_valid"),
        CheckConstraint(
            "(kind = 'main' AND simulation_run_id IS NULL AND paper_session_id IS NULL)"
            " OR (kind = 'backtest' AND simulation_run_id IS NOT NULL AND paper_session_id IS NULL)"
            " OR (kind = 'paper' AND paper_session_id IS NOT NULL AND simulation_run_id IS NULL)",
            name="kind_owner",
        ),
        CheckConstraint("cash_balance >= 0", name="cash_non_negative"),
        CheckConstraint("starting_balance >= 0", name="starting_non_negative"),
        Index("uq_virtual_accounts_main_per_user", "user_id", unique=True, postgresql_where=text("kind = 'main'")),
        Index("ix_virtual_accounts_user_id", "user_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(16))
    simulation_run_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("simulation_runs.id", ondelete="CASCADE"), unique=True
    )
    paper_session_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("paper_trading_sessions.id", ondelete="CASCADE"), unique=True
    )
    currency: Mapped[str] = mapped_column(String(8), default="USD", server_default="USD")
    starting_balance: Mapped[Decimal]
    cash_balance: Mapped[Decimal]
    realized_pnl: Mapped[Decimal] = mapped_column(default=Decimal("0"), server_default="0")
    fees_paid: Mapped[Decimal] = mapped_column(default=Decimal("0"), server_default="0")
    epoch_started_at: Mapped[datetime] = mapped_column(server_default=text("now()"))


class VirtualCashTransaction(CreatedAtMixin, Base):
    __tablename__ = "virtual_cash_transactions"
    __table_args__ = (
        CheckConstraint(enum_check("type", CashTransactionType), name="type_valid"),
        CheckConstraint("balance_after >= 0", name="balance_non_negative"),
        Index("ix_virtual_cash_transactions_account_ts", "account_id", "ts", "id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("virtual_accounts.id", ondelete="CASCADE"))
    ts: Mapped[datetime]
    type: Mapped[str] = mapped_column(String(24))
    amount: Mapped[Decimal]
    balance_after: Mapped[Decimal]
    fill_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("simulated_fills.id", ondelete="CASCADE"))
    related_account_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("virtual_accounts.id", ondelete="SET NULL"))
    description: Mapped[str] = mapped_column(String(255))


class VirtualPosition(Base):
    __tablename__ = "virtual_positions"
    __table_args__ = (
        UniqueConstraint("account_id", "instrument_id", name="uq_virtual_positions_account_instrument"),
        CheckConstraint("quantity >= 0", name="quantity_non_negative"),
        CheckConstraint("cost_basis >= 0", name="cost_basis_non_negative"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("virtual_accounts.id", ondelete="CASCADE"))
    instrument_id: Mapped[int] = mapped_column(ForeignKey("instruments.id"))
    quantity: Mapped[Decimal]
    cost_basis: Mapped[Decimal]
    realized_pnl: Mapped[Decimal] = mapped_column(default=Decimal("0"))
    last_price: Mapped[Decimal | None]
    last_price_at: Mapped[datetime | None]
    opened_at: Mapped[datetime | None]
    updated_at: Mapped[datetime] = mapped_column(server_default=text("now()"), onupdate=text("now()"))

    instrument: Mapped[Instrument] = relationship()


class SimulatedOrder(TimestampMixin, Base):
    __tablename__ = "simulated_orders"
    __table_args__ = (
        CheckConstraint(enum_check("side", OrderSide), name="side_valid"),
        CheckConstraint(enum_check("status", OrderStatus), name="status_valid"),
        CheckConstraint(enum_check("reason", OrderReason), name="reason_valid"),
        CheckConstraint("order_type = 'market'", name="market_only"),
        CheckConstraint(
            "(side = 'buy' AND requested_notional IS NOT NULL) OR (side = 'sell' AND requested_quantity IS NOT NULL)",
            name="request_matches_side",
        ),
        UniqueConstraint("account_id", "seq", name="uq_simulated_orders_account_seq"),
        Index("ix_simulated_orders_account_decision", "account_id", "decision_at"),
        # At most one working order per account: enforces the single-entry execution policy.
        Index(
            "uq_simulated_orders_one_pending",
            "account_id",
            unique=True,
            postgresql_where=text("status = 'pending'"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("virtual_accounts.id", ondelete="CASCADE"))
    instrument_id: Mapped[int] = mapped_column(ForeignKey("instruments.id"))
    seq: Mapped[int]
    side: Mapped[str] = mapped_column(String(4))
    order_type: Mapped[str] = mapped_column(String(16), default="market", server_default="market")
    reason: Mapped[str] = mapped_column(String(24))
    status: Mapped[str] = mapped_column(String(16))
    decision_ts: Mapped[datetime | None]
    decision_at: Mapped[datetime]
    requested_notional: Mapped[Decimal | None]
    requested_quantity: Mapped[Decimal | None]
    description: Mapped[str] = mapped_column(String(300))
    status_reason: Mapped[str | None] = mapped_column(String(500))
    idempotency_key: Mapped[str] = mapped_column(String(160), unique=True)
    resolved_at: Mapped[datetime | None]


class SimulatedFill(CreatedAtMixin, Base):
    __tablename__ = "simulated_fills"
    __table_args__ = (
        CheckConstraint(enum_check("side", OrderSide), name="side_valid"),
        CheckConstraint(enum_check("price_source", PriceSource), name="price_source_valid"),
        CheckConstraint("quantity > 0 AND price > 0", name="positive_execution"),
        CheckConstraint("fee >= 0", name="fee_non_negative"),
        UniqueConstraint("account_id", "seq", name="uq_simulated_fills_account_seq"),
        Index("ix_simulated_fills_account_filled_at", "account_id", "filled_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    order_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("simulated_orders.id", ondelete="CASCADE"), unique=True
    )  # one fill per order: retries can never double-fill
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("virtual_accounts.id", ondelete="CASCADE"))
    instrument_id: Mapped[int] = mapped_column(ForeignKey("instruments.id"))
    seq: Mapped[int]
    side: Mapped[str] = mapped_column(String(4))
    quantity: Mapped[Decimal]
    price: Mapped[Decimal]
    reference_price: Mapped[Decimal]
    notional: Mapped[Decimal]
    fee: Mapped[Decimal]
    slippage_cost: Mapped[Decimal]
    realized_pnl: Mapped[Decimal | None]
    price_source: Mapped[str] = mapped_column(String(24))
    source_ts: Mapped[datetime]
    filled_at: Mapped[datetime]
    cash_after: Mapped[Decimal]
    position_after: Mapped[Decimal]


class CompletedTrade(CreatedAtMixin, Base):
    __tablename__ = "completed_trades"
    __table_args__ = (
        UniqueConstraint("account_id", "seq", name="uq_completed_trades_account_seq"),
        Index("ix_completed_trades_account_exit", "account_id", "exit_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("virtual_accounts.id", ondelete="CASCADE"))
    instrument_id: Mapped[int] = mapped_column(ForeignKey("instruments.id"))
    seq: Mapped[int]
    entry_order_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("simulated_orders.id", ondelete="SET NULL"))
    exit_order_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("simulated_orders.id", ondelete="SET NULL"))
    entry_at: Mapped[datetime]
    exit_at: Mapped[datetime]
    quantity: Mapped[Decimal]
    entry_price: Mapped[Decimal]
    exit_price: Mapped[Decimal]
    entry_notional: Mapped[Decimal]
    exit_notional: Mapped[Decimal]
    fees: Mapped[Decimal]
    gross_pnl: Mapped[Decimal]
    net_pnl: Mapped[Decimal]
    return_pct: Mapped[Decimal]
    bars_held: Mapped[int | None]


class EquitySnapshot(Base):
    __tablename__ = "equity_snapshots"
    __table_args__ = (UniqueConstraint("account_id", "ts", name="uq_equity_snapshots_account_ts"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("virtual_accounts.id", ondelete="CASCADE"))
    ts: Mapped[datetime]
    cash: Mapped[Decimal]
    position_quantity: Mapped[Decimal]
    position_value: Mapped[Decimal]
    equity: Mapped[Decimal]
    mark_price: Mapped[Decimal | None]
    benchmark_equity: Mapped[Decimal | None]
    drawdown_pct: Mapped[Decimal | None]


class SimulationEvent(CreatedAtMixin, Base):
    __tablename__ = "simulation_events"
    __table_args__ = (
        CheckConstraint(enum_check("severity", EventSeverity), name="severity_valid"),
        Index("ix_simulation_events_account_id_id", "account_id", "id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("virtual_accounts.id", ondelete="CASCADE"))
    ts: Mapped[datetime | None]
    type: Mapped[str] = mapped_column(String(40))
    severity: Mapped[str] = mapped_column(String(10), default="info")
    message: Mapped[str] = mapped_column(String(500))
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, server_default=text("'{}'::jsonb"))
