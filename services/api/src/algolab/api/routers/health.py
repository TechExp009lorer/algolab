from __future__ import annotations

import time
from typing import Any

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from sqlalchemy import text

from algolab import __version__
from algolab.api.deps import DbSession, SettingsDep, get_redis

router = APIRouter(tags=["health"])


@router.get("/health/live", summary="Liveness probe (process is up)")
def live() -> dict[str, str]:
    return {"status": "ok", "version": __version__}


@router.get("/health/ready", summary="Readiness probe (database, migrations and Redis reachable)")
def ready(db: DbSession, settings: SettingsDep) -> JSONResponse:
    checks: dict[str, Any] = {}
    healthy = True
    started = time.perf_counter()
    try:
        db.execute(text("SELECT 1"))
        version = db.execute(text("SELECT version_num FROM alembic_version")).scalar()
        checks["database"] = {"ok": True, "migration": version}
    except Exception as exc:
        healthy = False
        checks["database"] = {"ok": False, "error": type(exc).__name__}
    try:
        get_redis(settings).ping()
        checks["redis"] = {"ok": True}
    except Exception as exc:
        healthy = False
        checks["redis"] = {"ok": False, "error": type(exc).__name__}
    checks["latency_ms"] = round((time.perf_counter() - started) * 1000, 1)
    return JSONResponse(
        {"status": "ok" if healthy else "degraded", "checks": checks}, status_code=200 if healthy else 503
    )


@router.get("/health/workers", summary="Celery worker heartbeat (which queues are being consumed)")
def workers() -> JSONResponse:
    from algolab.worker.celery_app import celery_app

    try:
        inspector = celery_app.control.inspect(timeout=1.5)
        ping = inspector.ping() or {}
        queues = inspector.active_queues() or {}
    except Exception as exc:
        return JSONResponse({"status": "down", "error": type(exc).__name__, "workers": []}, status_code=503)
    workers_out = [{"name": name, "queues": sorted(q["name"] for q in queues.get(name, []))} for name in sorted(ping)]
    consumed = {q for w in workers_out for q in w["queues"]}
    required = {"backtests", "paper", "marketdata", "default"}
    status = "ok" if required <= consumed else ("degraded" if workers_out else "down")
    return JSONResponse(
        {"status": status, "workers": workers_out, "missing_queues": sorted(required - consumed)},
        status_code=200 if status == "ok" else 503,
    )
