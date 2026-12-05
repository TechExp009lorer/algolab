from __future__ import annotations

import csv
import io
from decimal import Decimal

from fastapi.testclient import TestClient

from tests.integration.conftest import API, run_backtest

SESSION = {
    "strategy_id": "sma_crossover",
    "params": {"fast_period": 3, "slow_period": 8},
    "instrument": "BTC-USD",
    "source": "simulated",
    "interval": "1m",
    "starting_capital": "10000",
}


def create(client: TestClient, **overrides: object) -> dict[str, object]:
    resp = client.post(f"{API}/paper-sessions", json={**SESSION, **overrides})
    assert resp.status_code == 201, resp.text
    body: dict[str, object] = resp.json()
    return body


def test_session_lifecycle_via_api(user_client: TestClient) -> None:
    created = create(user_client)
    sid = created["id"]
    assert created["status"] == "created" and created["is_synthetic_feed"] is True
    assert "SIMULATED" in str(created["feed_notice"])
    assert "No orders are ever sent" in str(created["disclaimer"])
    summary = user_client.get(f"{API}/portfolio/summary").json()
    assert Decimal(summary["available_cash"]) == Decimal("90000")
    assert Decimal(summary["reserved_in_sessions"]) == Decimal("10000")
    assert Decimal(summary["total_value"]) == Decimal("100000")

    assert user_client.post(f"{API}/paper-sessions/{sid}/pause").status_code == 409  # not running yet
    started = user_client.post(f"{API}/paper-sessions/{sid}/start")
    assert started.status_code == 200
    # inline mode: the first tick (warm-up) ran right after the response
    detail = user_client.get(f"{API}/paper-sessions/{sid}").json()
    assert detail["status"] == "running", detail
    assert detail["warmup_candles"] >= 8 and detail["last_processed_candle_ts"]
    assert detail["data_status"] == "fresh"
    assert user_client.post(f"{API}/paper-sessions/{sid}/start").status_code == 409

    paused = user_client.post(f"{API}/paper-sessions/{sid}/pause").json()
    assert paused["status"] == "paused" and paused["paused_at"]
    resumed = user_client.post(f"{API}/paper-sessions/{sid}/resume").json()
    assert resumed["status"] in ("running", "initializing")
    stopped = user_client.post(f"{API}/paper-sessions/{sid}/stop").json()
    assert stopped["status"] == "stopped" and stopped["account"]["capital_released"] is True
    assert user_client.post(f"{API}/paper-sessions/{sid}/stop").status_code == 409

    events = user_client.get(f"{API}/paper-sessions/{sid}/events", params={"page_size": 100}).json()
    types = {e["type"] for e in events["items"]}
    assert {
        "session_created",
        "session_started",
        "warmup_complete",
        "session_paused",
        "session_resumed",
        "session_stopped",
        "capital_released",
    } <= types
    after = user_client.get(f"{API}/portfolio/summary").json()
    assert Decimal(after["reserved_in_sessions"]) == 0
    assert Decimal(after["available_cash"]) == Decimal("100000") + Decimal(stopped["account"]["realized_pnl"])

    chart = user_client.get(f"{API}/paper-sessions/{sid}/chart").json()
    assert len(chart["candles"]) >= 8 and set(chart["indicators"]) == {"sma_fast", "sma_slow"}
    ledger = user_client.get(f"{API}/portfolio/ledger", params={"scope": "main"}).json()
    assert [e["type"] for e in ledger["items"]][:2] == ["release_in", "allocation_out"]


