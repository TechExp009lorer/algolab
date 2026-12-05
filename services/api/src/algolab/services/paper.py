"""Live paper-trading engine (forward testing with virtual money).

Lifecycle: ``created -> initializing -> running <-> paused -> stopped`` (``error`` for non-transient
failures; a session in ``error`` can be resumed or stopped).

Each worker *tick* for a session runs inside one database transaction that holds a row lock on the
session (``SELECT ... FOR UPDATE SKIP LOCKED``), so two workers can never process the same session
concurrently. Within a tick:

1. **New completed candles** (bar end <= now) after ``last_processed_candle_ts`` are fetched from the
   live provider, validated and cached. Each is fed to the *same* strategy implementation used for
   backtests; its serialized state is persisted so the session resumes exactly after restarts.
2. **Signals** become market orders only if the decision is still timely
   (``now - candle_close <= interval + PAPER_SIGNAL_GRACE_SECONDS``). Signals discovered late — e.g.
   when catching up after an outage or a pause — are recorded as skipped: no trades are invented from
   stale information.
3. **Execution** uses the first *fresh* market quote observed after the signal (ask for buys, bid for
   sells, plus adverse slippage and fees). A quote older than ``max_quote_age_seconds``, timestamped
   before the signal, or (for equities) outside the regular session is never used — the order waits,
   and expires if the next decision point arrives first.

Idempotency: orders carry a unique key ``paper:<session>:<decision candle>:<side>``, an order can have
at most one fill (unique constraint), at most one order per account may be pending (partial unique
index), and candles are processed strictly after ``last_processed_candle_ts``. Retries therefore
cannot duplicate orders or fills.

No order is ever sent to an exchange or broker: providers are read-only market-data clients.
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session, selectinload

from algolab.config import Settings, get_settings
from algolab.db.session import session_scope
from algolab.domain.enums import (
    AccountKind,
    AssetClass,
    CashTransactionType,
    DataStatus,
    EventSeverity,
    EventType,
    OrderReason,
    OrderSide,
    OrderStatus,
    PriceSource,
    SessionStatus,
)
from algolab.domain.intervals import Interval, utcnow
from algolab.domain.models import Candle, InstrumentSpec, Quote
from algolab.engine.execution import CostModel, IgnoredSignal, OrderTicket, decide_order, execute_market_order
from algolab.engine.portfolio import Portfolio
from algolab.engine.records import FillRecord, TradeTracker
from algolab.marketdata import calendar
from algolab.marketdata.base import MarketDataError, MarketDataProvider, ProviderAuthError, ProviderNotConfiguredError
from algolab.marketdata.registry import CSV_SOURCE_ID, ProviderRegistry, get_registry
from algolab.marketdata.validation import validate_candles
from algolab.models import (
    CompletedTrade,
    EquitySnapshot,
    MarketDataset,
    PaperTradingSession,
    SimulatedFill,
    SimulatedOrder,
    SimulationEvent,
    SimulationParameter,
    User,
    VirtualAccount,
    VirtualPosition,
)
from algolab.services import accounts
from algolab.services import market_data as md
from algolab.services.backtests import build_strategy
from algolab.services.common import params_from_rows
from algolab.services.errors import ConflictError, NotFoundError, ValidationFailedError
from algolab.services.events_bus import publish, session_channel
from algolab.strategies import get_strategy_class
from algolab.strategies.base import Strategy

logger = logging.getLogger(__name__)

PAPER_INTERVALS = (Interval.M1, Interval.M5, Interval.M15, Interval.H1, Interval.D1)
MAX_ACTIVE_SESSIONS_PER_USER = 10
ACTIVE_STATUSES = (
    SessionStatus.CREATED,
    SessionStatus.INITIALIZING,
    SessionStatus.RUNNING,
    SessionStatus.PAUSED,
    SessionStatus.ERROR,
)
FATAL_PROVIDER_ERRORS = (ProviderAuthError, ProviderNotConfiguredError)


class SessionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, max_length=120)
    strategy_id: str = Field(max_length=64)
    params: dict[str, float | int] = Field(default_factory=dict)
    instrument: str = Field(max_length=32)
    source: str = Field(max_length=32)
    interval: Interval
    starting_capital: Decimal = Field(default=Decimal("10000"), ge=Decimal("100"), le=Decimal("10000000"))
    allocation_pct: Decimal = Field(default=Decimal("100"), gt=Decimal("0"), le=Decimal("100"))
    fee_bps: Decimal = Field(default=Decimal("10"), ge=Decimal("0"), le=Decimal("500"))
    slippage_bps: Decimal = Field(default=Decimal("5"), ge=Decimal("0"), le=Decimal("500"))
    max_quote_age_seconds: int | None = Field(default=None, ge=5, le=3600)

    @field_validator("interval")
    @classmethod
    def _interval(cls, value: Interval) -> Interval:
        if value not in PAPER_INTERVALS:
            raise ValueError(f"live sessions support {', '.join(i.value for i in PAPER_INTERVALS)}")
        return value


@dataclass(frozen=True, slots=True)
class TickOutcome:
    session_id: uuid.UUID
    status: str
    action: str
    candles_processed: int = 0
    orders_created: int = 0
    fills: int = 0
    message: str = ""


# ------------------------------------------------------------------------------------------------
# helpers
# ------------------------------------------------------------------------------------------------


def _event(
    db: Session,
    account: VirtualAccount,
    ts: datetime | None,
    type_: EventType,
    message: str,
    severity: EventSeverity = EventSeverity.INFO,
    payload: dict[str, Any] | None = None,
) -> None:
    db.add(
        SimulationEvent(
            account_id=account.id,
            ts=ts,
            type=type_.value,
            severity=severity.value,
            message=message[:500],
            payload=payload or {},
        )
    )


def session_account(db: Session, session: PaperTradingSession, *, lock: bool = False) -> VirtualAccount:
    stmt = select(VirtualAccount).where(VirtualAccount.paper_session_id == session.id)
    if lock:
        stmt = stmt.with_for_update()
    account = db.scalar(stmt)
    if account is None:  # pragma: no cover - created together with the session
        raise NotFoundError("Session account not found")
    return account


def _position(db: Session, account: VirtualAccount, instrument_id: int, *, lock: bool = False) -> VirtualPosition:
    stmt = select(VirtualPosition).where(
        VirtualPosition.account_id == account.id, VirtualPosition.instrument_id == instrument_id
    )
    if lock:
        stmt = stmt.with_for_update()
    position = db.scalar(stmt)
    if position is None:
        position = VirtualPosition(
            account_id=account.id,
            instrument_id=instrument_id,
            quantity=Decimal(0),
            cost_basis=Decimal(0),
            realized_pnl=Decimal(0),
        )
        db.add(position)
        db.flush()
    return position


def pending_order(db: Session, account: VirtualAccount) -> SimulatedOrder | None:
    return db.scalar(
        select(SimulatedOrder).where(
            SimulatedOrder.account_id == account.id, SimulatedOrder.status == OrderStatus.PENDING.value
        )
    )


def _ticket(order: SimulatedOrder) -> OrderTicket:
    return OrderTicket(
        seq=order.seq,
        side=OrderSide(order.side),
        reason=OrderReason(order.reason),
        decision_ts=order.decision_ts or order.decision_at,
        decision_at=order.decision_at,
        requested_notional=order.requested_notional,
        requested_quantity=order.requested_quantity,
        description=order.description,
    )


def _next_seq(db: Session, model: Any, account: VirtualAccount) -> int:
    current = db.scalar(select(func.max(model.seq)).where(model.account_id == account.id))
    return int(current or 0) + 1


def _portfolio(account: VirtualAccount, position: VirtualPosition) -> Portfolio:
    return Portfolio(
        starting_cash=account.starting_balance,
        cash=account.cash_balance,
        quantity=position.quantity,
        cost_basis=position.cost_basis,
        realized_pnl=account.realized_pnl,
        fees_paid=account.fees_paid,
    )


def _snapshot(db: Session, account: VirtualAccount, ts: datetime, portfolio: Portfolio, mark: Decimal | None) -> None:
    value = portfolio.market_value(mark) if mark is not None else Decimal(0)
    values = {
        "account_id": account.id,
        "ts": ts,
        "cash": portfolio.cash,
        "position_quantity": portfolio.quantity,
        "position_value": value,
        "equity": portfolio.cash + value,
        "mark_price": mark,
    }
    stmt = pg_insert(EquitySnapshot).values(**values)
    db.execute(
        stmt.on_conflict_do_update(
            constraint="uq_equity_snapshots_account_ts",
            set_={k: stmt.excluded[k] for k in ("cash", "position_quantity", "position_value", "equity", "mark_price")},
        )
    )


def _strategy_for(session: PaperTradingSession) -> Strategy:
    strategy = build_strategy(session.strategy_id, params_from_rows(session.parameters))
    if session.strategy_state:
        strategy.load_state(session.strategy_state)
    return strategy


def _spec(session: PaperTradingSession) -> InstrumentSpec:
    return md.instrument_spec(session.instrument)


def _provider(registry: ProviderRegistry, session: PaperTradingSession) -> MarketDataProvider:
    return registry.get(session.source_id)


def quote_ineligibility(
    quote: Quote, *, decision_at: datetime | None, now: datetime, max_age_seconds: int, asset_class: AssetClass
) -> str | None:
    """Return why ``quote`` may not fill an order (None = usable).

    ``decision_at`` is the signal time for strategy orders (the decision candle's close): a quote from
    before it would be a price the strategy could not have reacted to. User-initiated stop liquidations
    pass ``None`` — only freshness (and market hours) apply to them.
    """
    if decision_at is not None and quote.ts < decision_at:
        return "the latest quote predates the signal"
    age = (now - quote.ts).total_seconds()
    if age > max_age_seconds:
        return f"the latest quote is stale ({age:.0f}s old; limit {max_age_seconds}s)"
    if asset_class is AssetClass.EQUITY and not calendar.is_market_open(quote.ts):
        return "the US equity market is closed"
    return None


def data_freshness(
    *, now: datetime, last_candle_ts: datetime | None, interval: Interval, asset_class: AssetClass, settings: Settings
) -> tuple[DataStatus, str]:
    if asset_class is AssetClass.EQUITY and not calendar.is_market_open(now):
        reopen = calendar.next_session_open(now)
        return DataStatus.MARKET_CLOSED, f"US market closed; next regular session opens {reopen:%Y-%m-%d %H:%M} UTC"
    if last_candle_ts is None:
        return DataStatus.UNKNOWN, "No candles processed yet"
    reference = last_candle_ts + interval.delta
    if asset_class is AssetClass.EQUITY:
        bounds = calendar.session_bounds(calendar.trading_date(now))
        if bounds is not None:
            reference = max(reference, bounds[0])
    lag = (now - reference).total_seconds()
    threshold = interval.seconds * settings.paper_stale_after_intervals + 120
    if lag > threshold:
        return DataStatus.STALE, f"No new completed candle for {int(lag // 60)} min (expected every {interval.label})"
    return DataStatus.FRESH, "Receiving completed candles on schedule"


# ------------------------------------------------------------------------------------------------
# lifecycle (API side)
# ------------------------------------------------------------------------------------------------


def get_session(db: Session, user: User, session_id: uuid.UUID, *, lock: bool = False) -> PaperTradingSession:
    stmt = (
        select(PaperTradingSession)
        .where(PaperTradingSession.id == session_id, PaperTradingSession.user_id == user.id)
        .options(selectinload(PaperTradingSession.parameters), selectinload(PaperTradingSession.instrument))
    )
    if lock:
        stmt = stmt.with_for_update()
    session = db.scalar(stmt)
    if session is None:
        raise NotFoundError("Paper-trading session not found")
    return session


def create_session(
    db: Session, user: User, req: SessionCreate, registry: ProviderRegistry, settings: Settings
) -> PaperTradingSession:
    strategy = build_strategy(req.strategy_id, req.params)
    instrument = md.get_instrument(db, req.instrument)
    asset_class = AssetClass(instrument.asset_class)
    if req.source in ("demo", CSV_SOURCE_ID):
        raise ValidationFailedError("Live sessions need a live market-data provider; demo/CSV data are historical only")
    try:
        provider = registry.get(req.source)
    except MarketDataError as exc:
        raise ValidationFailedError(str(exc)) from exc
    if not provider.info.supports_live:
        raise ValidationFailedError(f"{provider.info.name} does not provide live data")
    if not provider.supports(instrument.symbol, asset_class, req.interval):
        raise ValidationFailedError(
            f"{provider.info.name} does not provide {instrument.symbol} at {req.interval.value}"
        )
    if not provider.is_configured():
        raise ValidationFailedError(
            f"{provider.info.name} is not configured on this server (missing API credentials). See the README."
        )
    active = db.scalar(
        select(func.count())
        .select_from(PaperTradingSession)
        .where(
            PaperTradingSession.user_id == user.id,
            PaperTradingSession.status.in_([s.value for s in ACTIVE_STATUSES]),
        )
    )
    if (active or 0) >= MAX_ACTIVE_SESSIONS_PER_USER:
        raise ConflictError(f"At most {MAX_ACTIVE_SESSIONS_PER_USER} active sessions are allowed; stop one first")

    main = accounts.get_main_account(db, user.id, lock=True)
    if main.cash_balance < req.starting_capital:
        raise ConflictError(
            f"Insufficient virtual cash: {main.cash_balance:,.2f} available, {req.starting_capital:,.2f} requested"
        )
    cls = get_strategy_class(req.strategy_id)
    session = PaperTradingSession(
        user_id=user.id,
        name=(req.name or f"{cls.name} · {instrument.symbol} · {req.interval.value} (live)")[:120],
        status=SessionStatus.CREATED.value,
        strategy_id=req.strategy_id,
        strategy_version=cls.version,
        instrument_id=instrument.id,
        source_id=provider.id,
        interval=req.interval.value,
        starting_capital=req.starting_capital,
        allocation_pct=req.allocation_pct,
        fee_bps=req.fee_bps,
        slippage_bps=req.slippage_bps,
        max_quote_age_seconds=req.max_quote_age_seconds or settings.paper_max_quote_age_seconds,
        data_status=DataStatus.UNKNOWN.value,
    )
    session.parameters = [
        SimulationParameter(name=k, value=Decimal(str(v))) for k, v in strategy.params.model_dump().items()
    ]
    db.add(session)
    db.flush()
    now = utcnow()
    account = VirtualAccount(
        user_id=user.id,
        kind=AccountKind.PAPER.value,
        paper_session_id=session.id,
        starting_balance=req.starting_capital,
        cash_balance=Decimal(0),
        epoch_started_at=now,
    )
    db.add(account)
    db.flush()
    accounts.transfer(
        db,
        source=main,
        target=account,
        amount=req.starting_capital,
        ts=now,
        out_type=CashTransactionType.ALLOCATION_OUT,
        in_type=CashTransactionType.ALLOCATION_IN,
        description=f"Virtual capital reserved for session '{session.name}'",
    )
    _position(db, account, instrument.id)
    _event(db, account, now, EventType.SESSION_CREATED, f"Session created ({provider.info.name}, {req.interval.value})")
    _event(db, account, now, EventType.CAPITAL_RESERVED, f"Reserved {req.starting_capital:,.2f} of virtual capital")
    _snapshot(db, account, now, _portfolio(account, _position(db, account, instrument.id)), None)
    snapshot_user_portfolio(db, user.id, now)
    return session


def start_session(db: Session, user: User, session_id: uuid.UUID, clock: Any = utcnow) -> PaperTradingSession:
    session = get_session(db, user, session_id, lock=True)
    if session.status != SessionStatus.CREATED.value:
        raise ConflictError(f"Only newly created sessions can be started (status: {session.status})")
    now = clock()
    session.status = SessionStatus.INITIALIZING.value
    session.started_at = now
    _event(db, session_account(db, session), now, EventType.SESSION_STARTED, "Session started; loading warm-up history")
    return session


def pause_session(db: Session, user: User, session_id: uuid.UUID, clock: Any = utcnow) -> PaperTradingSession:
    session = get_session(db, user, session_id, lock=True)
    if session.status not in (SessionStatus.RUNNING.value, SessionStatus.INITIALIZING.value):
        raise ConflictError(f"Only running sessions can be paused (status: {session.status})")
    now = clock()
    account = session_account(db, session, lock=True)
    order = pending_order(db, account)
    if order is not None:
        order.status = OrderStatus.CANCELLED.value
        order.status_reason = "cancelled because the session was paused"
        order.resolved_at = now
        _event(db, account, now, EventType.ORDER_CANCELLED, f"Order #{order.seq} cancelled (session paused)")
    session.status = SessionStatus.PAUSED.value
    session.paused_at = now
    _event(db, account, now, EventType.SESSION_PAUSED, "Session paused; no new orders will be created")
    return session


def resume_session(
    db: Session, user: User, session_id: uuid.UUID, settings: Settings, clock: Any = utcnow
) -> PaperTradingSession:
    session = get_session(db, user, session_id, lock=True)
    if session.status not in (SessionStatus.PAUSED.value, SessionStatus.ERROR.value):
        raise ConflictError(f"Only paused or errored sessions can be resumed (status: {session.status})")
    now = clock()
    interval = Interval(session.interval)
    gap_candles = (
        int((now - session.last_processed_candle_ts) / interval.delta) if session.last_processed_candle_ts else None
    )
    needs_rewarm = (
        session.strategy_state is None or gap_candles is None or gap_candles > settings.paper_max_catchup_candles
    )
    session.status = (SessionStatus.INITIALIZING if needs_rewarm else SessionStatus.RUNNING).value
    session.resumed_at = now
    session.error_message = None
    session.consecutive_errors = 0
    message = (
        "Session resumed; re-loading warm-up history"
        if needs_rewarm
        else "Session resumed; candles completed while paused update indicators but their signals are skipped"
    )
    _event(db, session_account(db, session), now, EventType.SESSION_RESUMED, message)
    return session


def stop_session(
    db: Session, user: User, session_id: uuid.UUID, registry: ProviderRegistry, clock: Any = utcnow
) -> PaperTradingSession:
    """Stop permanently. An open position is liquidated at the next eligible quote (immediately if one
    is available now), after which the session's cash returns to the main virtual account."""
    session = get_session(db, user, session_id, lock=True)
    if session.status == SessionStatus.STOPPED.value:
        raise ConflictError("Session is already stopped")
    now = clock()
    account = session_account(db, session, lock=True)
    position = _position(db, account, session.instrument_id, lock=True)
    order = pending_order(db, account)
    if order is not None:
        order.status = OrderStatus.CANCELLED.value
        order.status_reason = "cancelled because the session was stopped"
        order.resolved_at = now
        _event(db, account, now, EventType.ORDER_CANCELLED, f"Order #{order.seq} cancelled (session stopped)")
    session.status = SessionStatus.STOPPED.value
    session.stopped_at = now
    _event(db, account, now, EventType.SESSION_STOPPED, "Session stopped by user")
    db.flush()
    if position.quantity > 0:
        liquidation = SimulatedOrder(
            account_id=account.id,
            instrument_id=session.instrument_id,
            seq=_next_seq(db, SimulatedOrder, account),
            side=OrderSide.SELL.value,
            reason=OrderReason.STOP_LIQUIDATION.value,
            status=OrderStatus.PENDING.value,
            decision_ts=None,
            decision_at=now,
            requested_quantity=position.quantity,
            description="Liquidate open position because the session was stopped",
            idempotency_key=f"paper:{session.id}:stop",
        )
        db.add(liquidation)
        db.flush()
        _event(db, account, now, EventType.ORDER_CREATED, f"Liquidation order #{liquidation.seq} created")
        try:
            _try_fill_pending(db, session, account, position, liquidation, _provider(registry, session), now)
        except MarketDataError as exc:
            _event(
                db,
                account,
                now,
                EventType.PROVIDER_ERROR,
                f"Liquidation will retry at the next eligible quote: {exc}",
                EventSeverity.WARNING,
            )
    release_capital_if_flat(db, session, account, now)
    return session


def release_capital_if_flat(db: Session, session: PaperTradingSession, account: VirtualAccount, now: datetime) -> bool:
    if session.status != SessionStatus.STOPPED.value or session.capital_released_at is not None:
        return False
    position = _position(db, account, session.instrument_id)
    if position.quantity > 0 or pending_order(db, account) is not None:
        return False
    main = accounts.get_main_account(db, session.user_id, lock=True)
    amount = account.cash_balance
    accounts.transfer(
        db,
        source=account,
        target=main,
        amount=amount,
        ts=now,
        out_type=CashTransactionType.RELEASE_OUT,
        in_type=CashTransactionType.RELEASE_IN,
        description=f"Session '{session.name}' stopped; virtual capital returned",
    )
    session.capital_released_at = now
    _event(db, account, now, EventType.CAPITAL_RELEASED, f"Returned {amount:,.2f} to the main virtual account")
    snapshot_user_portfolio(db, session.user_id, now)
    return True


# ------------------------------------------------------------------------------------------------
# worker side
# ------------------------------------------------------------------------------------------------


def process_session(
    session_id: uuid.UUID,
    *,
    registry: ProviderRegistry | None = None,
    settings: Settings | None = None,
    clock: Any = utcnow,
) -> TickOutcome:
    registry = registry or get_registry()
    settings = settings or get_settings()
    with session_scope() as db:
        session = db.scalar(
            select(PaperTradingSession)
            .where(PaperTradingSession.id == session_id)
            .options(selectinload(PaperTradingSession.parameters), selectinload(PaperTradingSession.instrument))
            .with_for_update(skip_locked=True)
        )
        if session is None:
            return TickOutcome(session_id, "unknown", "skipped", message="missing or locked by another worker")
        now = clock()
        try:
            if session.status == SessionStatus.INITIALIZING.value:
                outcome = _initialize(db, session, registry, settings, now)
            elif session.status == SessionStatus.RUNNING.value:
                outcome = _tick(db, session, registry, settings, now)
            elif session.status == SessionStatus.STOPPED.value and session.capital_released_at is None:
                outcome = _finish_stop(db, session, registry, now)
            else:
                outcome = TickOutcome(session.id, session.status, "idle")
        except FATAL_PROVIDER_ERRORS as exc:
            account = session_account(db, session)
            session.status = SessionStatus.ERROR.value
            session.error_message = str(exc)
            session.data_status = DataStatus.PROVIDER_ERROR.value
            _event(db, account, now, EventType.SESSION_ERROR, f"Session halted: {exc}", EventSeverity.ERROR)
            outcome = TickOutcome(session.id, session.status, "error", message=str(exc))
        session.last_tick_at = now
        payload = {
            "type": "tick",
            "session_id": str(session.id),
            "status": session.status,
            "data_status": session.data_status,
            "action": outcome.action,
            "last_processed_candle_ts": session.last_processed_candle_ts,
            "at": now,
        }
    publish(session_channel(session_id), payload)
    return outcome


def _record_provider_error(
    db: Session, session: PaperTradingSession, account: VirtualAccount, exc: Exception, now: datetime
) -> TickOutcome:
    session.consecutive_errors += 1
    if session.data_status != DataStatus.PROVIDER_ERROR.value:
        _event(db, account, now, EventType.PROVIDER_ERROR, f"Market data unavailable: {exc}", EventSeverity.WARNING)
    session.data_status = DataStatus.PROVIDER_ERROR.value
    session.data_status_detail = str(exc)[:300]
    return TickOutcome(session.id, session.status, "provider_error", message=str(exc))


def _store_candles(
    db: Session, session: PaperTradingSession, provider: MarketDataProvider, candles: list[Candle]
) -> None:
    if session.dataset_id is None:
        dataset = md.get_or_create_cache_dataset(db, provider, session.instrument, Interval(session.interval))
        session.dataset_id = dataset.id
    if not candles:
        return
    md.store_candles(db, session.dataset_id, candles)
    cached = db.get(MarketDataset, session.dataset_id)
    if cached is not None:
        md.refresh_dataset_stats(db, cached)


def _completed(candles: list[Candle], interval: Interval, now: datetime) -> list[Candle]:
    return [c for c in candles if c.ts + interval.delta <= now]


def _initialize(
    db: Session, session: PaperTradingSession, registry: ProviderRegistry, settings: Settings, now: datetime
) -> TickOutcome:
    account = session_account(db, session, lock=True)
    provider = _provider(registry, session)
    interval = Interval(session.interval)
    asset_class = AssetClass(session.instrument.asset_class)
    strategy = build_strategy(session.strategy_id, params_from_rows(session.parameters))
    needed = strategy.history_bars
    lookback = md.warmup_lookback(interval, asset_class, needed + 5)
    try:
        raw = provider.fetch_candles(session.instrument.symbol, interval, now - lookback, interval.floor(now))
    except FATAL_PROVIDER_ERRORS:
        raise
    except MarketDataError as exc:
        return _record_provider_error(db, session, account, exc, now)
    candles, report = validate_candles(_completed(raw, interval, now), interval, asset_class)
    if report.rejected_count:
        _event(
            db,
            account,
            now,
            EventType.DATA_GAP,
            f"{report.rejected_count} invalid candle(s) discarded",
            EventSeverity.WARNING,
            {"rejected": report.to_dict()["rejected"]},
        )
    _store_candles(db, session, provider, candles)
    if len(candles) < strategy.warmup_bars:
        session.data_status = DataStatus.STALE.value
        session.data_status_detail = f"Waiting for warm-up history: {len(candles)}/{strategy.warmup_bars} candles"
        return TickOutcome(session.id, session.status, "waiting_for_history", message=session.data_status_detail)
    warmup = candles[-needed:]
    strategy.reset()
    for candle in warmup:
        strategy.on_candle(candle)  # indicators only: historical signals are never traded
    session.strategy_state = strategy.to_state()
    session.last_processed_candle_ts = warmup[-1].ts
    session.warmup_candles = len(warmup)
    session.warmup_start_ts = warmup[0].ts
    session.last_candle_received_at = now
    session.status = SessionStatus.RUNNING.value
    session.consecutive_errors = 0
    status, detail = data_freshness(
        now=now, last_candle_ts=warmup[-1].ts, interval=interval, asset_class=asset_class, settings=settings
    )
    session.data_status, session.data_status_detail = status.value, detail
    position = _position(db, account, session.instrument_id)
    position.last_price, position.last_price_at = warmup[-1].close, warmup[-1].ts + interval.delta
    _event(
        db,
        account,
        now,
        EventType.WARMUP_COMPLETE,
        f"Warm-up complete with {len(warmup)} completed candles ({warmup[0].ts:%Y-%m-%d %H:%M} to "
        f"{warmup[-1].ts:%Y-%m-%d %H:%M} UTC); waiting for new candles",
    )
    _event(db, account, now, EventType.SESSION_RUNNING, "Session is running")
    return TickOutcome(session.id, session.status, "initialized", candles_processed=len(warmup))


def _tick(
    db: Session, session: PaperTradingSession, registry: ProviderRegistry, settings: Settings, now: datetime
) -> TickOutcome:
    account = session_account(db, session, lock=True)
    position = _position(db, account, session.instrument_id, lock=True)
    provider = _provider(registry, session)
    interval = Interval(session.interval)
    asset_class = AssetClass(session.instrument.asset_class)
    strategy = _strategy_for(session)
    assert session.last_processed_candle_ts is not None
    start = session.last_processed_candle_ts + interval.delta
    end = min(interval.floor(now), start + interval.delta * settings.paper_max_catchup_candles)
    candles: list[Candle] = []
    if end > start:
        try:
            raw = provider.fetch_candles(session.instrument.symbol, interval, start, end)
        except FATAL_PROVIDER_ERRORS:
            raise
        except MarketDataError as exc:
            return _record_provider_error(db, session, account, exc, now)
        candles, report = validate_candles(_completed(raw, interval, now), interval, asset_class)
        candles = [c for c in candles if c.ts > session.last_processed_candle_ts]
        if report.rejected_count:
            _event(
                db,
                account,
                now,
                EventType.DATA_GAP,
                f"{report.rejected_count} invalid candle(s) discarded",
                EventSeverity.WARNING,
                {"rejected": report.to_dict()["rejected"]},
            )
        _store_candles(db, session, provider, candles)
    if session.data_status == DataStatus.PROVIDER_ERROR.value:
        _event(db, account, now, EventType.DATA_RECOVERED, "Market data provider reachable again")
    session.consecutive_errors = 0

    orders_created = 0
    fills = 0
    portfolio = _portfolio(account, position)
    grace = timedelta(seconds=settings.paper_signal_grace_seconds)
    for candle in candles:
        current = pending_order(db, account)
        if current is not None and current.reason == OrderReason.SIGNAL.value:
            current.status = OrderStatus.EXPIRED.value
            current.status_reason = "no eligible quote before the next decision point"
            current.resolved_at = candle.ts + interval.delta
            _event(
                db,
                account,
                candle.ts,
                EventType.ORDER_EXPIRED,
                f"Order #{current.seq} expired: no fresh quote was available before the next candle closed",
                EventSeverity.WARNING,
            )
        step = strategy.on_candle(candle)
        session.last_processed_candle_ts = candle.ts
        session.last_candle_received_at = now
        position.last_price, position.last_price_at = candle.close, candle.ts + interval.delta
        _snapshot(db, account, candle.ts, portfolio, candle.close)
        signal = step.signal
        if signal is None:
            continue
        decision_at = candle.ts + interval.delta
        if now - decision_at > interval.delta + grace:
            _event(
                db,
                account,
                candle.ts,
                EventType.SIGNAL_SKIPPED_STALE,
                f"{signal.side.value.upper()} signal skipped: discovered {int((now - decision_at).total_seconds())}s "
                "after the candle closed (no trades from stale information)",
                payload={"side": signal.side.value},
            )
            continue
        _event(
            db,
            account,
            candle.ts,
            EventType.SIGNAL,
            f"{signal.side.value.upper()} signal: {signal.reason}",
            payload={"side": signal.side.value, "indicators": signal.indicators},
        )
        decision = decide_order(
            signal,
            portfolio,
            has_pending_order=pending_order(db, account) is not None,
            allocation_pct=session.allocation_pct,
            seq=_next_seq(db, SimulatedOrder, account),
            decision_at=decision_at,
        )
        if isinstance(decision, IgnoredSignal):
            _event(
                db,
                account,
                candle.ts,
                EventType.SIGNAL_IGNORED,
                f"{signal.side.value.upper()} signal ignored: {decision.reason}",
                payload={"side": signal.side.value},
            )
            continue
        key = f"paper:{session.id}:{candle.ts.isoformat()}:{decision.side.value}"
        if db.scalar(select(SimulatedOrder.id).where(SimulatedOrder.idempotency_key == key)) is not None:
            continue  # already created by an earlier attempt of this tick
        db.add(
            SimulatedOrder(
                account_id=account.id,
                instrument_id=session.instrument_id,
                seq=decision.seq,
                side=decision.side.value,
                reason=decision.reason.value,
                status=OrderStatus.PENDING.value,
                decision_ts=candle.ts,
                decision_at=decision_at,
                requested_notional=decision.requested_notional,
                requested_quantity=decision.requested_quantity,
                description=decision.description[:300],
                idempotency_key=key,
            )
        )
        db.flush()
        orders_created += 1
        _event(
            db,
            account,
            candle.ts,
            EventType.ORDER_CREATED,
            f"{decision.side.value.upper()} market order #{decision.seq} created; fills at the next fresh quote",
        )

    session.strategy_state = strategy.to_state()

    current = pending_order(db, account)
    if current is not None:
        try:
            if _try_fill_pending(db, session, account, position, current, provider, now):
                fills += 1
        except FATAL_PROVIDER_ERRORS:
            raise
        except MarketDataError as exc:
            return _record_provider_error(db, session, account, exc, now)

    status, detail = data_freshness(
        now=now,
        last_candle_ts=session.last_processed_candle_ts,
        interval=interval,
        asset_class=asset_class,
        settings=settings,
    )
    if status.value != session.data_status and status in (DataStatus.STALE, DataStatus.MARKET_CLOSED):
        _event(
            db,
            account,
            now,
            EventType.DATA_STALE if status is DataStatus.STALE else EventType.MARKET_CLOSED,
            detail,
            EventSeverity.WARNING if status is DataStatus.STALE else EventSeverity.INFO,
        )
    session.data_status, session.data_status_detail = status.value, detail
    return TickOutcome(session.id, session.status, "ticked", len(candles), orders_created, fills)


def _finish_stop(db: Session, session: PaperTradingSession, registry: ProviderRegistry, now: datetime) -> TickOutcome:
    account = session_account(db, session, lock=True)
    position = _position(db, account, session.instrument_id, lock=True)
    current = pending_order(db, account)
    filled = False
    if current is not None:
        try:
            filled = _try_fill_pending(db, session, account, position, current, _provider(registry, session), now)
        except FATAL_PROVIDER_ERRORS:
            raise
        except MarketDataError as exc:
            return _record_provider_error(db, session, account, exc, now)
    released = release_capital_if_flat(db, session, account, now)
    return TickOutcome(session.id, session.status, "released" if released else "liquidating", fills=int(filled))


def _try_fill_pending(
    db: Session,
    session: PaperTradingSession,
    account: VirtualAccount,
    position: VirtualPosition,
    order: SimulatedOrder,
    provider: MarketDataProvider,
    now: datetime,
) -> bool:
    """Fill ``order`` at the current quote if it is eligible. Returns True when filled or rejected."""
    quote = provider.fetch_quote(session.instrument.symbol)
    session.last_quote_at = quote.ts
    asset_class = AssetClass(session.instrument.asset_class)
    reason = quote_ineligibility(
        quote,
        decision_at=order.decision_at if order.reason == OrderReason.SIGNAL.value else None,
        now=now,
        max_age_seconds=session.max_quote_age_seconds,
        asset_class=asset_class,
    )
    side = OrderSide(order.side)
    reference = quote.price_for(side is OrderSide.BUY)
    if reference is not None:
        session.last_quote_price = reference
    if reason is not None or reference is None:
        session.data_status_detail = f"Order #{order.seq} waiting: {reason or 'no usable bid/ask in the quote'}"
        return False

    portfolio = _portfolio(account, position)
    costs = CostModel.from_bps(session.fee_bps, session.slippage_bps)
    outcome = execute_market_order(_ticket(order), reference, portfolio, _spec(session), costs)
    order.resolved_at = quote.ts
    if not outcome.filled:
        order.status = OrderStatus.REJECTED.value
        order.status_reason = (outcome.reason or "rejected")[:500]
        _event(
            db,
            account,
            quote.ts,
            EventType.ORDER_REJECTED,
            f"Order #{order.seq} rejected: {outcome.reason}",
            EventSeverity.WARNING,
        )
        return True

    order.status = OrderStatus.FILLED.value
    fill = SimulatedFill(
        order_id=order.id,
        account_id=account.id,
        instrument_id=session.instrument_id,
        seq=_next_seq(db, SimulatedFill, account),
        side=side.value,
        quantity=outcome.quantity,
        price=outcome.price,
        reference_price=outcome.reference_price,
        notional=outcome.notional,
        fee=outcome.fee,
        slippage_cost=outcome.slippage_cost,
        realized_pnl=outcome.realized_pnl,
        price_source=PriceSource.LIVE_QUOTE.value,
        source_ts=quote.ts,
        filled_at=quote.ts,
        cash_after=portfolio.cash,
        position_after=portfolio.quantity,
    )
    db.add(fill)
    db.flush()
    trade_amount = -outcome.notional if side is OrderSide.BUY else outcome.notional
    accounts.post_cash(
        db,
        account,
        ts=quote.ts,
        type=CashTransactionType(side.value),
        amount=trade_amount,
        description=f"{side.value.upper()} {outcome.quantity.normalize():f} @ {outcome.price:f}",
        fill_id=fill.id,
    )
    if outcome.fee:
        accounts.post_cash(
            db,
            account,
            ts=quote.ts,
            type=CashTransactionType.FEE,
            amount=-outcome.fee,
            description=f"Trading fee ({session.fee_bps.normalize():f} bps)",
            fill_id=fill.id,
        )
    if account.cash_balance != portfolio.cash:  # pragma: no cover - accounting invariant
        raise RuntimeError("ledger and portfolio cash diverged")
    position.quantity, position.cost_basis = portfolio.quantity, portfolio.cost_basis
    position.realized_pnl = portfolio.realized_pnl
    position.last_price, position.last_price_at = reference, quote.ts
    if side is OrderSide.BUY and position.opened_at is None:
        position.opened_at = quote.ts
    if portfolio.quantity == 0:
        position.opened_at = None
    account.realized_pnl, account.fees_paid = portfolio.realized_pnl, portfolio.fees_paid
    _event(
        db,
        account,
        quote.ts,
        EventType.ORDER_FILLED,
        f"{side.value.upper()} {outcome.quantity.normalize():f} @ {outcome.price:f} (quote {reference:f} at "
        f"{quote.ts:%H:%M:%S} UTC, fee {outcome.fee:.2f})",
        payload={"order_seq": order.seq},
    )
    _snapshot(db, account, quote.ts, portfolio, reference)
    if side is OrderSide.SELL and portfolio.quantity == 0:
        _record_completed_trade(db, session, account, fill)
    return True


def _record_completed_trade(
    db: Session, session: PaperTradingSession, account: VirtualAccount, exit_fill: SimulatedFill
) -> None:
    """Rebuild the round trip from the fills since the position was last flat."""
    last_exit_seq = db.scalar(
        select(func.max(SimulatedFill.seq)).where(
            SimulatedFill.account_id == account.id, SimulatedFill.position_after == 0, SimulatedFill.seq < exit_fill.seq
        )
    )
    fills = db.scalars(
        select(SimulatedFill)
        .where(SimulatedFill.account_id == account.id, SimulatedFill.seq > (last_exit_seq or 0))
        .order_by(SimulatedFill.seq)
    ).all()
    order_seqs = dict(
        db.execute(select(SimulatedOrder.id, SimulatedOrder.seq).where(SimulatedOrder.account_id == account.id)).all()
    )
    tracker = TradeTracker(start_seq=_next_seq(db, CompletedTrade, account))
    interval = Interval(session.interval)
    record = None
    for f in fills:
        bar = int(f.filled_at.timestamp() // interval.seconds)
        record = (
            tracker.on_fill(
                FillRecord(
                    seq=f.seq,
                    order_seq=order_seqs[f.order_id],
                    side=OrderSide(f.side),
                    ts=f.filled_at,
                    quantity=f.quantity,
                    price=f.price,
                    reference_price=f.reference_price,
                    notional=f.notional,
                    fee=f.fee,
                    slippage_cost=f.slippage_cost,
                    realized_pnl=f.realized_pnl,
                    price_source=PriceSource(f.price_source),
                    source_ts=f.source_ts,
                    cash_after=f.cash_after,
                    position_after=f.position_after,
                ),
                bar_index=bar,
            )
            or record
        )
    if record is None:  # pragma: no cover
        return
    ids_by_seq = {seq: oid for oid, seq in order_seqs.items()}
    db.add(
        CompletedTrade(
            account_id=account.id,
            instrument_id=session.instrument_id,
            seq=record.seq,
            entry_order_id=ids_by_seq.get(record.entry_order_seq),
            exit_order_id=ids_by_seq.get(record.exit_order_seq),
            entry_at=record.entry_ts,
            exit_at=record.exit_ts,
            quantity=record.quantity,
            entry_price=record.entry_price,
            exit_price=record.exit_price,
            entry_notional=record.entry_notional,
            exit_notional=record.exit_notional,
            fees=record.fees,
            gross_pnl=record.gross_pnl,
            net_pnl=record.net_pnl,
            return_pct=record.return_pct,
            bars_held=record.bars_held,
        )
    )


def due_session_ids(db: Session) -> list[uuid.UUID]:
    return list(
        db.scalars(
            select(PaperTradingSession.id).where(
                (PaperTradingSession.status.in_([SessionStatus.INITIALIZING.value, SessionStatus.RUNNING.value]))
                | (
                    (PaperTradingSession.status == SessionStatus.STOPPED.value)
                    & PaperTradingSession.capital_released_at.is_(None)
                )
            )
        )
    )


# ------------------------------------------------------------------------------------------------
# portfolio snapshots (main account = total virtual portfolio value)
# ------------------------------------------------------------------------------------------------


def portfolio_value(db: Session, user_id: uuid.UUID) -> tuple[Decimal, Decimal, Decimal]:
    """(total value, main cash, value held in sessions) using each session's latest mark price."""
    main = accounts.get_main_account(db, user_id)
    rows = db.execute(
        select(VirtualAccount, VirtualPosition)
        .join(PaperTradingSession, PaperTradingSession.id == VirtualAccount.paper_session_id)
        .outerjoin(VirtualPosition, VirtualPosition.account_id == VirtualAccount.id)
        .where(VirtualAccount.user_id == user_id, PaperTradingSession.capital_released_at.is_(None))
    ).all()
    in_sessions = Decimal(0)
    for account, position in rows:
        value = account.cash_balance
        if position is not None and position.quantity > 0 and position.last_price is not None:
            value += (position.quantity * position.last_price).quantize(Decimal("0.00000001"))
        in_sessions += value
    return main.cash_balance + in_sessions, main.cash_balance, in_sessions


def snapshot_user_portfolio(db: Session, user_id: uuid.UUID, now: datetime) -> None:
    db.flush()
    main = accounts.get_main_account(db, user_id)
    total, cash, invested = portfolio_value(db, user_id)
    values = {
        "account_id": main.id,
        "ts": now.replace(second=0, microsecond=0),
        "cash": cash,
        "position_quantity": Decimal(0),
        "position_value": invested,
        "equity": total,
        "mark_price": None,
    }
    stmt = pg_insert(EquitySnapshot).values(**values)
    db.execute(
        stmt.on_conflict_do_update(
            constraint="uq_equity_snapshots_account_ts",
            set_={k: stmt.excluded[k] for k in ("cash", "position_value", "equity")},
        )
    )


def snapshot_all_portfolios(now: datetime | None = None) -> int:
    now = now or utcnow()
    with session_scope() as db:
        user_ids = list(db.scalars(select(VirtualAccount.user_id).where(VirtualAccount.kind == AccountKind.MAIN.value)))
        for uid in user_ids:
            snapshot_user_portfolio(db, uid, now)
    return len(user_ids)


__all__ = [
    "SessionCreate",
    "TickOutcome",
    "create_session",
    "data_freshness",
    "due_session_ids",
    "pause_session",
    "process_session",
    "quote_ineligibility",
    "resume_session",
    "start_session",
    "stop_session",
]
