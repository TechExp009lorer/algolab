from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid
from collections.abc import AsyncIterator
from decimal import Decimal
from typing import Any, Literal

import redis.asyncio as aioredis
from fastapi import APIRouter, BackgroundTasks, Query, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from algolab.api.deps import CurrentUser, DbSession, RegistryDep, SettingsDep
from algolab.api.presenters import candle_out, equity_out, markers_out, position_out, series_out, signals_out
from algolab.api.schemas.common import ERROR_RESPONSES, PageOut, page_out
from algolab.api.schemas.paper import (
    PaperSessionDetailOut,
    PaperSessionSummaryOut,
    SessionAccountOut,
    SessionStatsOut,
)
from algolab.api.schemas.simulation import ChartOut, EquityOut, EventOut, FillOut, OrderOut, TradeOut
from algolab.api.schemas.strategies import SeriesSpecOut
from algolab.config import Settings
from algolab.domain.decimal_utils import money, pct
from algolab.domain.enums import EventType, SessionStatus
from algolab.domain.intervals import Interval
from algolab.marketdata.base import MarketDataError
from algolab.models import (
    CompletedTrade,
    PaperTradingSession,
    SimulatedFill,
    SimulatedOrder,
    SimulationEvent,
    User,
    VirtualAccount,
    VirtualPosition,
)
from algolab.services import backtests as bt
from algolab.services import market_data as md
from algolab.services import paper as svc
from algolab.services.common import paginate, params_from_rows
from algolab.services.events_bus import publish, session_channel
from algolab.strategies import STRATEGIES, get_strategy_class

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/paper-sessions", tags=["paper trading"], responses=ERROR_RESPONSES)

CHART_MAX_CANDLES = 2000
SSE_HEARTBEAT_SECONDS = 15


# ------------------------------------------------------------------------------------------------
# presenters
# ------------------------------------------------------------------------------------------------


def _feed_notice(registry_source: str, is_synthetic: bool) -> str:
    if is_synthetic:
        return "SIMULATED FEED — synthetic prices generated from the clock for testing. Not market data."
    if registry_source == "alpaca":
        return "Alpaca Market Data: IEX real-time quotes on the Basic plan (single venue), SIP on paid plans."
    if registry_source == "coinbase":
        return "Coinbase Exchange public market data (real-time quotes; candles publish 1-3 minutes after close)."
    return ""


def _account_view(account: VirtualAccount, position: VirtualPosition | None, released: bool) -> SessionAccountOut:
    qty = position.quantity if position else Decimal(0)
    mark = position.last_price if position else None
    value = money(qty * mark) if mark is not None and qty > 0 else Decimal(0)
    unrealized = value - position.cost_basis if position and qty > 0 else Decimal(0)
    # once stopped and released, the session's cash has moved back to the main account
    equity = account.starting_balance + account.realized_pnl if released else account.cash_balance + value
    net = equity - account.starting_balance
    return SessionAccountOut(
        starting_capital=account.starting_balance,
        cash=account.cash_balance,
        position_value=value,
        equity=equity,
        realized_pnl=account.realized_pnl,
        unrealized_pnl=unrealized,
        fees_paid=account.fees_paid,
        net_pnl=net,
        return_pct=pct(net, account.starting_balance),
        capital_released=released,
        released_at=None,
    )


def _summary(db: Session, session: PaperTradingSession, registry: RegistryDep) -> PaperSessionSummaryOut:
    account = svc.session_account(db, session)
    position = db.scalar(select(VirtualPosition).where(VirtualPosition.account_id == account.id))
    view = _account_view(account, position, session.capital_released_at is not None)
    try:
        provider = registry.get(session.source_id)
        source_name, synthetic = provider.info.name, provider.info.is_synthetic
    except MarketDataError:
        source_name, synthetic = session.source_id, session.source_id == "simulated"
    cls = STRATEGIES.get(session.strategy_id)
    return PaperSessionSummaryOut(
        id=session.id,
        name=session.name,
        status=session.status,
        strategy_id=session.strategy_id,
        strategy_name=cls.name if cls else session.strategy_id,
        instrument=session.instrument.symbol,
        asset_class=session.instrument.asset_class,
        source_id=session.source_id,
        source_name=source_name,
        is_synthetic_feed=synthetic,
        interval=session.interval,
        starting_capital=session.starting_capital,
        equity=view.equity,
        net_pnl=view.net_pnl,
        return_pct=view.return_pct,
        data_status=session.data_status,
        created_at=session.created_at,
        started_at=session.started_at,
        stopped_at=session.stopped_at,
        last_tick_at=session.last_tick_at,
    )


