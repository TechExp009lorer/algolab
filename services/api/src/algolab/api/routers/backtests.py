from __future__ import annotations

import json
import logging
import re
import uuid
from collections.abc import Callable
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Query, status
from fastapi.responses import Response, StreamingResponse
from sqlalchemy.orm import Session

from algolab.api.deps import CurrentUser, DbSession, RegistryDep, SettingsDep
from algolab.api.presenters import (
    backtest_detail,
    backtest_summary,
    candle_out,
    dataset_out,
    equity_out,
    markers_out,
    series_out,
    signals_out,
)
from algolab.api.schemas.backtests import (
    BacktestCreatedOut,
    BacktestDetailOut,
    BacktestSummaryOut,
    CompareItemOut,
    ComparePointOut,
    MetricsOut,
)
from algolab.api.schemas.common import ERROR_RESPONSES, PageOut, page_out, unix
from algolab.api.schemas.simulation import ChartOut, EquityOut, EventOut, FillOut, OrderOut, TradeOut
from algolab.api.schemas.strategies import SeriesSpecOut
from algolab.domain.enums import RunStatus
from algolab.models import SimulationRun
from algolab.services import backtests as svc
from algolab.services.errors import ConflictError, ServiceUnavailableError

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/backtests", tags=["backtests"], responses=ERROR_RESPONSES)


@router.post("", response_model=BacktestCreatedOut, status_code=status.HTTP_202_ACCEPTED, summary="Submit a backtest")
def create_backtest(
    req: svc.BacktestCreate,
    background: BackgroundTasks,
    db: DbSession,
    user: CurrentUser,
    registry: RegistryDep,
    settings: SettingsDep,
) -> BacktestCreatedOut:
    run = svc.create_backtest(db, user, req, registry, settings)
    db.commit()  # the worker must be able to see the row before the task is enqueued
    if settings.task_execution_mode == "inline":
        background.add_task(svc.execute_backtest, run.id)
        return BacktestCreatedOut(id=run.id, status=run.status)
    try:
        from algolab.worker.tasks import run_backtest_task

        result = run_backtest_task.apply_async(
            args=[str(run.id)],
            queue="backtests",
            retry=True,
            retry_policy={"max_retries": 2, "interval_start": 0, "interval_step": 0.5, "interval_max": 1},
        )
        run.celery_task_id = result.id
    except Exception as exc:
        logger.exception("could not enqueue backtest", extra={"run_id": str(run.id)})
        run.status = RunStatus.FAILED.value
        run.error_message = "The background job queue is unavailable; the backtest was not started"
        db.commit()
        raise ServiceUnavailableError("The background job queue (Redis) is unavailable. Try again shortly.") from exc
    return BacktestCreatedOut(id=run.id, status=run.status)


@router.get("", response_model=PageOut[BacktestSummaryOut], summary="Saved backtests (paginated, filterable)")
def list_backtests(
    db: DbSession,
    user: CurrentUser,
    page: int = Query(default=1, ge=1, le=10_000),
    page_size: int = Query(default=20, ge=1, le=100),
    status_filter: RunStatus | None = Query(default=None, alias="status"),
    strategy_id: str | None = Query(default=None, max_length=64),
    instrument: str | None = Query(default=None, max_length=32),
    q: str | None = Query(default=None, max_length=100),
    sort: Literal["created_at", "name", "return_pct", "net_pnl", "max_drawdown_pct", "win_rate_pct"] = "created_at",
    order: Literal["asc", "desc"] = "desc",
) -> dict[str, object]:
    result = svc.list_runs(
        db,
        user,
        page=page,
        page_size=page_size,
        status=status_filter.value if status_filter else None,
        strategy_id=strategy_id,
        symbol=instrument,
        q=q,
        sort=sort,
        order=order,
    )
    return page_out(result, [backtest_summary(r) for r in result.items])


@router.get("/compare", response_model=list[CompareItemOut], summary="Compare 2-6 completed backtests")
def compare(
    db: DbSession, user: CurrentUser, ids: list[uuid.UUID] = Query(min_length=2, max_length=6)
) -> list[CompareItemOut]:
    items = svc.compare_runs(db, user, ids)
    return [
        CompareItemOut(
            backtest=backtest_detail(db, item["run"]),
            curve=[
                ComparePointOut(
                    time=unix(ts),
                    strategy_return_pct=float(s),
                    benchmark_return_pct=float(b) if b is not None else None,
                )
                for ts, s, b in item["curve"]
            ],
        )
        for item in items
    ]


@router.get("/{run_id}", response_model=BacktestDetailOut, summary="Backtest settings, status, metrics and position")
def get_backtest(run_id: uuid.UUID, db: DbSession, user: CurrentUser) -> BacktestDetailOut:
    return backtest_detail(db, svc.get_run(db, user, run_id))


@router.get("/{run_id}/metrics", response_model=MetricsOut, summary="Performance metrics")
def get_metrics(run_id: uuid.UUID, db: DbSession, user: CurrentUser) -> MetricsOut:
    run = svc.get_run(db, user, run_id)
    if run.metrics is None:
        raise ConflictError(f"Metrics are not available (status: {run.status})")
    return MetricsOut.model_validate(run.metrics)


