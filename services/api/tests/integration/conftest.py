from __future__ import annotations

import uuid
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from tests.fakes import FakeProvider

API = "/api/v1"
PASSWORD = "Password123"


@pytest.fixture
def fake_coinbase() -> FakeProvider:
    return FakeProvider(provider_id="coinbase")


@pytest.fixture
def app(clean_db: None, fake_coinbase: FakeProvider) -> Iterator[FastAPI]:
    from algolab.api.app import create_app
    from algolab.config import get_settings
    from algolab.marketdata.alpaca import AlpacaProvider
    from algolab.marketdata.demo import DemoDataProvider
    from algolab.marketdata.registry import ProviderRegistry, set_registry
    from algolab.marketdata.simulated import SimulatedFeedProvider

    set_registry(
        ProviderRegistry(
            get_settings(),
            providers={
                "coinbase": fake_coinbase,
                "alpaca": AlpacaProvider(get_settings()),  # unconfigured, as on a fresh install
                "demo": DemoDataProvider(),
                "simulated": SimulatedFeedProvider(),
            },
        )
    )
    from algolab.api import deps

    deps._memory_limiter.clear()
    yield create_app()
    set_registry(None)


def register(client: TestClient, email: str | None = None, password: str = PASSWORD) -> dict[str, Any]:
    email = email or f"user-{uuid.uuid4().hex[:10]}@example.com"
    resp = client.post(f"{API}/auth/register", json={"email": email, "password": password, "display_name": "Tester"})
    assert resp.status_code == 201, resp.text
    body: dict[str, Any] = resp.json()
    client.headers["X-CSRF-Token"] = body["csrf_token"]
    return body


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app) as c:
        yield c


@pytest.fixture
def user_client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app) as c:
        register(c)
        yield c


@pytest.fixture
def other_client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app) as c:
        register(c)
        yield c


def demo_backtest(**overrides: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "strategy_id": "sma_crossover",
        "params": {},
        "instrument": "BTC-USD",
        "source": "demo",
        "interval": "1d",
        "start_date": "2022-01-01",
        "end_date": "2024-12-31",
        "starting_capital": "10000",
        "allocation_pct": "100",
        "fee_bps": "10",
        "slippage_bps": "5",
    }
    body.update(overrides)
    return body


def run_backtest(client: TestClient, **overrides: Any) -> dict[str, Any]:
    resp = client.post(f"{API}/backtests", json=demo_backtest(**overrides))
    assert resp.status_code == 202, resp.text
    detail = client.get(f"{API}/backtests/{resp.json()['id']}")
    assert detail.status_code == 200
    body: dict[str, Any] = detail.json()
    return body
