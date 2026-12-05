"""Live paper-trading engine tests with a deterministic fake feed and a controllable clock."""

from __future__ import annotations

import threading
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from itertools import pairwise

import pytest
from sqlalchemy import func, select

from algolab.config import get_settings
from algolab.db.session import session_scope
from algolab.domain.enums import AssetClass, DataStatus, EventType, OrderStatus, SessionStatus
from algolab.domain.intervals import Interval
from algolab.domain.models import Quote
from algolab.marketdata.base import ProviderAuthError
from algolab.marketdata.registry import ProviderRegistry
from algolab.models import (
    CompletedTrade,
    PaperTradingSession,
    SimulatedFill,
    SimulatedOrder,
    SimulationEvent,
    User,
    VirtualAccount,
    VirtualCashTransaction,
)
from algolab.services import auth, paper
from algolab.services.accounts import get_main_account
from tests.fakes import FakeProvider, MutableClock, fast_wave

START = datetime(2026, 1, 6, 12, 0, 30, tzinfo=UTC)  # a Tuesday


@dataclass
class Harness:
    clock: MutableClock
    provider: FakeProvider
    registry: ProviderRegistry
    user_id: uuid.UUID
    session_id: uuid.UUID

    def tick(self) -> paper.TickOutcome:
        return paper.process_session(self.session_id, registry=self.registry, clock=self.clock)

    def advance(self, minutes: float = 1) -> paper.TickOutcome:
        self.clock.advance(timedelta(minutes=minutes))
        return self.tick()

    def session(self) -> PaperTradingSession:
        with session_scope() as db:
            s = db.get(PaperTradingSession, self.session_id)
            assert s is not None
            return s

    def count(self, model: type[SimulatedOrder] | type[SimulatedFill], **filters: object) -> int:
        with session_scope() as db:
            account = db.scalar(select(VirtualAccount).where(VirtualAccount.paper_session_id == self.session_id))
            assert account is not None
            stmt = select(func.count()).select_from(model).where(model.account_id == account.id)
            for key, value in filters.items():
                stmt = stmt.where(getattr(model, key) == value)
            return int(db.scalar(stmt) or 0)

    def events(self, type_: EventType) -> list[SimulationEvent]:
        with session_scope() as db:
            account = db.scalar(select(VirtualAccount).where(VirtualAccount.paper_session_id == self.session_id))
            assert account is not None
            return list(
                db.scalars(
                    select(SimulationEvent).where(
                        SimulationEvent.account_id == account.id, SimulationEvent.type == type_.value
                    )
                )
            )


def make_harness(
    *,
    symbol: str = "BTC-USD",
    source: str = "coinbase",
    asset_class: AssetClass = AssetClass.CRYPTO,
    start: datetime = START,
    interval: Interval = Interval.M1,
    params: dict[str, float] | None = None,
    capital: str = "10000",
) -> Harness:
    clock = MutableClock(start)
    provider = FakeProvider(provider_id=source, asset_classes=frozenset({asset_class}), clock=clock, price_fn=fast_wave)
    registry = ProviderRegistry(get_settings(), providers={source: provider})
    with session_scope() as db:
        user = auth.register_user(
            db,
            auth.RegisterRequest(
                email=f"paper-{uuid.uuid4().hex[:8]}@example.com", password="Password123", display_name="P"
            ),
            get_settings(),
        )
        req = paper.SessionCreate(
            strategy_id="sma_crossover",
            params=params or {"fast_period": 2, "slow_period": 5},
            instrument=symbol,
            source=source,
            interval=interval,
            starting_capital=Decimal(capital),
            fee_bps=Decimal("10"),
            slippage_bps=Decimal("5"),
        )
        session = paper.create_session(db, user, req, registry, get_settings())
        paper.start_session(db, user, session.id, clock=clock)
        return Harness(clock, provider, registry, user.id, session.id)


@pytest.fixture
def h(clean_db: None) -> Harness:
    return make_harness()


def test_capital_is_reserved_on_create(h: Harness) -> None:
    with session_scope() as db:
        main = get_main_account(db, h.user_id)
        assert main.cash_balance == Decimal("90000")
        account = db.scalar(select(VirtualAccount).where(VirtualAccount.paper_session_id == h.session_id))
        assert account is not None and account.cash_balance == Decimal("10000")
        types = set(db.scalars(select(VirtualCashTransaction.type).where(VirtualCashTransaction.account_id == main.id)))
        assert types == {"initial_deposit", "allocation_out"}