def _detail(db: Session, session: PaperTradingSession, registry: RegistryDep) -> PaperSessionDetailOut:
    summary = _summary(db, session, registry)
    account = svc.session_account(db, session)
    position = db.scalar(select(VirtualPosition).where(VirtualPosition.account_id == account.id))
    view = _account_view(account, position, session.capital_released_at is not None)
    view.released_at = session.capital_released_at
    pending = svc.pending_order(db, account)
    trades = db.execute(
        select(func.count(), func.count().filter(CompletedTrade.net_pnl > 0)).where(
            CompletedTrade.account_id == account.id
        )
    ).one()
    stats = SessionStatsOut(
        orders_total=int(db.scalar(select(func.count()).where(SimulatedOrder.account_id == account.id)) or 0),
        fills_total=int(db.scalar(select(func.count()).where(SimulatedFill.account_id == account.id)) or 0),
        closed_trades=int(trades[0]),
        winning_trades=int(trades[1]),
        win_rate_pct=pct(Decimal(trades[1]), Decimal(trades[0])),
    )
    return PaperSessionDetailOut(
        **summary.model_dump(),
        params={k: float(v) for k, v in params_from_rows(session.parameters).items()},
        allocation_pct=session.allocation_pct,
        fee_bps=session.fee_bps,
        slippage_bps=session.slippage_bps,
        max_quote_age_seconds=session.max_quote_age_seconds,
        data_status_detail=session.data_status_detail,
        last_processed_candle_ts=session.last_processed_candle_ts,
        last_candle_received_at=session.last_candle_received_at,
        last_quote_at=session.last_quote_at,
        last_quote_price=session.last_quote_price,
        warmup_candles=session.warmup_candles,
        warmup_start_ts=session.warmup_start_ts,
        error_message=session.error_message,
        paused_at=session.paused_at,
        resumed_at=session.resumed_at,
        capital_released_at=session.capital_released_at,
        account=view,
        position=position_out(position, session.instrument.symbol) if position and position.quantity > 0 else None,
        pending_order=OrderOut.model_validate(pending) if pending else None,
        stats=stats,
        feed_notice=_feed_notice(session.source_id, summary.is_synthetic_feed),
    )


def _kick(session_id: uuid.UUID, settings: Settings, background: BackgroundTasks) -> None:
    """Process the session now instead of waiting for the next scheduled tick.

    In ``TASK_EXECUTION_MODE=inline`` (tests / development without Celery) the first tick runs
    in-process after the response; continuous ticking always requires the Celery worker and beat.
    """
    if settings.task_execution_mode == "inline":
        background.add_task(svc.process_session, session_id)
        return
    try:
        from algolab.worker.tasks import process_paper_session_task

        process_paper_session_task.apply_async(
            args=[str(session_id)], retry=True, retry_policy={"max_retries": 1, "interval_start": 0}
        )
    except Exception:
        logger.warning("could not enqueue immediate paper tick", extra={"session_id": str(session_id)})


def _notify(session: PaperTradingSession, kind: str) -> None:
    publish(session_channel(session.id), {"type": kind, "session_id": str(session.id), "status": session.status})


# ------------------------------------------------------------------------------------------------
# endpoints
# ------------------------------------------------------------------------------------------------


@router.post(
    "",
    response_model=PaperSessionDetailOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a live paper-trading session (reserves virtual capital)",
)
def create_session(
    req: svc.SessionCreate, db: DbSession, user: CurrentUser, registry: RegistryDep, settings: SettingsDep
) -> PaperSessionDetailOut:
    session = svc.create_session(db, user, req, registry, settings)
    db.flush()
    return _detail(db, svc.get_session(db, user, session.id), registry)


@router.get("", response_model=list[PaperSessionSummaryOut], summary="Your paper-trading sessions")
def list_sessions(
    db: DbSession,
    user: CurrentUser,
    registry: RegistryDep,
    status_filter: SessionStatus | None = Query(default=None, alias="status"),
) -> list[PaperSessionSummaryOut]:
    stmt = select(PaperTradingSession).where(PaperTradingSession.user_id == user.id)
    if status_filter:
        stmt = stmt.where(PaperTradingSession.status == status_filter.value)
    sessions = db.scalars(stmt.order_by(PaperTradingSession.created_at.desc()).limit(200)).all()
    return [_summary(db, s, registry) for s in sessions]


