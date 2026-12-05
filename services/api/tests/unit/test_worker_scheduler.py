"""Celery beat heartbeat scheduler and the ``scheduler-health`` container healthcheck."""

from __future__ import annotations

import os
import time
from pathlib import Path

import pytest
from celery.beat import PersistentScheduler, Service

from algolab.cli import main
from algolab.worker.celery_app import HeartbeatScheduler, celery_app


def test_beat_command_resolves_the_heartbeat_scheduler(tmp_path: Path) -> None:
    # mirrors `celery beat`: apps.beat.Beat reads `beat_scheduler` and hands it to beat.Service
    beat = celery_app.Beat(schedule=str(tmp_path / "schedule"))
    service = Service(app=celery_app, scheduler_cls=beat.scheduler_cls, schedule_filename=beat.schedule)
    assert isinstance(service.get_scheduler(lazy=True), HeartbeatScheduler)
    # the loop wakes often enough for the healthcheck's 120 s limit
    assert 0 < celery_app.conf.beat_max_loop_interval <= 60


def test_every_tick_touches_the_heartbeat(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    heartbeat = tmp_path / "heartbeat"
    monkeypatch.setattr(PersistentScheduler, "tick", lambda self, *a, **k: 12.5)  # no broker involved
    scheduler = HeartbeatScheduler(app=celery_app, lazy=True, heartbeat_file=heartbeat)
    assert scheduler.tick() == 12.5  # the parent's sleep interval is passed through
    old = time.time() - 600
    os.utime(heartbeat, (old, old))
    scheduler.tick()
    assert heartbeat.stat().st_mtime > old + 500


def test_scheduler_health_command(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    heartbeat = tmp_path / "heartbeat"
    args = ["scheduler-health", "--heartbeat-file", str(heartbeat), "--max-age", "60"]
    assert main(args) == 1
    assert "no scheduler heartbeat" in capsys.readouterr().err
    heartbeat.touch()
    assert main(args) == 0
    assert "healthy" in capsys.readouterr().out
    stale = time.time() - 300
    os.utime(heartbeat, (stale, stale))
    assert main(args) == 1
    assert "limit 60.0s" in capsys.readouterr().err
