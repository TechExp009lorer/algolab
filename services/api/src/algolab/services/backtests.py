"""Backtest application service: create, execute (background), persist, query, export, compare."""

from __future__ import annotations

import csv
import io
import json
import logging
import uuid
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

from celery.exceptions import SoftTimeLimitExceeded
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import Select, delete, func, insert, or_, select
from sqlalchemy.orm import Session, selectinload

from algolab import DISCLAIMER, ENGINE_VERSION
from algolab.config import Settings, get_settings
from algolab.db.session import session_scope
from algolab.domain.enums import (
    AccountKind,
    AssetClass,
    CashTransactionType,
    EventType,
    OrderSide,
    RunStatus,
)
from algolab.domain.intervals import Interval, utcnow
from algolab.domain.models import Candle
from algolab.engine.backtest import BacktestCancelled, BacktestConfig, BacktestInputError, BacktestResult, run_backtest
from algolab.marketdata.registry import CSV_SOURCE_ID, ProviderRegistry, get_registry
from algolab.models import (
    CompletedTrade,
    EquitySnapshot,
    Instrument,
    MarketDataset,
    SimulatedFill,
    SimulatedOrder,
    SimulationEvent,
    SimulationMetrics,
    SimulationParameter,
    SimulationRun,
    StrategyDefinition,
    User,
    VirtualAccount,
    VirtualCashTransaction,
    VirtualPosition,
)
from algolab.services import market_data as md
from algolab.services.common import Page, downsample_indices, paginate, params_from_rows
from algolab.services.errors import AppError, ConflictError, NotFoundError, ValidationFailedError
from algolab.strategies import StrategyParamsError, create_strategy, get_strategy_class
from algolab.strategies.base import Strategy

logger = logging.getLogger(__name__)

MIN_START_DATE = date(2010, 1, 1)
MAX_RANGE_DAYS = 366 * 15


class BacktestCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, max_length=120)
    strategy_id: str = Field(max_length=64)
    params: dict[str, float | int] = Field(default_factory=dict)
    instrument: str = Field(max_length=32)
    source: str = Field(max_length=32)
    dataset_id: uuid.UUID | None = None
    interval: Interval
    start_date: date
    end_date: date
    starting_capital: Decimal = Field(default=Decimal("10000"), ge=Decimal("100"), le=Decimal("100000000"))
    allocation_pct: Decimal = Field(default=Decimal("100"), gt=Decimal("0"), le=Decimal("100"))
    fee_bps: Decimal = Field(default=Decimal("10"), ge=Decimal("0"), le=Decimal("500"))
    slippage_bps: Decimal = Field(default=Decimal("5"), ge=Decimal("0"), le=Decimal("500"))

    @field_validator("starting_capital", "allocation_pct", "fee_bps", "slippage_bps")
    @classmethod
    def _limit_precision(cls, value: Decimal) -> Decimal:
        exponent = value.as_tuple().exponent  # str only for NaN/Infinity, which pydantic rejects earlier
        if not isinstance(exponent, int) or exponent < -4:
            raise ValueError("at most 4 decimal places are allowed")
        return value

    @model_validator(mode="after")
    def _dates(self) -> BacktestCreate:
        if self.end_date < self.start_date:
            raise ValueError("end_date must be on or after start_date")
        if self.start_date < MIN_START_DATE:
            raise ValueError(f"start_date must be on or after {MIN_START_DATE.isoformat()}")
        if self.end_date > datetime.now(tz=UTC).date():
            raise ValueError("end_date cannot be in the future")
        if (self.end_date - self.start_date).days > MAX_RANGE_DAYS:
            raise ValueError("the date range is too long (maximum 15 years)")
        return self


def window_bounds(start_date: date, end_date: date) -> tuple[datetime, datetime]:
    """Inclusive dates -> [start 00:00 UTC, day after end 00:00 UTC)."""
    start = datetime(start_date.year, start_date.month, start_date.day, tzinfo=UTC)
    end = datetime(end_date.year, end_date.month, end_date.day, tzinfo=UTC) + timedelta(days=1)
    return start, end