def test_initialization_uses_completed_candles_only(h: Harness) -> None:
    outcome = h.tick()
    assert outcome.action == "initialized"
    s = h.session()
    assert s.status == SessionStatus.RUNNING.value
    # clock 12:00:30 -> the 12:00 candle is still forming; last completed candle starts 11:59
    assert s.last_processed_candle_ts == datetime(2026, 1, 6, 11, 59, tzinfo=UTC)
    assert s.warmup_candles == 5 and s.strategy_state is not None
    assert h.count(SimulatedOrder) == 0  # warm-up history never trades
    assert s.data_status == DataStatus.FRESH.value


def test_live_signals_fill_at_fresh_quotes_after_the_signal(h: Harness) -> None:
    h.tick()
    for _ in range(60):
        h.advance(1)
    with session_scope() as db:
        account = db.scalar(select(VirtualAccount).where(VirtualAccount.paper_session_id == h.session_id))
        assert account is not None
        orders = {o.id: o for o in db.scalars(select(SimulatedOrder).where(SimulatedOrder.account_id == account.id))}
        fills = list(
            db.scalars(select(SimulatedFill).where(SimulatedFill.account_id == account.id).order_by(SimulatedFill.seq))
        )
        assert len(fills) >= 6
        for fill in fills:
            order = orders[fill.order_id]
            assert fill.price_source == "live_quote"
            assert fill.filled_at >= order.decision_at  # never a price from before the signal
            assert fill.source_ts == fill.filled_at
        assert all(a.side != b.side for a, b in pairwise(fills))
        # ledger and account cash agree
        last_txn = db.scalar(
            select(VirtualCashTransaction)
            .where(VirtualCashTransaction.account_id == account.id)
            .order_by(VirtualCashTransaction.id.desc())
        )
        assert last_txn is not None and last_txn.balance_after == account.cash_balance
        trades = db.scalar(select(func.count()).where(CompletedTrade.account_id == account.id))
        assert trades == sum(1 for f in fills if f.side == "sell")


def test_retries_do_not_duplicate_orders_or_fills(h: Harness) -> None:
    h.tick()
    for _ in range(20):
        h.advance(1)
        before = (h.count(SimulatedOrder), h.count(SimulatedFill), h.session().last_processed_candle_ts)
        again = h.tick()  # same clock: a redelivered/duplicated task
        after = (h.count(SimulatedOrder), h.count(SimulatedFill), h.session().last_processed_candle_ts)
        assert again.candles_processed == 0
        assert before == after