@router.get("/{session_id}", response_model=PaperSessionDetailOut, summary="Session state, account and position")
def get_session(
    session_id: uuid.UUID, db: DbSession, user: CurrentUser, registry: RegistryDep
) -> PaperSessionDetailOut:
    return _detail(db, svc.get_session(db, user, session_id), registry)


@router.post("/{session_id}/start", response_model=PaperSessionDetailOut, summary="Start (warm-up, then run)")
def start(
    session_id: uuid.UUID,
    background: BackgroundTasks,
    db: DbSession,
    user: CurrentUser,
    registry: RegistryDep,
    settings: SettingsDep,
) -> PaperSessionDetailOut:
    session = svc.start_session(db, user, session_id)
    db.commit()
    _kick(session.id, settings, background)
    _notify(session, "started")
    return _detail(db, svc.get_session(db, user, session_id), registry)


@router.post("/{session_id}/pause", response_model=PaperSessionDetailOut, summary="Pause execution")
def pause(session_id: uuid.UUID, db: DbSession, user: CurrentUser, registry: RegistryDep) -> PaperSessionDetailOut:
    session = svc.pause_session(db, user, session_id)
    db.commit()
    _notify(session, "paused")
    return _detail(db, svc.get_session(db, user, session_id), registry)


@router.post("/{session_id}/resume", response_model=PaperSessionDetailOut, summary="Resume execution")
def resume(
    session_id: uuid.UUID,
    background: BackgroundTasks,
    db: DbSession,
    user: CurrentUser,
    registry: RegistryDep,
    settings: SettingsDep,
) -> PaperSessionDetailOut:
    session = svc.resume_session(db, user, session_id, settings)
    db.commit()
    _kick(session.id, settings, background)
    _notify(session, "resumed")
    return _detail(db, svc.get_session(db, user, session_id), registry)


@router.post(
    "/{session_id}/stop",
    response_model=PaperSessionDetailOut,
    summary="Stop permanently (liquidates any position, then returns capital)",
)
def stop(session_id: uuid.UUID, db: DbSession, user: CurrentUser, registry: RegistryDep) -> PaperSessionDetailOut:
    session = svc.stop_session(db, user, session_id, registry)
    db.commit()
    _notify(session, "stopped")
    return _detail(db, svc.get_session(db, user, session_id), registry)


def _account_for(db: Session, user: User, session_id: uuid.UUID) -> tuple[PaperTradingSession, VirtualAccount]:
    session = svc.get_session(db, user, session_id)
    return session, svc.session_account(db, session)


@router.get("/{session_id}/orders", response_model=PageOut[OrderOut], summary="Session orders")
def orders(
    session_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
) -> dict[str, object]:
    _, account = _account_for(db, user, session_id)
    stmt = select(SimulatedOrder).where(SimulatedOrder.account_id == account.id).order_by(SimulatedOrder.seq.desc())
    result = paginate(db, stmt, page, page_size)
    return page_out(result, [OrderOut.model_validate(o) for o in result.items])


@router.get("/{session_id}/fills", response_model=PageOut[FillOut], summary="Session fills")
def fills(
    session_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
) -> dict[str, object]:
    _, account = _account_for(db, user, session_id)
    stmt = select(SimulatedFill).where(SimulatedFill.account_id == account.id).order_by(SimulatedFill.seq.desc())
    result = paginate(db, stmt, page, page_size)
    return page_out(result, [FillOut.model_validate(f) for f in result.items])


@router.get("/{session_id}/trades", response_model=PageOut[TradeOut], summary="Completed round trips")
def trades(
    session_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    sort: Literal["seq", "entry_at", "exit_at", "net_pnl", "return_pct"] = "seq",
    order: Literal["asc", "desc"] = "desc",
) -> dict[str, object]:
    _, account = _account_for(db, user, session_id)
    result = bt.trades_page(db, account, page, page_size, sort, order)
    return page_out(result, [TradeOut.model_validate(t) for t in result.items])


@router.get("/{session_id}/events", response_model=PageOut[EventOut], summary="Session event log (newest first)")
def events(
    session_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
) -> dict[str, object]:
    _, account = _account_for(db, user, session_id)
    stmt = select(SimulationEvent).where(SimulationEvent.account_id == account.id).order_by(SimulationEvent.id.desc())
    result = paginate(db, stmt, page, page_size)
    return page_out(result, [EventOut.model_validate(e) for e in result.items])