def test_session_validation_and_ownership(user_client: TestClient, other_client: TestClient) -> None:
    for overrides, fragment in (
        ({"source": "demo"}, "historical only"),
        ({"source": "alpaca", "instrument": "AAPL"}, "not configured"),
        ({"interval": "6h"}, "live sessions support"),
        ({"starting_capital": "150000"}, "Insufficient virtual cash"),
        ({"instrument": "AAPL"}, "does not provide AAPL"),
        ({"params": {"fast_period": 9, "slow_period": 3}}, "fast_period must be less than slow_period"),
    ):
        resp = user_client.post(f"{API}/paper-sessions", json={**SESSION, **overrides})
        assert resp.status_code in (409, 422), resp.text
        assert fragment in resp.json()["error"]["message"], (overrides, resp.text)
    sid = create(user_client)["id"]
    assert other_client.get(f"{API}/paper-sessions/{sid}").status_code == 404
    assert other_client.post(f"{API}/paper-sessions/{sid}/start").status_code == 404
    assert other_client.post(f"{API}/paper-sessions/{sid}/stop").status_code == 404
    assert other_client.get(f"{API}/paper-sessions/{sid}/stream").status_code == 404
    assert other_client.get(f"{API}/paper-sessions").json() == []


def test_sse_stream_sends_hello(user_client: TestClient) -> None:
    sid = create(user_client)["id"]
    with user_client.stream("GET", f"{API}/paper-sessions/{sid}/stream") as resp:
        assert resp.status_code == 200
        assert resp.headers["content-type"].startswith("text/event-stream")
        first = next(resp.iter_text())
        assert "event: hello" in first and sid in first


def test_virtual_account_reset_rules(user_client: TestClient) -> None:
    sid = create(user_client)["id"]
    blocked = user_client.post(f"{API}/me/virtual-account/reset", json={"initial_balance": "50000"})
    assert blocked.status_code == 409
    user_client.post(f"{API}/paper-sessions/{sid}/stop")
    ok = user_client.post(f"{API}/me/virtual-account/reset", json={"initial_balance": "50000"})
    assert ok.status_code == 200, ok.text
    summary = user_client.get(f"{API}/portfolio/summary").json()
    assert Decimal(summary["total_value"]) == Decimal("50000") and Decimal(summary["net_pnl"]) == 0


def test_trade_history_search_sort_export_and_dashboard(user_client: TestClient, other_client: TestClient) -> None:
    run_backtest(user_client)
    run_backtest(user_client, strategy_id="rsi_reversion", instrument="ETH-USD")
    page = user_client.get(f"{API}/trades", params={"page_size": 5}).json()
    assert page["total"] > 5 and len(page["items"]) == 5 and page["pages"] == -(-page["total"] // 5)
    first = page["items"][0]
    assert first["simulation_kind"] == "backtest" and first["strategy_name"]
    eth = user_client.get(f"{API}/trades", params={"q": "eth", "page_size": 200}).json()
    assert eth["total"] > 0 and {t["instrument"] for t in eth["items"]} == {"ETH-USD"}
    buys = user_client.get(
        f"{API}/trades", params={"side": "buy", "sort": "price", "order": "asc", "page_size": 200}
    ).json()
    prices = [Decimal(t["price"]) for t in buys["items"]]
    assert prices == sorted(prices) and {t["side"] for t in buys["items"]} == {"buy"}
    rsi = user_client.get(f"{API}/trades", params={"strategy_id": "rsi_reversion", "page_size": 200}).json()
    assert {t["strategy_id"] for t in rsi["items"]} == {"rsi_reversion"}
    export = user_client.get(f"{API}/trades/export.csv", params={"q": "eth"})
    rows = list(csv.DictReader(io.StringIO(export.text)))
    assert len(rows) == eth["total"] and {r["instrument"] for r in rows} == {"ETH-USD"}
    assert other_client.get(f"{API}/trades").json()["total"] == 0

    dashboard = user_client.get(f"{API}/dashboard").json()
    assert dashboard["backtests"]["completed"] == 2 and len(dashboard["recent_backtests"]) == 2
    assert Decimal(dashboard["portfolio"]["total_value"]) == Decimal("100000")
    assert len(dashboard["equity_curve"]) >= 1
    assert dashboard["portfolio"]["allocation"][0]["label"] == "Unallocated cash"
