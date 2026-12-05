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
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from algolab.db.base import Base, TimestampMixin, enum_check
from algolab.domain.enums import DataStatus, RunStatus, SessionStatus
from algolab.domain.intervals import Interval
from algolab.models.market import Instrument, MarketDataset


class StrategyDefinition(TimestampMixin, Base):
    __tablename__ = "strategies"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    version: Mapped[str] = mapped_column(String(16))
    description: Mapped[str] = mapped_column(Text)
    parameter_schema: Mapped[dict[str, Any]]
    default_params: Mapped[dict[str, Any]]
    is_active: Mapped[bool] = mapped_column(default=True, server_default=text("true"))


class SimulationRun(TimestampMixin, Base):
    """A historical backtest with every input needed to reproduce it."""

    __tablename__ = "simulation_runs"
    __table_args__ = (
        CheckConstraint(enum_check("status", RunStatus), name="status_valid"),
        CheckConstraint(enum_check("interval", Interval), name="interval_valid"),
        CheckConstraint("end_at > start_at", name="window_valid"),
        CheckConstraint("starting_capital > 0", name="capital_positive"),
        CheckConstraint("allocation_pct > 0 AND allocation_pct <= 100", name="allocation_range"),
        CheckConstraint("fee_bps >= 0 AND slippage_bps >= 0", name="costs_non_negative"),
        Index("ix_simulation_runs_user_created", "user_id", "created_at"),
        Index("ix_simulation_runs_status", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(16), default=RunStatus.QUEUED.value)
    strategy_id: Mapped[str] = mapped_column(ForeignKey("strategies.id"))
    strategy_version: Mapped[str] = mapped_column(String(16))
    instrument_id: Mapped[int] = mapped_column(ForeignKey("instruments.id"))
    source_id: Mapped[str] = mapped_column(ForeignKey("market_data_sources.id"))
    dataset_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("market_datasets.id"))
    interval: Mapped[str] = mapped_column(String(8))
    start_at: Mapped[datetime]
    end_at: Mapped[datetime]
    starting_capital: Mapped[Decimal]
    allocation_pct: Mapped[Decimal]
    fee_bps: Mapped[Decimal]
    slippage_bps: Mapped[Decimal]
    risk_free_rate: Mapped[Decimal] = mapped_column(default=Decimal("0"))
    engine_version: Mapped[str] = mapped_column(String(16))
    data_fingerprint: Mapped[str | None] = mapped_column(String(64))
    candles_used: Mapped[int | None]
    warmup_candles: Mapped[int | None]
    window_candles: Mapped[int | None]
    data_quality: Mapped[dict[str, Any] | None]
    celery_task_id: Mapped[str | None] = mapped_column(String(64))
    progress_message: Mapped[str | None] = mapped_column(String(200))
    error_message: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime | None]
    completed_at: Mapped[datetime | None]

    instrument: Mapped[Instrument] = relationship()
    dataset: Mapped[MarketDataset | None] = relationship()
    strategy: Mapped[StrategyDefinition] = relationship()
    parameters: Mapped[list[SimulationParameter]] = relationship(
        back_populates="simulation_run", cascade="all, delete-orphan", order_by="SimulationParameter.name"
    )
    metrics: Mapped[SimulationMetrics | None] = relationship(
        back_populates="simulation_run", uselist=False, cascade="all, delete-orphan"
    )


class PaperTradingSession(TimestampMixin, Base):
    """A live forward-testing session driven by incoming market data and virtual money."""

    __tablename__ = "paper_trading_sessions"
    __table_args__ = (
        CheckConstraint(enum_check("status", SessionStatus), name="status_valid"),
        CheckConstraint(enum_check("data_status", DataStatus), name="data_status_valid"),
        CheckConstraint(enum_check("interval", Interval), name="interval_valid"),
        CheckConstraint("starting_capital > 0", name="capital_positive"),
        CheckConstraint("allocation_pct > 0 AND allocation_pct <= 100", name="allocation_range"),
        CheckConstraint("fee_bps >= 0 AND slippage_bps >= 0", name="costs_non_negative"),
        Index("ix_paper_trading_sessions_user_created", "user_id", "created_at"),
        Index("ix_paper_trading_sessions_status", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(16), default=SessionStatus.CREATED.value)
    strategy_id: Mapped[str] = mapped_column(ForeignKey("strategies.id"))
    strategy_version: Mapped[str] = mapped_column(String(16))
    instrument_id: Mapped[int] = mapped_column(ForeignKey("instruments.id"))
    source_id: Mapped[str] = mapped_column(ForeignKey("market_data_sources.id"))
    dataset_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("market_datasets.id", ondelete="SET NULL"))
    interval: Mapped[str] = mapped_column(String(8))
    starting_capital: Mapped[Decimal]
    allocation_pct: Mapped[Decimal]
    fee_bps: Mapped[Decimal]
    slippage_bps: Mapped[Decimal]
    max_quote_age_seconds: Mapped[int]
    warmup_candles: Mapped[int | None]
    warmup_start_ts: Mapped[datetime | None]
    last_processed_candle_ts: Mapped[datetime | None]
    last_candle_received_at: Mapped[datetime | None]
    last_quote_at: Mapped[datetime | None]
    last_quote_price: Mapped[Decimal | None]
    last_tick_at: Mapped[datetime | None]
    data_status: Mapped[str] = mapped_column(String(20), default=DataStatus.UNKNOWN.value)
    data_status_detail: Mapped[str | None] = mapped_column(String(300))
    strategy_state: Mapped[dict[str, Any] | None]
    error_message: Mapped[str | None] = mapped_column(Text)
    consecutive_errors: Mapped[int] = mapped_column(default=0, server_default="0")
    capital_released_at: Mapped[datetime | None]
    started_at: Mapped[datetime | None]
    paused_at: Mapped[datetime | None]
    resumed_at: Mapped[datetime | None]
    stopped_at: Mapped[datetime | None]

    instrument: Mapped[Instrument] = relationship()
    strategy: Mapped[StrategyDefinition] = relationship()
    parameters: Mapped[list[SimulationParameter]] = relationship(
        back_populates="paper_session", cascade="all, delete-orphan", order_by="SimulationParameter.name"
    )


