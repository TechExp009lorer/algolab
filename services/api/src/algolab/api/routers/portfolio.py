from __future__ import annotations

from datetime import date
from typing import Any, Literal

from fastapi import APIRouter, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from algolab.api.deps import CurrentUser, DbSession, RegistryDep
from algolab.api.presenters import backtest_summary
from algolab.api.routers.paper import _summary as session_summary
from algolab.api.schemas.common import ERROR_RESPONSES, PageOut, page_out, unix
from algolab.api.schemas.portfolio import (
    AllocationOut,
    BacktestStatsOut,
    DashboardOut,
    LedgerEntryOut,
    PortfolioPositionOut,
    PortfolioSummaryOut,
    TimePointOut,
    TradeHistoryOut,
)
from algolab.domain.decimal_utils import pct
from algolab.domain.intervals import utcnow
from algolab.models import EquitySnapshot, User
from algolab.services import accounts
from algolab.services import portfolio as svc
from algolab.services.backtests import CsvExport, csv_lines
from algolab.services.common import downsample_indices

router = APIRouter(tags=["portfolio"], responses=ERROR_RESPONSES)

EXPORT_MAX_ROWS = 100_000


def _summary_out(db: Session, user: User) -> PortfolioSummaryOut:
    s = svc.portfolio_summary(db, user)
    total = s.total_value
    return PortfolioSummaryOut(
        total_value=s.total_value,
        available_cash=s.available_cash,
        reserved_in_sessions=s.reserved_in_sessions,
        starting_balance=s.starting_balance,
        epoch_started_at=s.epoch_started_at,
        net_pnl=s.net_pnl,
        return_pct=s.return_pct,
        realized_pnl=s.realized_pnl,
        unrealized_pnl=s.unrealized_pnl,
        fees_paid=s.fees_paid,
        active_sessions=s.active_sessions,
        open_positions=s.open_positions,
        completed_trades=s.completed_trades,
        winning_trades=s.winning_trades,
        win_rate_pct=s.win_rate_pct,
        allocation=[
            AllocationOut(label=a.label, kind=a.kind, value=a.value, pct=pct(a.value, total)) for a in s.allocation
        ],
        as_of=utcnow(),
    )


def _equity_curve(db: Session, user: User, max_points: int = 500) -> list[TimePointOut]:
    main = accounts.get_main_account(db, user.id)
    rows = db.execute(
        select(EquitySnapshot.ts, EquitySnapshot.equity)
        .where(
            EquitySnapshot.account_id == main.id,
            EquitySnapshot.ts >= main.epoch_started_at.replace(second=0, microsecond=0),
        )
        .order_by(EquitySnapshot.ts)
    ).all()
    values = [float(r[1]) for r in rows]
    return [TimePointOut(time=unix(rows[i][0]), value=values[i]) for i in downsample_indices(values, max_points)]


@router.get("/portfolio/summary", response_model=PortfolioSummaryOut, summary="Virtual portfolio totals and P&L")
def summary(db: DbSession, user: CurrentUser) -> PortfolioSummaryOut:
    return _summary_out(db, user)


@router.get(
    "/portfolio/positions", response_model=list[PortfolioPositionOut], summary="Open positions in live sessions"
)
def positions(db: DbSession, user: CurrentUser) -> list[PortfolioPositionOut]:
    return [
        PortfolioPositionOut(**{k: getattr(p, k) for k in PortfolioPositionOut.model_fields})
        for p in svc.open_positions(db, user)
    ]


@router.get("/portfolio/equity", response_model=list[TimePointOut], summary="Total portfolio value over time")
def equity(
    db: DbSession, user: CurrentUser, max_points: int = Query(default=500, ge=20, le=5000)
) -> list[TimePointOut]:
    return _equity_curve(db, user, max_points)


@router.get(
    "/portfolio/ledger", response_model=PageOut[LedgerEntryOut], summary="Virtual cash ledger (main + sessions)"
)
def ledger(
    db: DbSession,
    user: CurrentUser,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    scope: Literal["all", "main", "sessions"] = "all",
    type: str | None = Query(default=None, max_length=24),
) -> dict[str, object]:
    result = svc.ledger_page(db, user, page=page, page_size=page_size, scope=scope, type_filter=type)
    items = [
        LedgerEntryOut(
            id=txn.id,
            ts=txn.ts,
            type=txn.type,
            amount=txn.amount,
            balance_after=txn.balance_after,
            description=txn.description,
            account_kind=account.kind,
            account_label="Main virtual account" if session is None else session.name,
            session_id=session.id if session is not None else None,
        )
        for txn, account, session in result.items
    ]
    return page_out(result, items)