@router.get("/{session_id}/equity", response_model=EquityOut, summary="Session equity over time")
def equity(
    session_id: uuid.UUID, db: DbSession, user: CurrentUser, max_points: int = Query(default=2000, ge=50, le=20_000)
) -> EquityOut:
    session, account = _account_for(db, user, session_id)
    points, total = bt.equity_points(db, account, max_points)
    return equity_out(points, total, session.starting_capital)


@router.get("/{session_id}/chart", response_model=ChartOut, summary="Live candles, indicators and fill markers")
def chart(session_id: uuid.UUID, db: DbSession, user: CurrentUser) -> ChartOut:
    session, account = _account_for(db, user, session_id)
    interval = Interval(session.interval)
    strategy = bt.build_strategy(session.strategy_id, params_from_rows(session.parameters))
    candles = []
    if session.dataset_id is not None and session.warmup_start_ts is not None:
        rows = md.read_candles_before(
            db,
            session.dataset_id,
            (session.last_processed_candle_ts or session.warmup_start_ts) + interval.delta,
            CHART_MAX_CANDLES + strategy.history_bars,
        )
        candles = [c for c in rows if c.ts >= session.warmup_start_ts]
    series = bt.strategy_series(strategy, candles)
    visible = candles[-CHART_MAX_CANDLES:]
    first_visible = visible[0].ts if visible else None
    fill_rows = db.scalars(
        select(SimulatedFill).where(SimulatedFill.account_id == account.id).order_by(SimulatedFill.seq)
    ).all()
    markers = markers_out(fill_rows)
    for marker in markers:  # place each live fill on the candle that was forming when it executed
        marker.time -= marker.time % interval.seconds
    signals = db.scalars(
        select(SimulationEvent)
        .where(SimulationEvent.account_id == account.id, SimulationEvent.type == EventType.SIGNAL.value)
        .order_by(SimulationEvent.id)
    ).all()
    cls = get_strategy_class(session.strategy_id)
    return ChartOut(
        candles=[candle_out(c) for c in visible],
        indicators=series_out(
            {k: [(t, v) for t, v in vals if first_visible and t >= first_visible] for k, vals in series.items()}
        ),
        indicator_specs=[
            SeriesSpecOut(key=s.key, label=s.label, pane=s.pane, style=s.style, color=s.color) for s in cls.info.series
        ],
        markers=markers,
        signals=signals_out(signals),
        params={k: float(v) for k, v in params_from_rows(session.parameters).items()},
    )


@router.get(
    "/{session_id}/stream",
    summary="Server-Sent Events: live session updates (reconnect with EventSource)",
    response_class=StreamingResponse,
    responses={200: {"content": {"text/event-stream": {}}}},
)
async def stream(
    session_id: uuid.UUID, request: Request, user: CurrentUser, db: DbSession, settings: SettingsDep
) -> StreamingResponse:
    session = svc.get_session(db, user, session_id)  # ownership check (session closes before streaming)
    channel = session_channel(session.id)
    hello = json.dumps({"type": "hello", "session_id": str(session.id), "status": session.status})

    async def events_gen() -> AsyncIterator[str]:
        yield f"retry: 5000\nevent: hello\ndata: {hello}\n\n"
        client: Any = aioredis.Redis.from_url(settings.redis_url, socket_connect_timeout=1.0)
        pubsub = client.pubsub()
        try:
            await pubsub.subscribe(channel)
        except Exception:
            yield 'event: unavailable\ndata: {"reason": "live updates unavailable; polling"}\n\n'
            await client.aclose()
            return
        last_beat = time.monotonic()
        deadline = last_beat + settings.sse_max_stream_seconds  # EventSource reconnects automatically
        try:
            while time.monotonic() < deadline and not await request.is_disconnected():
                message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
                if message is not None:
                    data = message["data"].decode() if isinstance(message["data"], bytes) else str(message["data"])
                    yield f"event: update\ndata: {data}\n\n"
                if time.monotonic() - last_beat >= SSE_HEARTBEAT_SECONDS:
                    last_beat = time.monotonic()
                    yield ": heartbeat\n\n"
                await asyncio.sleep(0)
        finally:
            await pubsub.unsubscribe(channel)
            await pubsub.aclose()
            await client.aclose()

    return StreamingResponse(
        events_gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no", "Connection": "keep-alive"},
    )
