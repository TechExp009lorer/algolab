"""Celery application.

Queues / responsibilities (each can run in a separate worker process, see docker-compose.yml):

* ``backtests``  — CPU-bound historical simulations (``worker`` service)
* ``paper``      — live paper-trading session ticks (``paper-worker`` service)
* ``marketdata`` — provider health checks / market-data ingestion (``paper-worker`` service)
* ``default``    — housekeeping (portfolio snapshots, cleanup)

``celery beat`` (``scheduler`` service) only *schedules* work; it never executes simulations. It runs
``HeartbeatScheduler`` so its container healthcheck can detect a wedged scheduler loop.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from celery import Celery
from celery.beat import PersistentScheduler
from celery.signals import setup_logging

from algolab.config import get_settings
from algolab.logging_config import configure_logging

settings = get_settings()

celery_app = Celery("algolab", broker=settings.celery_broker_url, include=["algolab.worker.tasks"])
celery_app.conf.update(
    task_default_queue="default",
    task_routes={
        "algolab.backtests.*": {"queue": "backtests"},
        "algolab.paper.*": {"queue": "paper"},
        "algolab.marketdata.*": {"queue": "marketdata"},
        "algolab.maintenance.*": {"queue": "default"},
    },
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_ignore_result=True,
    broker_connection_retry_on_startup=True,
    broker_transport_options={"visibility_timeout": 3600},
    timezone="UTC",
    enable_utc=True,
    worker_hijack_root_logger=False,
    beat_scheduler="algolab.worker.celery_app:HeartbeatScheduler",
    # wake up at least this often (heartbeat cadence) even if no entry is due sooner
    beat_max_loop_interval=30,
    beat_schedule={
        "paper-dispatch": {
            "task": "algolab.paper.dispatch_ticks",
            "schedule": float(settings.paper_tick_seconds),
            "options": {"expires": settings.paper_tick_seconds * 2},
        },
        "portfolio-snapshots": {
            "task": "algolab.maintenance.snapshot_portfolios",
            "schedule": 300.0,
            "options": {"expires": 240},
        },
        "provider-status": {
            "task": "algolab.marketdata.refresh_provider_status",
            "schedule": 60.0,
            "options": {"expires": 50},
        },
        "maintenance": {
            "task": "algolab.maintenance.cleanup",
            "schedule": 3600.0,
            "options": {"expires": 3000},
        },
    },
)


class HeartbeatScheduler(PersistentScheduler):
    """Persistent beat scheduler that touches a heartbeat file on every loop iteration.

    Beat's process can stay alive while its loop is stuck (e.g. blocked on the broker); the
    ``scheduler`` healthcheck (``python -m algolab.cli scheduler-health``) fails once the heartbeat is
    older than a few loop intervals (``beat_max_loop_interval``).
    """

    def __init__(self, *args: Any, heartbeat_file: Path | None = None, **kwargs: Any) -> None:
        self.heartbeat_file = heartbeat_file or settings.beat_heartbeat_file
        super().__init__(*args, **kwargs)

    def tick(self, *args: Any, **kwargs: Any) -> float:
        self.heartbeat_file.touch()
        interval: float = super().tick(*args, **kwargs)
        return interval


@setup_logging.connect
def _configure_logging(**_: object) -> None:
    configure_logging(settings.log_level, settings.log_json)
    logging.getLogger("celery").setLevel(settings.log_level.upper())
