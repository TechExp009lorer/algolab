"""Celery task bodies invoked directly (the broker is not involved)."""

from __future__ import annotations

import os
import uuid
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

import pytest
import redis
from sqlalchemy import select

from algolab.config import get_settings
from algolab.db.session import session_scope
from algolab.domain.enums import RunStatus
from algolab.domain.intervals import Interval, utcnow
from algolab.marketdata.registry import get_registry
from algolab.models import SimulationRun, User, UserSession
from algolab.services import auth, backtests, paper
from algolab.services.ratelimit import RedisRateLimiter
from algolab.worker import tasks


def _user() -> uuid.UUID:
    with session_scope() as db:
        user = auth.register_user(
            db,
            auth.RegisterRequest(
                email=f"w-{uuid.uuid4().hex[:8]}@example.com", password="Password123", display_name="W"
            ),
            get_settings(),
        )
        return user.id


def _queued_run(user_id: uuid.UUID) -> uuid.UUID:
    with session_scope() as db:
        user = db.get_one(User, user_id)
        req = backtests.BacktestCreate(
            strategy_id="sma_crossover",
            instrument="BTC-USD",
            source="demo",
            interval=Interval.D1,
            start_date=date(2023, 1, 1),
            end_date=date(2023, 12, 31),
        )
        return backtests.create_backtest(db, user, req, get_registry(), get_settings()).id


def test_run_backtest_task_executes_once(clean_db: None) -> None:
    run_id = _queued_run(_user())
    assert tasks.run_backtest_task(str(run_id)) == "completed"
    # redelivery of the same task is a no-op
    assert tasks.run_backtest_task(str(run_id)) == "completed"
    with session_scope() as db:
        run = db.get_one(SimulationRun, run_id)
        assert run.status == "completed" and run.metrics is not None


def test_dispatch_enqueues_due_sessions_once(clean_db: None, monkeypatch: pytest.MonkeyPatch) -> None:
    user_id = _user()
    with session_scope() as db:
        user = db.get_one(User, user_id)
        session = paper.create_session(
            db,
            user,
            paper.SessionCreate(
                strategy_id="sma_crossover",
                instrument="BTC-USD",
                source="simulated",
                interval=Interval.M1,
                starting_capital=Decimal("1000"),
            ),
            get_registry(),
            get_settings(),
        )
        paper.start_session(db, user, session.id)
        sid = session.id
    sent: list[Any] = []
    monkeypatch.setattr(tasks.process_paper_session_task, "apply_async", lambda *a, **k: sent.append((a, k)))
    client = redis.Redis.from_url(get_settings().redis_url)
    try:
        client.delete(tasks._inflight_key(str(sid)))
        first = tasks.dispatch_paper_ticks_task()
        second = tasks.dispatch_paper_ticks_task()  # in-flight guard prevents queue flooding
    except redis.RedisError:
        pytest.skip("Redis not reachable")
    assert first == 1 and second == 0
    assert sent[0][1]["args"] == [str(sid)]
    # processing the session clears the in-flight marker and initializes it
    assert tasks.process_paper_session_task(str(sid)) == "initialized"
    assert client.get(tasks._inflight_key(str(sid))) is None


def test_cleanup_fails_orphaned_runs_and_purges_expired_sessions(clean_db: None) -> None:
    user_id = _user()
    run_id = _queued_run(user_id)
    with session_scope() as db:
        run = db.get_one(SimulationRun, run_id)
        run.status = RunStatus.RUNNING.value
        run.started_at = utcnow() - timedelta(hours=3)
        db.add(
            UserSession(
                user_id=user_id,
                token_hash=uuid.uuid4().hex * 2,
                expires_at=utcnow() - timedelta(days=30),
                last_seen_at=utcnow() - timedelta(days=30),
            )
        )
    result = tasks.cleanup_task()
    assert result["orphaned_backtests"] == 1 and result["expired_sessions"] >= 1
    with session_scope() as db:
        run = db.get_one(SimulationRun, run_id)
        assert run.status == "failed" and "stopped unexpectedly" in (run.error_message or "")
        assert db.scalar(select(UserSession).where(UserSession.expires_at < utcnow() - timedelta(days=7))) is None


def test_redis_rate_limiter_shares_counts_and_expires() -> None:
    client = redis.Redis.from_url(os.environ["TEST_REDIS_URL"])
    try:
        client.ping()
    except redis.RedisError:
        pytest.skip("Redis not reachable")
    limiter = RedisRateLimiter(client)
    key = f"test:{uuid.uuid4().hex}"
    results = [limiter.hit(key, 3, 60) for _ in range(4)]
    assert [allowed for allowed, _ in results] == [True, True, True, False]
    assert 0 < results[-1][1] <= 60
    limiter.reset(key)
    assert limiter.hit(key, 3, 60) == (True, 0)
    limiter.reset(key)