def test_concurrent_workers_process_a_session_once(h: Harness) -> None:
    h.tick()
    h.clock.advance(timedelta(minutes=30))
    results: list[paper.TickOutcome] = []

    def worker() -> None:
        results.append(h.tick())

    threads = [threading.Thread(target=worker) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    processed = sum(r.candles_processed for r in results)
    assert processed == 30  # each candle processed exactly once across all workers
    keys = [r.action for r in results]
    assert keys.count("ticked") >= 1
    with session_scope() as db:
        account = db.scalar(select(VirtualAccount).where(VirtualAccount.paper_session_id == h.session_id))
        assert account is not None
        dup = db.execute(
            select(SimulatedOrder.decision_ts, func.count())
            .where(SimulatedOrder.account_id == account.id)
            .group_by(SimulatedOrder.decision_ts)
            .having(func.count() > 1)
        ).all()
        assert dup == []


def test_resume_after_interruption_skips_stale_signals(h: Harness) -> None:
    h.tick()
    h.advance(1)
    orders_before = h.count(SimulatedOrder)
    h.clock.advance(timedelta(minutes=90))  # worker was down for 90 minutes
    outcome = h.tick()
    assert outcome.candles_processed == 90  # indicator state catches up on every missed candle
    skipped = h.events(EventType.SIGNAL_SKIPPED_STALE)
    assert len(skipped) >= 5
    # only signals from candles within the grace window may have become orders
    assert h.count(SimulatedOrder) - orders_before <= 1
    assert h.session().last_processed_candle_ts == datetime(2026, 1, 6, 13, 30, tzinfo=UTC)


def test_stale_quotes_never_fill_and_orders_expire(h: Harness) -> None:
    h.tick()
    h.provider.quote_age = timedelta(minutes=10)  # quotes older than max_quote_age_seconds (60s)
    for _ in range(30):
        h.advance(1)
    assert h.count(SimulatedFill) == 0
    assert h.count(SimulatedOrder, status=OrderStatus.EXPIRED.value) >= 1
    assert len(h.events(EventType.ORDER_EXPIRED)) == h.count(SimulatedOrder, status=OrderStatus.EXPIRED.value)
    h.provider.quote_age = timedelta(seconds=1)
    for _ in range(15):
        h.advance(1)
    assert h.count(SimulatedFill) >= 1


def test_provider_outage_creates_no_trades_and_reports_status(h: Harness) -> None:
    h.tick()
    h.provider.fail = True
    for _ in range(10):
        outcome = h.advance(1)
        assert outcome.action == "provider_error"
    s = h.session()
    assert s.data_status == DataStatus.PROVIDER_ERROR.value and s.status == SessionStatus.RUNNING.value
    assert h.count(SimulatedOrder) == 0 and h.count(SimulatedFill) == 0
    assert len(h.events(EventType.PROVIDER_ERROR)) == 1  # reported once, not every tick
    h.provider.fail = False
    h.advance(1)
    assert h.session().data_status != DataStatus.PROVIDER_ERROR.value
    assert len(h.events(EventType.DATA_RECOVERED)) == 1


def test_missing_candles_mark_data_stale(h: Harness) -> None:
    h.tick()
    h.provider.publish_lag = timedelta(hours=1)  # feed stops delivering new candles
    for _ in range(6):
        h.advance(1)
    s = h.session()
    assert s.data_status == DataStatus.STALE.value
    assert h.count(SimulatedFill) == 0
    assert h.events(EventType.DATA_STALE)


def test_fatal_provider_error_moves_session_to_error(h: Harness, monkeypatch: pytest.MonkeyPatch) -> None:
    h.tick()

    def unauthorized(symbol: str, interval: Interval, start: datetime, end: datetime) -> list[object]:
        raise ProviderAuthError("alpaca: request not authorized (HTTP 401)")

    monkeypatch.setattr(h.provider, "fetch_candles", unauthorized)
    outcome = h.advance(1)
    assert outcome.action == "error"
    s = h.session()
    assert s.status == SessionStatus.ERROR.value and "not authorized" in (s.error_message or "")


def test_pause_resume_and_stop_releases_capital(h: Harness) -> None:
    h.tick()
    # run until a position is open
    for _ in range(60):
        h.advance(1)
        with session_scope() as db:
            account = db.scalar(select(VirtualAccount).where(VirtualAccount.paper_session_id == h.session_id))
            assert account is not None
            last = db.scalar(
                select(SimulatedFill).where(SimulatedFill.account_id == account.id).order_by(SimulatedFill.seq.desc())
            )
        if last is not None and last.side == "buy":
            break
    else:
        pytest.fail("no buy fill within 60 minutes")
    with session_scope() as db:
        user = db.get_one(User, h.user_id)
        paper.pause_session(db, user, h.session_id, clock=h.clock)
    assert h.session().status == SessionStatus.PAUSED.value
    assert h.advance(5).action == "idle"  # paused sessions are not processed
    with session_scope() as db:
        user = db.get_one(User, h.user_id)
        with pytest.raises(Exception, match="Only running sessions can be paused"):
            paper.pause_session(db, user, h.session_id)
    with session_scope() as db:
        user = db.get_one(User, h.user_id)
        paper.resume_session(db, user, h.session_id, get_settings(), clock=h.clock)
    assert h.session().status == SessionStatus.RUNNING.value
    with session_scope() as db:
        account = db.scalar(select(VirtualAccount).where(VirtualAccount.paper_session_id == h.session_id))
        assert account is not None
        from algolab.models import VirtualPosition

        position = db.scalar(select(VirtualPosition).where(VirtualPosition.account_id == account.id))
        assert position is not None
        holding = position.quantity > 0
    with session_scope() as db:
        paper.stop_session(db, db.get_one(User, h.user_id), h.session_id, h.registry, clock=h.clock)
    s = h.session()
    assert s.status == SessionStatus.STOPPED.value
    assert s.capital_released_at is not None  # fresh quote available -> liquidated and released immediately
    if holding:
        assert h.count(SimulatedOrder, status="filled", reason="stop_liquidation") == 1
    with session_scope() as db:
        account = db.scalar(select(VirtualAccount).where(VirtualAccount.paper_session_id == h.session_id))
        assert account is not None
        main = get_main_account(db, h.user_id)
        assert account.cash_balance == 0
        # all capital came back: reserved amount plus the session's realized P&L
        assert main.cash_balance == Decimal("90000") + Decimal("10000") + account.realized_pnl
        released = db.scalar(
            select(VirtualCashTransaction).where(
                VirtualCashTransaction.account_id == main.id, VirtualCashTransaction.type == "release_in"
            )
        )
        assert released is not None and released.amount == Decimal("10000") + account.realized_pnl
    # a stopped session stays stopped
    with session_scope() as db:
        user = db.get_one(User, h.user_id)
        with pytest.raises(Exception, match="already stopped"):
            paper.stop_session(db, user, h.session_id, h.registry, clock=h.clock)


def test_stop_without_fresh_quote_liquidates_later(h: Harness) -> None:
    h.tick()
    for _ in range(60):
        h.advance(1)
        if h.count(SimulatedFill) % 2 == 1:  # position open after an odd number of fills
            break
    h.provider.quote_age = timedelta(minutes=10)
    with session_scope() as db:
        paper.stop_session(db, db.get_one(User, h.user_id), h.session_id, h.registry, clock=h.clock)
    s = h.session()
    assert s.status == SessionStatus.STOPPED.value and s.capital_released_at is None
    assert h.count(SimulatedOrder, status="pending", reason="stop_liquidation") == 1
    h.provider.quote_age = timedelta(seconds=1)
    outcome = h.advance(1)
    assert outcome.action == "released"
    assert h.session().capital_released_at is not None
    assert h.count(SimulatedOrder, status="filled", reason="stop_liquidation") == 1


def test_equity_session_respects_market_hours(clean_db: None) -> None:
    saturday = datetime(2026, 1, 10, 15, 0, 30, tzinfo=UTC)
    hx = make_harness(
        symbol="AAPL",
        source="alpaca",
        asset_class=AssetClass.EQUITY,
        start=saturday,
        interval=Interval.H1,
        capital="20000",
    )
    hx.tick()
    hx.advance(60)
    s = hx.session()
    assert s.data_status == DataStatus.MARKET_CLOSED.value
    assert "next regular session" in (s.data_status_detail or "")
    weekend_quote = Quote("AAPL", saturday, Decimal("100"), Decimal("100.1"), None, "alpaca", "iex", True)
    reason = paper.quote_ineligibility(
        weekend_quote,
        decision_at=saturday - timedelta(minutes=1),
        now=saturday,
        max_age_seconds=60,
        asset_class=AssetClass.EQUITY,
    )
    assert reason == "the US equity market is closed"


def test_quote_eligibility_rules() -> None:
    now = datetime(2026, 1, 6, 15, 0, tzinfo=UTC)
    q = Quote("BTC-USD", now - timedelta(seconds=5), Decimal(1), Decimal(1), Decimal(1), "coinbase", "x", True)
    assert (
        paper.quote_ineligibility(
            q, decision_at=now - timedelta(minutes=1), now=now, max_age_seconds=60, asset_class=AssetClass.CRYPTO
        )
        is None
    )
    assert "predates" in (
        paper.quote_ineligibility(q, decision_at=now, now=now, max_age_seconds=60, asset_class=AssetClass.CRYPTO) or ""
    )
    old = Quote("BTC-USD", now - timedelta(minutes=5), Decimal(1), Decimal(1), Decimal(1), "coinbase", "x", True)
    assert "stale" in (
        paper.quote_ineligibility(
            old, decision_at=now - timedelta(minutes=10), now=now, max_age_seconds=60, asset_class=AssetClass.CRYPTO
        )
        or ""
    )


def test_insufficient_main_cash_and_validation(clean_db: None) -> None:
    hx = make_harness(capital="95000")
    clock = hx.clock
    with session_scope() as db:
        user = db.get_one(User, hx.user_id)
        req = paper.SessionCreate(
            strategy_id="sma_crossover",
            instrument="BTC-USD",
            source="coinbase",
            interval=Interval.M1,
            starting_capital=Decimal("10000"),
        )
        with pytest.raises(Exception, match="Insufficient virtual cash"):
            paper.create_session(db, user, req, hx.registry, get_settings())
        demo = paper.SessionCreate(
            strategy_id="sma_crossover",
            instrument="BTC-USD",
            source="demo",
            interval=Interval.H1,
            starting_capital=Decimal("100"),
        )
        with pytest.raises(Exception, match="historical only"):
            paper.create_session(db, user, demo, hx.registry, get_settings())
    with pytest.raises(ValueError, match="live sessions support"):
        paper.SessionCreate(strategy_id="sma_crossover", instrument="BTC-USD", source="coinbase", interval=Interval.H6)
    del clock