def _filters(
    q: str | None,
    side: str | None,
    instrument: str | None,
    strategy_id: str | None,
    kind: str | None,
    start_date: date | None,
    end_date: date | None,
    sort: str,
    order: str,
) -> svc.TradeFilters:
    return svc.TradeFilters(
        q=q,
        side=side,
        instrument=instrument,
        strategy_id=strategy_id,
        kind=kind,
        start_date=start_date,
        end_date=end_date,
        sort=sort,
        order=order,
    )


def _trade_out(row: Any) -> TradeHistoryOut:
    fill, description, symbol, kind, strategy_id, name, sim_id = row
    return TradeHistoryOut(
        fill_id=fill.id,
        filled_at=fill.filled_at,
        side=fill.side,
        quantity=fill.quantity,
        price=fill.price,
        notional=fill.notional,
        fee=fill.fee,
        slippage_cost=fill.slippage_cost,
        realized_pnl=fill.realized_pnl,
        price_source=fill.price_source,
        instrument=symbol,
        strategy_id=strategy_id or "",
        strategy_name=svc.strategy_name(strategy_id),
        simulation_kind=kind,
        simulation_id=sim_id,
        simulation_name=name or "",
        signal=description,
    )


TradeSort = Literal["filled_at", "price", "quantity", "notional", "fee", "realized_pnl", "instrument"]


@router.get("/trades", response_model=PageOut[TradeHistoryOut], summary="Executed trades across all simulations")
def trades(
    db: DbSession,
    user: CurrentUser,
    q: str | None = Query(default=None, max_length=100),
    side: Literal["buy", "sell"] | None = None,
    instrument: str | None = Query(default=None, max_length=32),
    strategy_id: str | None = Query(default=None, max_length=64),
    kind: Literal["backtest", "paper"] | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    sort: TradeSort = "filled_at",
    order: Literal["asc", "desc"] = "desc",
    page: int = Query(default=1, ge=1, le=100_000),
    page_size: int = Query(default=25, ge=1, le=200),
) -> dict[str, object]:
    f = _filters(q, side, instrument, strategy_id, kind, start_date, end_date, sort, order)
    result = svc.trade_history_page(db, user, f, page, page_size)
    return page_out(result, [_trade_out(r) for r in result.items])


@router.get(
    "/trades/export.csv",
    summary="Download the (filtered) trade history as CSV",
    response_class=StreamingResponse,
    responses={200: {"content": {"text/csv": {}}}},
)
def export_trades(
    db: DbSession,
    user: CurrentUser,
    q: str | None = Query(default=None, max_length=100),
    side: Literal["buy", "sell"] | None = None,
    instrument: str | None = Query(default=None, max_length=32),
    strategy_id: str | None = Query(default=None, max_length=64),
    kind: Literal["backtest", "paper"] | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    sort: TradeSort = "filled_at",
    order: Literal["asc", "desc"] = "desc",
) -> StreamingResponse:
    f = _filters(q, side, instrument, strategy_id, kind, start_date, end_date, sort, order)
    rows = [_trade_out(r) for r in db.execute(svc.trade_history_query(user, f).limit(EXPORT_MAX_ROWS))]
    header = [
        "filled_at_utc",
        "simulation_kind",
        "simulation_name",
        "instrument",
        "strategy",
        "side",
        "quantity",
        "price",
        "notional",
        "fee",
        "slippage_cost",
        "realized_pnl",
        "price_source",
        "signal",
    ]
    data = CsvExport(
        header,
        [
            (
                t.filled_at.isoformat(),
                t.simulation_kind,
                t.simulation_name,
                t.instrument,
                t.strategy_name,
                t.side,
                t.quantity,
                t.price,
                t.notional,
                t.fee,
                t.slippage_cost,
                t.realized_pnl,
                t.price_source,
                t.signal,
            )
            for t in rows
        ],
    )
    return StreamingResponse(
        csv_lines(data),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="algolab-trade-history.csv"'},
    )


@router.get("/dashboard", response_model=DashboardOut, summary="Dashboard: portfolio, equity curve, recent activity")
def dashboard(db: DbSession, user: CurrentUser, registry: RegistryDep) -> DashboardOut:
    stats = svc.backtest_stats(db, user)
    return DashboardOut(
        portfolio=_summary_out(db, user),
        equity_curve=_equity_curve(db, user),
        backtests=BacktestStatsOut(**stats),
        recent_backtests=[backtest_summary(r) for r in svc.recent_backtests(db, user)],
        recent_sessions=[session_summary(db, s, registry) for s in svc.recent_sessions(db, user)],
    )
