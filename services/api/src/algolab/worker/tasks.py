"""Celery task definitions (thin wrappers around the service layer)."""

from __future__ import annotations

import contextlib
import logging
import uuid
from datetime import timedelta
from typing import Any, cast

import redis
from celery.exceptions import SoftTimeLimitExceeded
from sqlalchemy import CursorResult, delete, select, update

from algolab.config import get_settings
from algolab.db.session import session_scope
from algolab.domain.enums import RunStatus
from algolab.domain.intervals import utcnow
from algolab.models import SimulationRun, UserSession
from algolab.services import backtests, paper
from algolab.services.provider_status import refresh_all_statuses
from algolab.worker.celery_app import celery_app

logger = logging.getLogger(__name__)
settings = get_settings()


@celery_app.task(
    name="algolab.backtests.run",
    soft_time_limit=settings.backtest_timeout_seconds,
    time_limit=settings.backtest_timeout_seconds + 30,
)
def run_backtest_task(run_id: str) -> str:
    # execute_backtest handles SoftTimeLimitExceeded itself (marks the run failed with a clear message)
    return backtests.execute_backtest(uuid.UUID(run_id))


@celery_app.task(name="algolab.marketdata.refresh_provider_status", soft_time_limit=45)
def refresh_provider_status_task() -> dict[str, str]:
    return {s.source: s.state for s in refresh_all_statuses()}


@celery_app.task(name="algolab.maintenance.cleanup", soft_time_limit=120)
def cleanup_task() -> dict[str, int]:
    """Expire stale sessions and fail backtests orphaned by a crashed worker."""
    now = utcnow()
    with session_scope() as db:
        result = cast(
            CursorResult[Any],
            db.execute(delete(UserSession).where(UserSession.expires_at < now - timedelta(days=7))),
        )
        expired = result.rowcount
        cutoff = now - timedelta(seconds=settings.backtest_timeout_seconds * 2 + 120)
        stuck_ids = list(
            db.scalars(
                select(SimulationRun.id).where(
                    SimulationRun.status == RunStatus.RUNNING.value, SimulationRun.started_at < cutoff
                )
            )
        )
        if stuck_ids:
            db.execute(
                update(SimulationRun)
                .where(SimulationRun.id.in_(stuck_ids))
                .values(
                    status=RunStatus.FAILED.value,
                    error_message="The worker processing this backtest stopped unexpectedly",
                    completed_at=now,
                )
            )
    if stuck_ids:
        logger.warning("failed orphaned backtests", extra={"count": len(stuck_ids)})
    return {"expired_sessions": int(expired or 0), "orphaned_backtests": len(stuck_ids)}


# ------------------------------------------------------------------------------------------------
# live paper trading
# ------------------------------------------------------------------------------------------------


def _inflight_key(session_id: str) -> str:
    return f"algolab:paper:inflight:{session_id}"


@celery_app.task(name="algolab.paper.dispatch_ticks", soft_time_limit=30)
def dispatch_paper_ticks_task() -> int:
    """Scheduled by beat: enqueue one processing task per due session (skipping ones still in flight)."""
    with session_scope() as db:
        ids = paper.due_session_ids(db)
    client = _redis()
    enqueued = 0
    for sid in ids:
        try:
            if not client.set(_inflight_key(str(sid)), "1", nx=True, ex=max(settings.paper_tick_seconds * 4, 60)):
                continue
        except redis.RedisError:
            pass  # correctness does not depend on this guard (row locks + idempotency keys)
        process_paper_session_task.apply_async(args=[str(sid)], expires=settings.paper_tick_seconds * 3)
        enqueued += 1
    return enqueued


@celery_app.task(name="algolab.paper.process_session", soft_time_limit=90, time_limit=120)
def process_paper_session_task(session_id: str) -> str:
    try:
        outcome = paper.process_session(uuid.UUID(session_id))
        return outcome.action
    except SoftTimeLimitExceeded:
        logger.warning("paper tick exceeded its time limit", extra={"session_id": session_id})
        return "timeout"
    finally:
        with contextlib.suppress(redis.RedisError):
            _redis().delete(_inflight_key(session_id))


@celery_app.task(name="algolab.maintenance.snapshot_portfolios", soft_time_limit=120)
def snapshot_portfolios_task() -> int:
    return paper.snapshot_all_portfolios()


def _redis() -> redis.Redis:
    return redis.Redis.from_url(settings.redis_url, socket_connect_timeout=1.0, socket_timeout=2.0)