def estimate_candles(interval: Interval, asset_class: AssetClass, start: datetime, end: datetime) -> int:
    seconds = (end - start).total_seconds()
    if asset_class is AssetClass.CRYPTO:
        return int(seconds // interval.seconds)
    days = seconds / 86400
    if interval is Interval.D1:
        return int(days * 5 / 7)
    bars_per_day = max(1.0, 6.5 * 3600 / interval.seconds)
    return int(days * 5 / 7 * bars_per_day)


# ------------------------------------------------------------------------------------------------
# create / execute
# ------------------------------------------------------------------------------------------------


def build_strategy(strategy_id: str, params: dict[str, Any]) -> Strategy:
    try:
        return create_strategy(strategy_id, params)
    except StrategyParamsError as exc:
        raise ValidationFailedError(str(exc), details={"params": exc.errors}) from exc
    except KeyError as exc:
        raise ValidationFailedError(f"Unknown strategy '{strategy_id}'") from exc


def create_backtest(
    db: Session, user: User, req: BacktestCreate, registry: ProviderRegistry, settings: Settings
) -> SimulationRun:
    strategy = build_strategy(req.strategy_id, req.params)
    definition = db.get(StrategyDefinition, req.strategy_id)
    if definition is None or not definition.is_active:
        raise ValidationFailedError(f"Strategy '{req.strategy_id}' is not available")
    instrument = md.get_instrument(db, req.instrument)
    asset_class = AssetClass(instrument.asset_class)
    start, end = window_bounds(req.start_date, req.end_date)
    dataset = md.resolve_dataset(
        db,
        user=user,
        source_id=req.source,
        instrument=instrument,
        interval=req.interval,
        registry=registry,
        dataset_id=req.dataset_id,
    )
    estimate = estimate_candles(req.interval, asset_class, start, end)
    if estimate > settings.backtest_max_candles:
        raise ValidationFailedError(
            f"This range would contain about {estimate:,} {req.interval.value} candles; the maximum is "
            f"{settings.backtest_max_candles:,}. Choose a shorter range or a larger interval."
        )
    strategy_cls = get_strategy_class(req.strategy_id)
    run = SimulationRun(
        user_id=user.id,
        name=(req.name or f"{strategy_cls.name} · {instrument.symbol} · {req.interval.value}")[:120],
        status=RunStatus.QUEUED.value,
        strategy_id=req.strategy_id,
        strategy_version=strategy_cls.version,
        instrument_id=instrument.id,
        source_id=req.source,
        dataset_id=dataset.id,
        interval=req.interval.value,
        start_at=start,
        end_at=end,
        starting_capital=req.starting_capital,
        allocation_pct=req.allocation_pct,
        fee_bps=req.fee_bps,
        slippage_bps=req.slippage_bps,
        risk_free_rate=settings.risk_free_rate_annual,
        engine_version=ENGINE_VERSION,
        progress_message="Queued",
    )
    run.parameters = [
        SimulationParameter(name=name, value=Decimal(str(value)))
        for name, value in strategy.params.model_dump().items()
    ]
    db.add(run)
    db.flush()
    return run


def _is_cancelled(run_id: uuid.UUID) -> bool:
    with session_scope() as db:
        status = db.scalar(select(SimulationRun.status).where(SimulationRun.id == run_id))
    return status == RunStatus.CANCELLED.value


def mark_finished(run_id: uuid.UUID, status: RunStatus, message: str | None) -> None:
    with session_scope() as db:
        run = db.execute(select(SimulationRun).where(SimulationRun.id == run_id).with_for_update()).scalar_one_or_none()
        if run is None:
            return
        if run.status == RunStatus.CANCELLED.value and status is not RunStatus.CANCELLED:
            return  # user cancellation wins
        run.status = status.value
        run.error_message = message
        run.progress_message = {"failed": "Failed", "cancelled": "Cancelled"}.get(status.value, run.progress_message)
        run.completed_at = utcnow()


def execute_backtest(
    run_id: uuid.UUID,
    *,
    registry: ProviderRegistry | None = None,
    settings: Settings | None = None,
    cancel_check: Callable[[], bool] | None = None,
) -> str:
    """Run a queued backtest end-to-end. Idempotent: a run that is no longer queued is skipped."""
    registry = registry or get_registry()
    settings = settings or get_settings()
    with session_scope() as db:
        run = db.execute(select(SimulationRun).where(SimulationRun.id == run_id).with_for_update()).scalar_one_or_none()
        if run is None:
            logger.warning("backtest not found", extra={"run_id": str(run_id)})
            return "missing"
        if run.status != RunStatus.QUEUED.value:
            logger.info("backtest already processed", extra={"run_id": str(run_id), "status": run.status})
            return run.status
        run.status = RunStatus.RUNNING.value
        run.started_at = utcnow()
        run.progress_message = "Loading market data"

    try:
        # 1) market data (committed separately so fetched candles stay cached even if the run fails)
        with session_scope() as db:
            run = db.get_one(SimulationRun, run_id, options=[selectinload(SimulationRun.parameters)])
            strategy = build_strategy(run.strategy_id, params_from_rows(run.parameters))
            instrument = db.get_one(Instrument, run.instrument_id)
            if run.dataset_id is None:
                raise ValidationFailedError("The dataset used by this backtest no longer exists")
            dataset = db.get_one(MarketDataset, run.dataset_id)
            loaded = md.load_simulation_candles(
                db,
                dataset=dataset,
                instrument=instrument,
                interval=Interval(run.interval),
                window_start=run.start_at,
                window_end=run.end_at,
                warmup_bars=strategy.history_bars,
                registry=registry,
                max_candles=settings.backtest_max_candles,
            )
            run.progress_message = f"Simulating {len(loaded.window):,} candles"
            spec = md.instrument_spec(instrument)
            config = BacktestConfig(
                starting_capital=run.starting_capital,
                allocation_pct=run.allocation_pct,
                fee_bps=run.fee_bps,
                slippage_bps=run.slippage_bps,
                interval=Interval(run.interval),
                risk_free_rate_annual=run.risk_free_rate,
            )
            window_start, window_end = run.start_at, run.end_at

        # 2) simulation (pure, no DB)
        result = run_backtest(
            candles=loaded.all,
            window_start=window_start,
            window_end=window_end,
            strategy=strategy,
            instrument=spec,
            config=config,
            cancel_check=cancel_check or (lambda: _is_cancelled(run_id)),
        )

        # 3) persistence (single transaction; aborted if the user cancelled meanwhile)
        with session_scope() as db:
            run = db.execute(select(SimulationRun).where(SimulationRun.id == run_id).with_for_update()).scalar_one()
            if run.status == RunStatus.CANCELLED.value:
                return RunStatus.CANCELLED.value
            persist_backtest_result(db, run, result, loaded)
        return RunStatus.COMPLETED.value
    except BacktestCancelled:
        mark_finished(run_id, RunStatus.CANCELLED, "Cancelled by user")
        return RunStatus.CANCELLED.value
    except SoftTimeLimitExceeded:
        mark_finished(
            run_id,
            RunStatus.FAILED,
            f"The backtest exceeded the time limit of {settings.backtest_timeout_seconds} seconds",
        )
        return RunStatus.FAILED.value
    except (AppError, BacktestInputError) as exc:
        message = exc.message if isinstance(exc, AppError) else str(exc)
        mark_finished(run_id, RunStatus.FAILED, message)
        logger.info("backtest failed", extra={"run_id": str(run_id), "reason": message})
        return RunStatus.FAILED.value
    except Exception:
        logger.exception("backtest crashed", extra={"run_id": str(run_id)})
        mark_finished(run_id, RunStatus.FAILED, "Internal error while running the backtest (see server logs)")
        return RunStatus.FAILED.value


def persist_backtest_result(
    db: Session, run: SimulationRun, result: BacktestResult, loaded: md.LoadedCandles
) -> VirtualAccount:
    portfolio = result.portfolio
    account = VirtualAccount(
        user_id=run.user_id,
        kind=AccountKind.BACKTEST.value,
        simulation_run_id=run.id,
        starting_balance=portfolio.starting_cash,
        cash_balance=portfolio.cash,
        realized_pnl=portfolio.realized_pnl,
        fees_paid=portfolio.fees_paid,
        epoch_started_at=result.first_window_ts,
    )
    db.add(account)
    db.flush()
    instrument_id = run.instrument_id

    order_ids = {o.seq: uuid.uuid4() for o in result.orders}
    if result.orders:
        db.execute(
            insert(SimulatedOrder),
            [
                {
                    "id": order_ids[o.seq],
                    "account_id": account.id,
                    "instrument_id": instrument_id,
                    "seq": o.seq,
                    "side": o.side.value,
                    "order_type": "market",
                    "reason": o.reason.value,
                    "status": o.status.value,
                    "decision_ts": o.decision_ts,
                    "decision_at": o.decision_at,
                    "requested_notional": o.requested_notional,
                    "requested_quantity": o.requested_quantity,
                    "description": o.description[:300],
                    "status_reason": (o.status_reason or None) and o.status_reason[:500],
                    "idempotency_key": f"bt:{run.id}:{o.seq}",
                    "resolved_at": o.resolved_at,
                }
                for o in result.orders
            ],
        )

    fill_ids = {f.seq: uuid.uuid4() for f in result.fills}
    if result.fills:
        db.execute(
            insert(SimulatedFill),
            [
                {
                    "id": fill_ids[f.seq],
                    "order_id": order_ids[f.order_seq],
                    "account_id": account.id,
                    "instrument_id": instrument_id,
                    "seq": f.seq,
                    "side": f.side.value,
                    "quantity": f.quantity,
                    "price": f.price,
                    "reference_price": f.reference_price,
                    "notional": f.notional,
                    "fee": f.fee,
                    "slippage_cost": f.slippage_cost,
                    "realized_pnl": f.realized_pnl,
                    "price_source": f.price_source.value,
                    "source_ts": f.source_ts,
                    "filled_at": f.ts,
                    "cash_after": f.cash_after,
                    "position_after": f.position_after,
                }
                for f in result.fills
            ],
        )

    # cash ledger: deposit, then one trade movement and one fee movement per fill
    balance = portfolio.starting_cash
    ledger: list[dict[str, Any]] = [
        {
            "account_id": account.id,
            "ts": result.first_window_ts,
            "type": CashTransactionType.INITIAL_DEPOSIT.value,
            "amount": balance,
            "balance_after": balance,
            "description": "Virtual starting capital for this backtest",
        }
    ]
    for f in result.fills:
        trade_amount = -f.notional if f.side is OrderSide.BUY else f.notional
        balance += trade_amount
        ledger.append(
            {
                "account_id": account.id,
                "ts": f.ts,
                "type": f.side.value,
                "amount": trade_amount,
                "balance_after": balance,
                "fill_id": fill_ids[f.seq],
                "description": f"{f.side.value.upper()} {f.quantity.normalize():f} @ {f.price:f}",
            }
        )
        if f.fee:
            balance -= f.fee
            ledger.append(
                {
                    "account_id": account.id,
                    "ts": f.ts,
                    "type": CashTransactionType.FEE.value,
                    "amount": -f.fee,
                    "balance_after": balance,
                    "fill_id": fill_ids[f.seq],
                    "description": f"Trading fee ({run.fee_bps.normalize():f} bps)",
                }
            )
    if balance != portfolio.cash:  # pragma: no cover - would indicate an accounting bug
        raise RuntimeError(f"ledger balance {balance} != portfolio cash {portfolio.cash}")
    db.execute(insert(VirtualCashTransaction), ledger)

    last = result.equity_curve[-1]
    db.add(
        VirtualPosition(
            account_id=account.id,
            instrument_id=instrument_id,
            quantity=portfolio.quantity,
            cost_basis=portfolio.cost_basis,
            realized_pnl=portfolio.realized_pnl,
            last_price=last.mark_price,
            last_price_at=last.ts,
            opened_at=result.open_position.entry_ts if result.open_position else None,
        )
    )

    if result.trades:
        db.execute(
            insert(CompletedTrade),
            [
                {
                    "account_id": account.id,
                    "instrument_id": instrument_id,
                    "seq": t.seq,
                    "entry_order_id": order_ids[t.entry_order_seq],
                    "exit_order_id": order_ids[t.exit_order_seq],
                    "entry_at": t.entry_ts,
                    "exit_at": t.exit_ts,
                    "quantity": t.quantity,
                    "entry_price": t.entry_price,
                    "exit_price": t.exit_price,
                    "entry_notional": t.entry_notional,
                    "exit_notional": t.exit_notional,
                    "fees": t.fees,
                    "gross_pnl": t.gross_pnl,
                    "net_pnl": t.net_pnl,
                    "return_pct": t.return_pct,
                    "bars_held": t.bars_held,
                }
                for t in result.trades
            ],
        )

    snapshots = [
        {
            "account_id": account.id,
            "ts": p.ts,
            "cash": p.cash,
            "position_quantity": p.position_quantity,
            "position_value": p.position_value,
            "equity": p.equity,
            "mark_price": p.mark_price,
            "benchmark_equity": p.benchmark_equity,
            "drawdown_pct": p.drawdown_pct,
        }
        for p in result.equity_curve
    ]
    for i in range(0, len(snapshots), 5000):
        db.execute(insert(EquitySnapshot), snapshots[i : i + 5000])

    if result.events:
        db.execute(
            insert(SimulationEvent),
            [
                {
                    "account_id": account.id,
                    "ts": e.ts,
                    "type": e.type.value,
                    "severity": e.severity.value,
                    "message": e.message[:500],
                    "payload": _json_safe(e.payload),
                }
                for e in result.events
            ],
        )

    m = result.metrics
    b = m.benchmark
    db.add(
        SimulationMetrics(
            simulation_run_id=run.id,
            starting_capital=m.starting_capital,
            ending_equity=m.ending_equity,
            net_pnl=m.net_pnl,
            return_pct=m.return_pct,
            realized_pnl=m.realized_pnl,
            unrealized_pnl=m.unrealized_pnl,
            total_fees=m.total_fees,
            total_slippage=m.total_slippage,
            orders_total=m.orders_total,
            orders_filled=m.orders_filled,
            orders_rejected=m.orders_rejected,
            orders_expired=m.orders_expired,
            orders_cancelled=m.orders_cancelled,
            fills_total=m.fills_total,
            closed_trades=m.closed_trades,
            winning_trades=m.winning_trades,
            losing_trades=m.losing_trades,
            breakeven_trades=m.breakeven_trades,
            win_rate_pct=m.win_rate_pct,
            gross_profit=m.gross_profit,
            gross_loss=m.gross_loss,
            profit_factor=m.profit_factor,
            profit_factor_status=m.profit_factor_status,
            avg_win=m.avg_win,
            avg_loss=m.avg_loss,
            largest_win=m.largest_win,
            largest_loss=m.largest_loss,
            avg_trade_return_pct=m.avg_trade_return_pct,
            avg_bars_held=m.avg_bars_held,
            max_drawdown_pct=m.max_drawdown_pct,
            max_drawdown_amount=m.max_drawdown_amount,
            max_drawdown_peak_at=m.max_drawdown_peak_at,
            max_drawdown_trough_at=m.max_drawdown_trough_at,
            sharpe_ratio=m.sharpe_ratio,
            sharpe_status=m.sharpe_status,
            sharpe_periods_per_year=m.sharpe_periods_per_year,
            risk_free_rate_annual=m.risk_free_rate_annual,
            return_periods=m.return_periods,
            exposure_pct=m.exposure_pct,
            open_position=m.open_position,
            benchmark_status=b.status,
            benchmark_entry_price=b.entry_price,
            benchmark_quantity=b.quantity,
            benchmark_ending_equity=b.ending_equity,
            benchmark_net_pnl=b.net_pnl,
            benchmark_return_pct=b.return_pct,
            benchmark_max_drawdown_pct=b.max_drawdown_pct,
            excess_return_pct=m.excess_return_pct,
            window_candles=m.window_candles,
            warmup_candles=m.warmup_candles,
        )
    )

    run.status = RunStatus.COMPLETED.value
    run.completed_at = utcnow()
    run.progress_message = "Completed"
    run.data_fingerprint = md.fingerprint(loaded.all)
    run.candles_used = len(loaded.all)
    run.warmup_candles = result.warmup_candles
    run.window_candles = result.window_candles
    run.data_quality = loaded.report.to_dict()
    db.flush()
    return account


def _json_safe(value: Any) -> Any:
    return json.loads(json.dumps(value, default=str))


# ------------------------------------------------------------------------------------------------
# queries
# ------------------------------------------------------------------------------------------------


def get_run(db: Session, user: User, run_id: uuid.UUID) -> SimulationRun:
    run = db.scalar(
        select(SimulationRun)
        .where(SimulationRun.id == run_id, SimulationRun.user_id == user.id)
        .options(
            selectinload(SimulationRun.parameters),
            selectinload(SimulationRun.metrics),
            selectinload(SimulationRun.instrument),
            selectinload(SimulationRun.strategy),
            selectinload(SimulationRun.dataset),
        )
    )
    if run is None:
        raise NotFoundError("Backtest not found")
    return run


def run_account(db: Session, run: SimulationRun) -> VirtualAccount | None:
    return db.scalar(select(VirtualAccount).where(VirtualAccount.simulation_run_id == run.id))


def require_account(db: Session, run: SimulationRun) -> VirtualAccount:
    account = run_account(db, run)
    if account is None:
        raise ConflictError(f"Results are not available yet (status: {run.status})")
    return account


SORTABLE_RUN_COLUMNS: dict[str, Any] = {
    "created_at": SimulationRun.created_at,
    "name": SimulationRun.name,
    "return_pct": SimulationMetrics.return_pct,
    "net_pnl": SimulationMetrics.net_pnl,
    "max_drawdown_pct": SimulationMetrics.max_drawdown_pct,
    "win_rate_pct": SimulationMetrics.win_rate_pct,
}


def list_runs(
    db: Session,
    user: User,
    *,
    page: int,
    page_size: int,
    status: str | None = None,
    strategy_id: str | None = None,
    symbol: str | None = None,
    q: str | None = None,
    sort: str = "created_at",
    order: str = "desc",
) -> Page[SimulationRun]:
    stmt: Select[Any] = (
        select(SimulationRun)
        .outerjoin(SimulationMetrics, SimulationMetrics.simulation_run_id == SimulationRun.id)
        .join(Instrument, Instrument.id == SimulationRun.instrument_id)
        .where(SimulationRun.user_id == user.id)
        .options(selectinload(SimulationRun.metrics), selectinload(SimulationRun.instrument))
    )
    if status:
        stmt = stmt.where(SimulationRun.status == status)
    if strategy_id:
        stmt = stmt.where(SimulationRun.strategy_id == strategy_id)
    if symbol:
        stmt = stmt.where(Instrument.symbol == symbol)
    if q:
        like = f"%{q.strip()[:100]}%"
        stmt = stmt.where(or_(SimulationRun.name.ilike(like), Instrument.symbol.ilike(like)))
    column = SORTABLE_RUN_COLUMNS.get(sort, SimulationRun.created_at)
    ordering = column.desc().nulls_last() if order == "desc" else column.asc().nulls_last()
    stmt = stmt.order_by(ordering, SimulationRun.created_at.desc())
    return paginate(db, stmt, page, page_size)


def orders_page(db: Session, account: VirtualAccount, page: int, page_size: int) -> Page[SimulatedOrder]:
    stmt = select(SimulatedOrder).where(SimulatedOrder.account_id == account.id).order_by(SimulatedOrder.seq)
    return paginate(db, stmt, page, page_size)


def fills_page(db: Session, account: VirtualAccount, page: int, page_size: int) -> Page[SimulatedFill]:
    stmt = select(SimulatedFill).where(SimulatedFill.account_id == account.id).order_by(SimulatedFill.seq)
    return paginate(db, stmt, page, page_size)


def trades_page(
    db: Session, account: VirtualAccount, page: int, page_size: int, sort: str = "seq", order: str = "asc"
) -> Page[CompletedTrade]:
    columns: dict[str, Any] = {
        "seq": CompletedTrade.seq,
        "entry_at": CompletedTrade.entry_at,
        "exit_at": CompletedTrade.exit_at,
        "net_pnl": CompletedTrade.net_pnl,
        "return_pct": CompletedTrade.return_pct,
    }
    column = columns.get(sort, CompletedTrade.seq)
    stmt = (
        select(CompletedTrade)
        .where(CompletedTrade.account_id == account.id)
        .order_by(column.desc() if order == "desc" else column.asc(), CompletedTrade.seq)
    )
    return paginate(db, stmt, page, page_size)


def events_page(
    db: Session, account: VirtualAccount, page: int, page_size: int, types: Sequence[str] | None = None
) -> Page[SimulationEvent]:
    stmt = select(SimulationEvent).where(SimulationEvent.account_id == account.id)
    if types:
        stmt = stmt.where(SimulationEvent.type.in_(list(types)))
    stmt = stmt.order_by(SimulationEvent.id)
    return paginate(db, stmt, page, page_size)


@dataclass(frozen=True, slots=True)
class EquityPointOut:
    ts: datetime
    equity: Decimal
    cash: Decimal
    position_value: Decimal
    benchmark_equity: Decimal | None
    drawdown_pct: Decimal | None
    mark_price: Decimal | None


def equity_points(
    db: Session, account: VirtualAccount, max_points: int | None = 2000
) -> tuple[list[EquityPointOut], int]:
    rows = db.scalars(
        select(EquitySnapshot).where(EquitySnapshot.account_id == account.id).order_by(EquitySnapshot.ts)
    ).all()
    total = len(rows)
    indices = downsample_indices([float(r.equity) for r in rows], max_points) if max_points else range(total)
    return (
        [
            EquityPointOut(
                ts=rows[i].ts,
                equity=rows[i].equity,
                cash=rows[i].cash,
                position_value=rows[i].position_value,
                benchmark_equity=rows[i].benchmark_equity,
                drawdown_pct=rows[i].drawdown_pct,
                mark_price=rows[i].mark_price,
            )
            for i in indices
        ],
        total,
    )


def strategy_series(strategy: Strategy, candles: Sequence[Candle]) -> dict[str, list[tuple[datetime, float]]]:
    """Indicator values per candle, produced by the same strategy code that made the decisions."""
    strategy.reset()
    series: dict[str, list[tuple[datetime, float]]] = {}
    for candle in candles:
        step = strategy.on_candle(candle)
        for key, value in step.indicators.items():
            if value is not None:
                series.setdefault(key, []).append((candle.ts, value))
    return series


def chart_data(db: Session, run: SimulationRun) -> dict[str, Any]:
    account = require_account(db, run)
    if run.dataset_id is None:
        raise ConflictError("The market data used by this backtest has been deleted")
    strategy = build_strategy(run.strategy_id, params_from_rows(run.parameters))
    window = md.read_candles(db, run.dataset_id, run.start_at, run.end_at)
    warmup = md.read_candles_before(db, run.dataset_id, run.start_at, strategy.history_bars)
    used = [*warmup, *window]
    data_changed = run.data_fingerprint is not None and md.fingerprint(used) != run.data_fingerprint
    series = strategy_series(strategy, used)
    window_start = run.start_at
    fills = db.scalars(
        select(SimulatedFill).where(SimulatedFill.account_id == account.id).order_by(SimulatedFill.seq)
    ).all()
    signals = db.scalars(
        select(SimulationEvent)
        .where(SimulationEvent.account_id == account.id, SimulationEvent.type == EventType.SIGNAL.value)
        .order_by(SimulationEvent.id)
    ).all()
    cls = get_strategy_class(run.strategy_id)
    return {
        "candles": window,
        "indicators": {key: [(ts, v) for ts, v in values if ts >= window_start] for key, values in series.items()},
        "indicator_specs": cls.info.series,
        "fills": fills,
        "signals": signals,
        "data_changed": data_changed,
        "strategy_id": run.strategy_id,
        "params": params_from_rows(run.parameters),
    }


def cancel_run(db: Session, user: User, run_id: uuid.UUID) -> SimulationRun:
    run = get_run(db, user, run_id)
    if run.status not in (RunStatus.QUEUED.value, RunStatus.RUNNING.value):
        raise ConflictError(f"Backtest cannot be cancelled in status '{run.status}'")
    run.status = RunStatus.CANCELLED.value
    run.error_message = "Cancelled by user"
    run.progress_message = "Cancelled"
    run.completed_at = utcnow()
    return run


def delete_run(db: Session, user: User, run_id: uuid.UUID) -> None:
    run = get_run(db, user, run_id)
    if run.status in (RunStatus.QUEUED.value, RunStatus.RUNNING.value):
        raise ConflictError("Cancel the backtest before deleting it")
    db.execute(delete(SimulationRun).where(SimulationRun.id == run.id))


# ------------------------------------------------------------------------------------------------
# exports
# ------------------------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class CsvExport:
    """Rows are loaded inside the request's DB session; streaming only formats text, so no database
    connection or server-side cursor is held while the client downloads (exports are bounded by
    ``BACKTEST_MAX_CANDLES``)."""

    header: Sequence[str]
    rows: list[Sequence[Any]]


def csv_lines(export: CsvExport) -> Iterator[str]:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(export.header)
    yield buf.getvalue()
    for row in export.rows:
        buf.seek(0)
        buf.truncate()
        writer.writerow(["" if v is None else (format(v, "f") if isinstance(v, Decimal) else v) for v in row])
        yield buf.getvalue()


def export_trades_csv(db: Session, run: SimulationRun) -> CsvExport:
    account = require_account(db, run)
    symbol = run.instrument.symbol
    stmt = (
        select(SimulatedFill, SimulatedOrder)
        .join(SimulatedOrder, SimulatedOrder.id == SimulatedFill.order_id)
        .where(SimulatedFill.account_id == account.id)
        .order_by(SimulatedFill.seq)
    )
    header = [
        "fill_seq",
        "order_seq",
        "filled_at_utc",
        "instrument",
        "strategy",
        "side",
        "quantity",
        "fill_price",
        "reference_price",
        "price_source",
        "notional",
        "fee",
        "slippage_cost",
        "realized_pnl",
        "cash_after",
        "position_after",
        "signal",
        "order_decision_at_utc",
    ]
    rows: list[Sequence[Any]] = [
        (
            fill.seq,
            order.seq,
            fill.filled_at.isoformat(),
            symbol,
            run.strategy_id,
            fill.side,
            fill.quantity,
            fill.price,
            fill.reference_price,
            fill.price_source,
            fill.notional,
            fill.fee,
            fill.slippage_cost,
            fill.realized_pnl,
            fill.cash_after,
            fill.position_after,
            order.description,
            order.decision_at.isoformat(),
        )
        for fill, order in db.execute(stmt)
    ]
    return CsvExport(header, rows)


def export_round_trips_csv(db: Session, run: SimulationRun) -> CsvExport:
    account = require_account(db, run)
    stmt = select(CompletedTrade).where(CompletedTrade.account_id == account.id).order_by(CompletedTrade.seq)
    header = [
        "trade_seq",
        "entry_at_utc",
        "exit_at_utc",
        "quantity",
        "entry_price",
        "exit_price",
        "fees",
        "gross_pnl",
        "net_pnl",
        "return_pct",
        "bars_held",
    ]
    rows: list[Sequence[Any]] = [
        (
            t.seq,
            t.entry_at.isoformat(),
            t.exit_at.isoformat(),
            t.quantity,
            t.entry_price,
            t.exit_price,
            t.fees,
            t.gross_pnl,
            t.net_pnl,
            t.return_pct,
            t.bars_held,
        )
        for t in db.scalars(stmt)
    ]
    return CsvExport(header, rows)


def export_equity_csv(db: Session, run: SimulationRun) -> CsvExport:
    account = require_account(db, run)
    stmt = select(EquitySnapshot).where(EquitySnapshot.account_id == account.id).order_by(EquitySnapshot.ts)
    header = [
        "ts_utc",
        "cash",
        "position_quantity",
        "position_value",
        "equity",
        "mark_price",
        "benchmark_equity",
        "drawdown_pct",
    ]
    rows: list[Sequence[Any]] = [
        (
            s.ts.isoformat(),
            s.cash,
            s.position_quantity,
            s.position_value,
            s.equity,
            s.mark_price,
            s.benchmark_equity,
            s.drawdown_pct,
        )
        for s in db.scalars(stmt)
    ]
    return CsvExport(header, rows)


METRIC_EXPORT_FIELDS = (
    "starting_capital",
    "ending_equity",
    "net_pnl",
    "return_pct",
    "realized_pnl",
    "unrealized_pnl",
    "total_fees",
    "total_slippage",
    "orders_total",
    "orders_filled",
    "orders_rejected",
    "orders_expired",
    "orders_cancelled",
    "fills_total",
    "closed_trades",
    "winning_trades",
    "losing_trades",
    "breakeven_trades",
    "win_rate_pct",
    "gross_profit",
    "gross_loss",
    "profit_factor",
    "profit_factor_status",
    "avg_win",
    "avg_loss",
    "largest_win",
    "largest_loss",
    "avg_trade_return_pct",
    "avg_bars_held",
    "max_drawdown_pct",
    "max_drawdown_amount",
    "max_drawdown_peak_at",
    "max_drawdown_trough_at",
    "sharpe_ratio",
    "sharpe_status",
    "sharpe_periods_per_year",
    "risk_free_rate_annual",
    "return_periods",
    "exposure_pct",
    "open_position",
    "benchmark_status",
    "benchmark_entry_price",
    "benchmark_quantity",
    "benchmark_ending_equity",
    "benchmark_net_pnl",
    "benchmark_return_pct",
    "benchmark_max_drawdown_pct",
    "excess_return_pct",
    "window_candles",
    "warmup_candles",
)


def export_metrics_csv(db: Session, run: SimulationRun) -> CsvExport:
    if run.metrics is None:
        raise ConflictError(f"Metrics are not available (status: {run.status})")
    rows: list[Sequence[Any]] = []
    for name in METRIC_EXPORT_FIELDS:
        value = getattr(run.metrics, name)
        rows.append((name, value.isoformat() if isinstance(value, datetime) else value))
    return CsvExport(["metric", "value"], rows)


def summary_document(db: Session, run: SimulationRun) -> dict[str, Any]:
    if run.metrics is None:
        raise ConflictError(f"Metrics are not available (status: {run.status})")
    dataset = run.dataset
    metrics = {
        name: (
            v.isoformat() if isinstance(v, datetime) else (format(v.normalize(), "f") if isinstance(v, Decimal) else v)
        )
        for name in METRIC_EXPORT_FIELDS
        for v in [getattr(run.metrics, name)]
    }
    return {
        "disclaimer": DISCLAIMER,
        "backtest": {
            "id": str(run.id),
            "name": run.name,
            "status": run.status,
            "created_at": run.created_at.isoformat(),
            "completed_at": run.completed_at.isoformat() if run.completed_at else None,
            "engine_version": run.engine_version,
        },
        "settings": {
            "strategy_id": run.strategy_id,
            "strategy_version": run.strategy_version,
            "params": params_from_rows(run.parameters),
            "instrument": run.instrument.symbol,
            "interval": run.interval,
            "window_start_utc": run.start_at.isoformat(),
            "window_end_utc_exclusive": run.end_at.isoformat(),
            "starting_capital": format(run.starting_capital, "f"),
            "allocation_pct": format(run.allocation_pct, "f"),
            "fee_bps": format(run.fee_bps, "f"),
            "slippage_bps": format(run.slippage_bps, "f"),
            "risk_free_rate_annual": format(run.risk_free_rate, "f"),
            "execution_model": "signal on completed candle close; market order fills at the next candle open "
            "with adverse slippage and fees; long-only, single entry, no leverage",
        },
        "market_data": {
            "source": run.source_id,
            "dataset_id": str(run.dataset_id) if run.dataset_id else None,
            "dataset_label": dataset.label if dataset else None,
            "dataset_kind": dataset.kind if dataset else None,
            "dataset_version": dataset.version if dataset else None,
            "fingerprint_sha256": run.data_fingerprint,
            "candles_used": run.candles_used,
            "warmup_candles": run.warmup_candles,
            "window_candles": run.window_candles,
            "quality": run.data_quality,
            "is_synthetic_demo_data": run.source_id == "demo",
        },
        "metrics": metrics,
    }


# ------------------------------------------------------------------------------------------------
# comparison
# ------------------------------------------------------------------------------------------------


def compare_runs(db: Session, user: User, run_ids: Sequence[uuid.UUID], max_points: int = 400) -> list[dict[str, Any]]:
    if not 2 <= len(run_ids) <= 6:
        raise ValidationFailedError("Select between 2 and 6 backtests to compare")
    out: list[dict[str, Any]] = []
    for rid in run_ids:
        run = get_run(db, user, rid)
        if run.status != RunStatus.COMPLETED.value or run.metrics is None:
            raise ConflictError(f"Backtest '{run.name}' has not completed")
        account = require_account(db, run)
        points, _ = equity_points(db, account, max_points)
        start = run.starting_capital
        out.append(
            {
                "run": run,
                "curve": [
                    (
                        p.ts,
                        (p.equity / start - 1) * 100,
                        ((p.benchmark_equity / start - 1) * 100) if p.benchmark_equity else None,
                    )
                    for p in points
                ],
            }
        )
    return out


def count_runs(db: Session, user: User) -> dict[str, int]:
    rows = db.execute(
        select(SimulationRun.status, func.count())
        .where(SimulationRun.user_id == user.id)
        .group_by(SimulationRun.status)
    ).all()
    return {status: int(count) for status, count in rows}


__all__ = [
    "CSV_SOURCE_ID",
    "BacktestCreate",
    "cancel_run",
    "chart_data",
    "compare_runs",
    "create_backtest",
    "execute_backtest",
]