class SimulationParameter(Base):
    """Strategy parameter values used by a backtest or paper session (one row per parameter)."""

    __tablename__ = "simulation_parameters"
    __table_args__ = (
        CheckConstraint("(simulation_run_id IS NULL) <> (paper_session_id IS NULL)", name="exactly_one_owner"),
        UniqueConstraint("simulation_run_id", "name", name="uq_simulation_parameters_run_name"),
        UniqueConstraint("paper_session_id", "name", name="uq_simulation_parameters_session_name"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    simulation_run_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("simulation_runs.id", ondelete="CASCADE"))
    paper_session_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("paper_trading_sessions.id", ondelete="CASCADE")
    )
    name: Mapped[str] = mapped_column(String(64))
    value: Mapped[Decimal]

    simulation_run: Mapped[SimulationRun | None] = relationship(back_populates="parameters")
    paper_session: Mapped[PaperTradingSession | None] = relationship(back_populates="parameters")


class SimulationMetrics(Base):
    """Performance statistics of a completed backtest (computed by the engine, never by the UI)."""

    __tablename__ = "simulation_metrics"

    simulation_run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("simulation_runs.id", ondelete="CASCADE"), primary_key=True
    )
    starting_capital: Mapped[Decimal]
    ending_equity: Mapped[Decimal]
    net_pnl: Mapped[Decimal]
    return_pct: Mapped[Decimal | None]
    realized_pnl: Mapped[Decimal]
    unrealized_pnl: Mapped[Decimal]
    total_fees: Mapped[Decimal]
    total_slippage: Mapped[Decimal]
    orders_total: Mapped[int]
    orders_filled: Mapped[int]
    orders_rejected: Mapped[int]
    orders_expired: Mapped[int]
    orders_cancelled: Mapped[int]
    fills_total: Mapped[int]
    closed_trades: Mapped[int]
    winning_trades: Mapped[int]
    losing_trades: Mapped[int]
    breakeven_trades: Mapped[int]
    win_rate_pct: Mapped[Decimal | None]
    gross_profit: Mapped[Decimal]
    gross_loss: Mapped[Decimal]
    profit_factor: Mapped[Decimal | None]
    profit_factor_status: Mapped[str] = mapped_column(String(24))
    avg_win: Mapped[Decimal | None]
    avg_loss: Mapped[Decimal | None]
    largest_win: Mapped[Decimal | None]
    largest_loss: Mapped[Decimal | None]
    avg_trade_return_pct: Mapped[Decimal | None]
    avg_bars_held: Mapped[Decimal | None]
    max_drawdown_pct: Mapped[Decimal]
    max_drawdown_amount: Mapped[Decimal]
    max_drawdown_peak_at: Mapped[datetime | None]
    max_drawdown_trough_at: Mapped[datetime | None]
    sharpe_ratio: Mapped[Decimal | None]
    sharpe_status: Mapped[str] = mapped_column(String(24))
    sharpe_periods_per_year: Mapped[Decimal]
    risk_free_rate_annual: Mapped[Decimal]
    return_periods: Mapped[int]
    exposure_pct: Mapped[Decimal | None]
    open_position: Mapped[bool]
    benchmark_status: Mapped[str] = mapped_column(String(24))
    benchmark_entry_price: Mapped[Decimal | None]
    benchmark_quantity: Mapped[Decimal | None]
    benchmark_ending_equity: Mapped[Decimal | None]
    benchmark_net_pnl: Mapped[Decimal | None]
    benchmark_return_pct: Mapped[Decimal | None]
    benchmark_max_drawdown_pct: Mapped[Decimal | None]
    excess_return_pct: Mapped[Decimal | None]
    window_candles: Mapped[int]
    warmup_candles: Mapped[int]
    computed_at: Mapped[datetime] = mapped_column(server_default=text("now()"))

    simulation_run: Mapped[SimulationRun] = relationship(back_populates="metrics")
