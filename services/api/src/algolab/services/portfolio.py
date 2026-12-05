"""Virtual portfolio read models: summary, positions, ledger, trade history and dashboard.

Portfolio = the user's *main* virtual account plus every paper-trading session that still holds
capital. Backtests use isolated historical capital and are reported separately.

``net P&L = total value - starting balance`` and, because all money moves between the main account
and sessions through the ledger, ``net P&L = realized + unrealized`` for the current epoch (since the
account was created or last reset).
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time
from decimal import Decimal
from typing import Any

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session

from algolab.domain.decimal_utils import money, pct
from algolab.domain.enums import AccountKind, RunStatus, SessionStatus
from algolab.models import (
    CompletedTrade,
    Instrument,
    PaperTradingSession,
    SimulatedFill,
    SimulatedOrder,
    SimulationMetrics,
    SimulationRun,
    User,
    VirtualAccount,
    VirtualCashTransaction,
    VirtualPosition,
)
from algolab.services import accounts
from algolab.services.common import Page
from algolab.strategies import STRATEGIES

ACTIVE = (
    SessionStatus.CREATED.value,
    SessionStatus.INITIALIZING.value,
    SessionStatus.RUNNING.value,
    SessionStatus.PAUSED.value,
    SessionStatus.ERROR.value,
)


@dataclass(slots=True)
class AllocationSlice:
    label: str
    kind: str  # cash | session_cash | position
    value: Decimal


@dataclass(slots=True)
class PortfolioSummary:
    total_value: Decimal
    available_cash: Decimal
    reserved_in_sessions: Decimal
    starting_balance: Decimal
    epoch_started_at: datetime
    net_pnl: Decimal
    return_pct: Decimal | None
    realized_pnl: Decimal
    unrealized_pnl: Decimal
    fees_paid: Decimal
    active_sessions: int
    open_positions: int
    completed_trades: int
    winning_trades: int
    win_rate_pct: Decimal | None
    allocation: list[AllocationSlice] = field(default_factory=list)


@dataclass(slots=True)
class PositionRow:
    session_id: uuid.UUID
    session_name: str
    session_status: str
    instrument: str
    asset_class: str
    quantity: Decimal
    average_cost: Decimal
    cost_basis: Decimal
    mark_price: Decimal | None
    mark_ts: datetime | None
    market_value: Decimal | None
    unrealized_pnl: Decimal | None
    unrealized_pct: Decimal | None
    opened_at: datetime | None
    allocation_pct: Decimal | None = None


def _epoch_sessions(
    db: Session, user: User, epoch: datetime
) -> list[tuple[PaperTradingSession, VirtualAccount, VirtualPosition | None]]:
    rows = db.execute(
        select(PaperTradingSession, VirtualAccount, VirtualPosition)
        .join(VirtualAccount, VirtualAccount.paper_session_id == PaperTradingSession.id)
        .outerjoin(VirtualPosition, VirtualPosition.account_id == VirtualAccount.id)
        .where(
            PaperTradingSession.user_id == user.id,
            or_(PaperTradingSession.created_at >= epoch, PaperTradingSession.capital_released_at.is_(None)),
        )
    ).all()
    return [(s, a, p) for s, a, p in rows]


def portfolio_summary(db: Session, user: User) -> PortfolioSummary:
    main = accounts.get_main_account(db, user.id)
    rows = _epoch_sessions(db, user, main.epoch_started_at)
    reserved = Decimal(0)
    realized = Decimal(0)
    unrealized = Decimal(0)
    fees = Decimal(0)
    session_cash = Decimal(0)
    positions: dict[str, Decimal] = {}
    open_positions = 0
    for session, account, position in rows:
        realized += account.realized_pnl
        fees += account.fees_paid
        if session.capital_released_at is not None:
            continue
        value = account.cash_balance
        session_cash += account.cash_balance
        if position is not None and position.quantity > 0 and position.last_price is not None:
            market = money(position.quantity * position.last_price)
            value += market
            unrealized += market - position.cost_basis
            positions[session.instrument.symbol] = positions.get(session.instrument.symbol, Decimal(0)) + market
            open_positions += 1
        reserved += value
    account_ids = [a.id for _, a, _ in rows]
    trades = (
        db.execute(
            select(func.count(), func.count().filter(CompletedTrade.net_pnl > 0)).where(
                CompletedTrade.account_id.in_(account_ids)
            )
        ).one()
        if account_ids
        else (0, 0)
    )
    total = main.cash_balance + reserved
    net = total - main.starting_balance
    allocation = [AllocationSlice("Unallocated cash", "cash", main.cash_balance)]
    if session_cash:
        allocation.append(AllocationSlice("Cash in sessions", "session_cash", session_cash))
    allocation.extend(AllocationSlice(symbol, "position", value) for symbol, value in sorted(positions.items()))
    active = sum(1 for s, _, _ in rows if s.status in ACTIVE)
    return PortfolioSummary(
        total_value=total,
        available_cash=main.cash_balance,
        reserved_in_sessions=reserved,
        starting_balance=main.starting_balance,
        epoch_started_at=main.epoch_started_at,
        net_pnl=net,
        return_pct=pct(net, main.starting_balance),
        realized_pnl=realized,
        unrealized_pnl=unrealized,
        fees_paid=fees,
        active_sessions=active,
        open_positions=open_positions,
        completed_trades=int(trades[0]),
        winning_trades=int(trades[1]),
        win_rate_pct=pct(Decimal(trades[1]), Decimal(trades[0])),
        allocation=allocation,
    )


def open_positions(db: Session, user: User) -> list[PositionRow]:
    rows = db.execute(
        select(PaperTradingSession, VirtualPosition)
        .join(VirtualAccount, VirtualAccount.paper_session_id == PaperTradingSession.id)
        .join(VirtualPosition, VirtualPosition.account_id == VirtualAccount.id)
        .where(PaperTradingSession.user_id == user.id, VirtualPosition.quantity > 0)
        .order_by(PaperTradingSession.created_at.desc())
    ).all()
    out: list[PositionRow] = []
    for session, position in rows:
        market = money(position.quantity * position.last_price) if position.last_price is not None else None
        unrealized = market - position.cost_basis if market is not None else None
        out.append(
            PositionRow(
                session_id=session.id,
                session_name=session.name,
                session_status=session.status,
                instrument=session.instrument.symbol,
                asset_class=session.instrument.asset_class,
                quantity=position.quantity,
                average_cost=(position.cost_basis / position.quantity).quantize(Decimal("0.0000000001")),
                cost_basis=position.cost_basis,
                mark_price=position.last_price,
                mark_ts=position.last_price_at,
                market_value=market,
                unrealized_pnl=unrealized,
                unrealized_pct=pct(unrealized, position.cost_basis) if unrealized is not None else None,
                opened_at=position.opened_at,
            )
        )
    total = sum((p.market_value or Decimal(0) for p in out), Decimal(0))
    for p in out:
        p.allocation_pct = pct(p.market_value or Decimal(0), total) if total else None
    return out


def ledger_page(
    db: Session, user: User, *, page: int, page_size: int, scope: str = "all", type_filter: str | None = None
) -> Page[Any]:
    stmt = (
        select(VirtualCashTransaction, VirtualAccount, PaperTradingSession)
        .join(VirtualAccount, VirtualAccount.id == VirtualCashTransaction.account_id)
        .outerjoin(PaperTradingSession, PaperTradingSession.id == VirtualAccount.paper_session_id)
        .where(
            VirtualAccount.user_id == user.id,
            VirtualAccount.kind.in_([AccountKind.MAIN.value, AccountKind.PAPER.value]),
        )
    )
    if scope == "main":
        stmt = stmt.where(VirtualAccount.kind == AccountKind.MAIN.value)
    elif scope == "sessions":
        stmt = stmt.where(VirtualAccount.kind == AccountKind.PAPER.value)
    if type_filter:
        stmt = stmt.where(VirtualCashTransaction.type == type_filter)
    stmt = stmt.order_by(VirtualCashTransaction.ts.desc(), VirtualCashTransaction.id.desc())
    page = max(page, 1)
    total = int(db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0)
    rows = db.execute(stmt.limit(page_size).offset((page - 1) * page_size)).all()
    return Page(items=list(rows), page=page, page_size=page_size, total=total)


# ------------------------------------------------------------------------------------------------
# trade history across all simulations
# ------------------------------------------------------------------------------------------------

TRADE_SORT = {
    "filled_at": SimulatedFill.filled_at,
    "price": SimulatedFill.price,
    "quantity": SimulatedFill.quantity,
    "notional": SimulatedFill.notional,
    "fee": SimulatedFill.fee,
    "realized_pnl": SimulatedFill.realized_pnl,
    "instrument": Instrument.symbol,
}


@dataclass(frozen=True, slots=True)
class TradeFilters:
    q: str | None = None
    side: str | None = None
    instrument: str | None = None
    strategy_id: str | None = None
    kind: str | None = None  # backtest | paper
    start_date: date | None = None
    end_date: date | None = None
    sort: str = "filled_at"
    order: str = "desc"


def trade_history_query(user: User, f: TradeFilters) -> Select[SimulatedFill, str, str, str, str, str, uuid.UUID]:
    strategy_col = func.coalesce(SimulationRun.strategy_id, PaperTradingSession.strategy_id)
    name_col = func.coalesce(SimulationRun.name, PaperTradingSession.name)
    stmt = (
        select(
            SimulatedFill,
            SimulatedOrder.description,
            Instrument.symbol,
            VirtualAccount.kind,
            strategy_col.label("strategy_id"),
            name_col.label("simulation_name"),
            func.coalesce(SimulationRun.id, PaperTradingSession.id).label("simulation_id"),
        )
        .join(SimulatedOrder, SimulatedOrder.id == SimulatedFill.order_id)
        .join(VirtualAccount, VirtualAccount.id == SimulatedFill.account_id)
        .join(Instrument, Instrument.id == SimulatedFill.instrument_id)
        .outerjoin(SimulationRun, SimulationRun.id == VirtualAccount.simulation_run_id)
        .outerjoin(PaperTradingSession, PaperTradingSession.id == VirtualAccount.paper_session_id)
        .where(VirtualAccount.user_id == user.id)
    )
    if f.q:
        like = f"%{f.q.strip()[:100]}%"
        stmt = stmt.where(
            or_(
                Instrument.symbol.ilike(like),
                name_col.ilike(like),
                strategy_col.ilike(like),
                SimulatedOrder.description.ilike(like),
            )
        )
    if f.side:
        stmt = stmt.where(SimulatedFill.side == f.side)
    if f.instrument:
        stmt = stmt.where(Instrument.symbol == f.instrument)
    if f.strategy_id:
        stmt = stmt.where(strategy_col == f.strategy_id)
    if f.kind:
        stmt = stmt.where(VirtualAccount.kind == f.kind)
    if f.start_date:
        stmt = stmt.where(SimulatedFill.filled_at >= datetime.combine(f.start_date, time.min, tzinfo=UTC))
    if f.end_date:
        stmt = stmt.where(SimulatedFill.filled_at < datetime.combine(f.end_date, time.max, tzinfo=UTC))
    column = TRADE_SORT.get(f.sort, SimulatedFill.filled_at)
    ordering = column.desc().nulls_last() if f.order == "desc" else column.asc().nulls_last()
    return stmt.order_by(ordering, SimulatedFill.id)


def trade_history_page(db: Session, user: User, f: TradeFilters, page: int, page_size: int) -> Page[Any]:
    stmt = trade_history_query(user, f)
    page = max(page, 1)
    total = int(db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0)
    rows = db.execute(stmt.limit(page_size).offset((page - 1) * page_size)).all()
    return Page(items=list(rows), page=page, page_size=page_size, total=total)


def strategy_name(strategy_id: str | None) -> str:
    cls = STRATEGIES.get(strategy_id or "")
    return cls.name if cls else (strategy_id or "")


# ------------------------------------------------------------------------------------------------
# dashboard
# ------------------------------------------------------------------------------------------------


def backtest_stats(db: Session, user: User) -> dict[str, Any]:
    counts = dict(
        db.execute(
            select(SimulationRun.status, func.count())
            .where(SimulationRun.user_id == user.id)
            .group_by(SimulationRun.status)
        ).all()
    )
    agg = db.execute(
        select(func.avg(SimulationMetrics.return_pct), func.max(SimulationMetrics.return_pct), func.count())
        .join(SimulationRun, SimulationRun.id == SimulationMetrics.simulation_run_id)
        .where(SimulationRun.user_id == user.id)
    ).one()
    return {
        "total": int(sum(counts.values())),
        "completed": int(counts.get(RunStatus.COMPLETED.value, 0)),
        "running": int(counts.get(RunStatus.RUNNING.value, 0) + counts.get(RunStatus.QUEUED.value, 0)),
        "failed": int(counts.get(RunStatus.FAILED.value, 0)),
        "average_return_pct": agg[0].quantize(Decimal("0.01")) if agg[0] is not None else None,
        "best_return_pct": agg[1],
    }


def recent_backtests(db: Session, user: User, limit: int = 5) -> Sequence[SimulationRun]:
    return db.scalars(
        select(SimulationRun)
        .where(SimulationRun.user_id == user.id)
        .order_by(SimulationRun.created_at.desc())
        .limit(limit)
    ).all()


def recent_sessions(db: Session, user: User, limit: int = 5) -> Sequence[PaperTradingSession]:
    return db.scalars(
        select(PaperTradingSession)
        .where(PaperTradingSession.user_id == user.id)
        .order_by(PaperTradingSession.created_at.desc())
        .limit(limit)
    ).all()
