"""Test configuration.

Unit tests need nothing external. Integration tests (``tests/integration``) need PostgreSQL and run
only when ``TEST_DATABASE_URL`` is set (``make test-api`` / CI set it). They never touch the
development database: ``DATABASE_URL`` is forced to the test database before any app module loads.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

import pytest

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")
os.environ["ENVIRONMENT"] = "test"
os.environ["DATABASE_URL"] = TEST_DATABASE_URL or "postgresql+psycopg://disabled:disabled@127.0.0.1:9/disabled"
os.environ.setdefault("TEST_REDIS_URL", "redis://127.0.0.1:6390/15")
os.environ["REDIS_URL"] = os.environ["TEST_REDIS_URL"]
os.environ["CELERY_BROKER_URL"] = os.environ["TEST_REDIS_URL"]
os.environ["TASK_EXECUTION_MODE"] = "inline"
os.environ["RATE_LIMIT_BACKEND"] = "memory"
os.environ["LOG_JSON"] = "false"
os.environ["LOG_LEVEL"] = "WARNING"
os.environ["ENABLE_SIMULATED_FEED"] = "true"
os.environ["SSE_MAX_STREAM_SECONDS"] = "1"
os.environ.pop("ALPACA_API_KEY_ID", None)
os.environ.pop("ALPACA_API_SECRET_KEY", None)

API_ROOT = Path(__file__).resolve().parents[1]


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    skip = pytest.mark.skip(reason="set TEST_DATABASE_URL to run integration tests")
    for item in items:
        if "/integration/" in str(item.fspath).replace("\\", "/"):
            item.add_marker(pytest.mark.integration)
            if not TEST_DATABASE_URL:
                item.add_marker(skip)


@pytest.fixture(scope="session")
def migrated_db() -> None:
    from alembic import command
    from alembic.config import Config

    cfg = Config(str(API_ROOT / "alembic.ini"))
    command.upgrade(cfg, "head")
    from algolab.services.seed import seed_reference_data

    seed_reference_data(load_demo=True)


CLEANUP_SQL = (
    "DELETE FROM simulation_runs",
    "DELETE FROM paper_trading_sessions",
    "DELETE FROM virtual_accounts",
    "DELETE FROM users",
    "DELETE FROM market_datasets WHERE kind <> 'demo_fixture'",
)


@pytest.fixture
def clean_db(migrated_db: None) -> Iterator[None]:
    yield
    from sqlalchemy import text

    from algolab.db.session import get_engine

    with get_engine().begin() as conn:
        for statement in CLEANUP_SQL:
            conn.execute(text(statement))