@router.get("/{run_id}/equity", response_model=EquityOut, summary="Equity, benchmark and drawdown series")
def get_equity(
    run_id: uuid.UUID, db: DbSession, user: CurrentUser, max_points: int = Query(default=2000, ge=50, le=20_000)
) -> EquityOut:
    run = svc.get_run(db, user, run_id)
    points, total = svc.equity_points(db, svc.require_account(db, run), max_points)
    return equity_out(points, total, run.starting_capital)


@router.get("/{run_id}/orders", response_model=PageOut[OrderOut], summary="Simulated orders (incl. rejected/expired)")
def get_orders(
    run_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
) -> dict[str, object]:
    run = svc.get_run(db, user, run_id)
    result = svc.orders_page(db, svc.require_account(db, run), page, page_size)
    return page_out(result, [OrderOut.model_validate(o) for o in result.items])


@router.get("/{run_id}/fills", response_model=PageOut[FillOut], summary="Executed fills")
def get_fills(
    run_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
) -> dict[str, object]:
    run = svc.get_run(db, user, run_id)
    result = svc.fills_page(db, svc.require_account(db, run), page, page_size)
    return page_out(result, [FillOut.model_validate(f) for f in result.items])


@router.get("/{run_id}/trades", response_model=PageOut[TradeOut], summary="Completed round-trip trades")
def get_trades(
    run_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    sort: Literal["seq", "entry_at", "exit_at", "net_pnl", "return_pct"] = "seq",
    order: Literal["asc", "desc"] = "asc",
) -> dict[str, object]:
    run = svc.get_run(db, user, run_id)
    result = svc.trades_page(db, svc.require_account(db, run), page, page_size, sort, order)
    return page_out(result, [TradeOut.model_validate(t) for t in result.items])


@router.get("/{run_id}/events", response_model=PageOut[EventOut], summary="Simulation event log")
def get_events(
    run_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=100, ge=1, le=200),
    types: list[str] | None = Query(default=None, max_length=20),
) -> dict[str, object]:
    run = svc.get_run(db, user, run_id)
    result = svc.events_page(db, svc.require_account(db, run), page, page_size, types)
    return page_out(result, [EventOut.model_validate(e) for e in result.items])


@router.get("/{run_id}/chart", response_model=ChartOut, summary="Candles, indicator overlays and fill markers")
def get_chart(run_id: uuid.UUID, db: DbSession, user: CurrentUser) -> ChartOut:
    run = svc.get_run(db, user, run_id)
    data = svc.chart_data(db, run)
    return ChartOut(
        candles=[candle_out(c) for c in data["candles"]],
        indicators=series_out(data["indicators"]),
        indicator_specs=[
            SeriesSpecOut(key=s.key, label=s.label, pane=s.pane, style=s.style, color=s.color)
            for s in data["indicator_specs"]
        ],
        markers=markers_out(data["fills"]),
        signals=signals_out(data["signals"]),
        params={k: float(v) for k, v in data["params"].items()},
        data_changed=data["data_changed"],
        dataset=dataset_out(run.dataset, run.instrument.symbol, user.id) if run.dataset else None,
    )


@router.post("/{run_id}/cancel", response_model=BacktestDetailOut, summary="Cancel a queued or running backtest")
def cancel(run_id: uuid.UUID, db: DbSession, user: CurrentUser) -> BacktestDetailOut:
    run = svc.cancel_run(db, user, run_id)
    if run.celery_task_id:
        try:
            from algolab.worker.celery_app import celery_app

            celery_app.control.revoke(run.celery_task_id)  # queued tasks are dropped; running ones see the flag
        except Exception:
            logger.warning("could not revoke celery task", extra={"run_id": str(run_id)})
    db.flush()
    return backtest_detail(db, run)


@router.delete("/{run_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a saved backtest")
def delete(run_id: uuid.UUID, db: DbSession, user: CurrentUser) -> Response:
    svc.delete_run(db, user, run_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


EXPORTS: dict[str, tuple[str, Callable[[Session, SimulationRun], svc.CsvExport]]] = {
    "trades.csv": ("text/csv", svc.export_trades_csv),
    "round-trips.csv": ("text/csv", svc.export_round_trips_csv),
    "equity.csv": ("text/csv", svc.export_equity_csv),
    "metrics.csv": ("text/csv", svc.export_metrics_csv),
}


@router.get(
    "/{run_id}/export/{kind}",
    summary="Download results: trades.csv, round-trips.csv, equity.csv, metrics.csv or summary.json",
    responses={200: {"content": {"text/csv": {}, "application/json": {}}}},
)
def export(
    run_id: uuid.UUID,
    kind: Literal["trades.csv", "round-trips.csv", "equity.csv", "metrics.csv", "summary.json"],
    db: DbSession,
    user: CurrentUser,
) -> Response:
    run = svc.get_run(db, user, run_id)
    if run.status != RunStatus.COMPLETED.value:
        raise ConflictError(f"Exports are available for completed backtests only (status: {run.status})")
    safe_name = re.sub(r"[^A-Za-z0-9._-]+", "-", f"algolab-{run.instrument.symbol}-{run.strategy_id}-{str(run.id)[:8]}")
    if kind == "summary.json":
        body = json.dumps(svc.summary_document(db, run), indent=2)
        return Response(
            body,
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="{safe_name}-summary.json"'},
        )
    media_type, producer = EXPORTS[kind]
    data = producer(db, run)  # loaded now, inside the request-scoped session
    return StreamingResponse(
        svc.csv_lines(data),
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{safe_name}-{kind}"'},
    )
