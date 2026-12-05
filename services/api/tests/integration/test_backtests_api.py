from __future__ import annotations

import csv
import io
import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from itertools import pairwise

import pytest
from fastapi.testclient import TestClient

from tests.fakes import FakeProvider
from tests.integration.conftest import API, demo_backtest, run_backtest


def test_demo_backtest_end_to_end(user_client: TestClient) -> None:
    detail = run_backtest(user_client)
    assert detail["status"] == "completed", detail.get("error_message")
    assert detail["is_demo_data"] is True and detail["dataset"]["is_demo"] is True
    m = detail["metrics"]
    assert m["starting_capital"] == "10000"
    # identity: net P&L = realized + unrealized
    assert Decimal(m["net_pnl"]) == Decimal(m["realized_pnl"]) + Decimal(m["unrealized_pnl"])
    assert Decimal(m["ending_equity"]) - Decimal("10000") == Decimal(m["net_pnl"])
    assert m["closed_trades"] > 0 and m["fills_total"] >= 2 * m["closed_trades"]
    assert Decimal(m["total_fees"]) > 0
    assert m["benchmark_status"] == "ok"
    assert detail["data_fingerprint"] and detail["warmup_candles"] == 50
    rid = detail["id"]

    # fills / orders / trades with pagination
    fills = user_client.get(f"{API}/backtests/{rid}/fills", params={"page_size": 200}).json()
    assert fills["total"] == m["fills_total"]
    sides = [f["side"] for f in fills["items"]]
    assert sides[0] == "buy" and all(a != b for a, b in pairwise(sides))
    page2 = user_client.get(f"{API}/backtests/{rid}/trades", params={"page": 2, "page_size": 3}).json()
    assert page2["page"] == 2 and page2["page_size"] == 3 and page2["total"] == m["closed_trades"]
    assert page2["pages"] == -(-m["closed_trades"] // 3)
    by_pnl = user_client.get(f"{API}/backtests/{rid}/trades", params={"sort": "net_pnl", "order": "desc"}).json()
    pnls = [Decimal(t["net_pnl"]) for t in by_pnl["items"]]
    assert pnls == sorted(pnls, reverse=True)
    orders = user_client.get(f"{API}/backtests/{rid}/orders", params={"page_size": 200}).json()
    assert orders["total"] == m["orders_total"]

    # every fill happens strictly after its order's decision (next-candle execution)
    order_by_id = {o["id"]: o for o in orders["items"]}
    for f in fills["items"]:
        decision = datetime.fromisoformat(order_by_id[f["order_id"]]["decision_at"])
        assert datetime.fromisoformat(f["filled_at"]) >= decision

    # chart markers are exactly the fills
    chart = user_client.get(f"{API}/backtests/{rid}/chart").json()
    assert len(chart["candles"]) == detail["window_candles"]
    assert set(chart["indicators"]) == {"sma_fast", "sma_slow"}
    assert [(mk["time"], mk["side"], mk["price"]) for mk in chart["markers"]] == [
        (int(datetime.fromisoformat(f["filled_at"]).timestamp()), f["side"], f["price"]) for f in fills["items"]
    ]
    candle_times = {c["time"] for c in chart["candles"]}
    assert all(mk["time"] in candle_times for mk in chart["markers"])  # markers sit on execution candles

    # equity series
    equity = user_client.get(f"{API}/backtests/{rid}/equity").json()
    assert equity["total_points"] == detail["window_candles"]
    assert equity["points"][-1]["equity"] == pytest.approx(float(m["ending_equity"]))

    # events include signals and fills
    events = user_client.get(f"{API}/backtests/{rid}/events", params={"types": ["order_filled"]}).json()
    assert events["total"] == m["fills_total"]


def test_exports_contain_saved_results(user_client: TestClient) -> None:
    detail = run_backtest(user_client)
    rid, m = detail["id"], detail["metrics"]
    trades = user_client.get(f"{API}/backtests/{rid}/export/trades.csv")
    assert trades.status_code == 200 and trades.headers["content-type"].startswith("text/csv")
    assert "attachment" in trades.headers["content-disposition"]
    rows = list(csv.DictReader(io.StringIO(trades.text)))
    assert len(rows) == m["fills_total"]
    assert {r["instrument"] for r in rows} == {"BTC-USD"}
    realized = sum(Decimal(r["realized_pnl"]) for r in rows if r["realized_pnl"])
    assert realized == Decimal(m["realized_pnl"])

    equity = list(csv.DictReader(io.StringIO(user_client.get(f"{API}/backtests/{rid}/export/equity.csv").text)))
    assert len(equity) == detail["window_candles"]
    metrics = dict(csv.reader(io.StringIO(user_client.get(f"{API}/backtests/{rid}/export/metrics.csv").text)))
    assert Decimal(metrics["net_pnl"]) == Decimal(m["net_pnl"])
    round_trips = list(
        csv.DictReader(io.StringIO(user_client.get(f"{API}/backtests/{rid}/export/round-trips.csv").text))
    )
    assert len(round_trips) == m["closed_trades"]

    summary = user_client.get(f"{API}/backtests/{rid}/export/summary.json")
    doc = json.loads(summary.text)
    assert doc["settings"]["strategy_id"] == "sma_crossover"
    assert doc["settings"]["params"] == {"fast_period": 20, "slow_period": 50}
    assert doc["market_data"]["fingerprint_sha256"] == detail["data_fingerprint"]
    assert doc["market_data"]["is_synthetic_demo_data"] is True
    assert "educational" in doc["disclaimer"]
    assert user_client.get(f"{API}/backtests/{rid}/export/secrets.txt").status_code == 422


def test_deterministic_replay_via_api(user_client: TestClient) -> None:
    a = run_backtest(user_client, strategy_id="macd_crossover")
    b = run_backtest(user_client, strategy_id="macd_crossover")
    assert a["data_fingerprint"] == b["data_fingerprint"]
    assert a["metrics"] == b["metrics"]
    fa = user_client.get(f"{API}/backtests/{a['id']}/fills", params={"page_size": 200}).json()["items"]
    fb = user_client.get(f"{API}/backtests/{b['id']}/fills", params={"page_size": 200}).json()["items"]

    def strip(items: list[dict[str, object]]) -> list[dict[str, object]]:
        return [{k: v for k, v in f.items() if k not in ("id", "order_id")} for f in items]

    assert strip(fa) == strip(fb)


@pytest.mark.parametrize(
    ("strategy_id", "params", "panes"),
    [
        ("rsi_reversion", {"period": 14, "oversold": 30, "overbought": 70}, {"rsi"}),
        (
            "macd_crossover",
            {"fast_period": 12, "slow_period": 26, "signal_period": 9},
            {"macd", "macd_signal", "macd_hist"},
        ),
    ],
)
def test_rsi_and_macd_backtests(
    user_client: TestClient, strategy_id: str, params: dict[str, float], panes: set[str]
) -> None:
    detail = run_backtest(user_client, strategy_id=strategy_id, params=params, instrument="ETH-USD")
    assert detail["status"] == "completed"
    assert detail["metrics"]["fills_total"] > 0
    chart = user_client.get(f"{API}/backtests/{detail['id']}/chart").json()
    assert set(chart["indicators"]) == panes
    assert {s["pane"] for s in chart["indicator_specs"]} == ({"rsi"} if strategy_id == "rsi_reversion" else {"macd"})


@pytest.mark.parametrize(
    ("overrides", "status", "fragment"),
    [
        ({"params": {"fast_period": 60, "slow_period": 20}}, 422, "fast_period must be less than slow_period"),
        ({"start_date": "2024-02-01", "end_date": "2024-01-01"}, 422, "end_date must be on or after start_date"),
        ({"end_date": (datetime.now(tz=UTC).date() + timedelta(days=5)).isoformat()}, 422, "future"),
        ({"instrument": "DOGE-USD"}, 404, "Unknown instrument"),
        ({"source": "alpaca"}, 422, "does not provide BTC-USD"),
        ({"interval": "15m"}, 422, "No DEMO DATA"),
        ({"starting_capital": "5"}, 422, "greater than or equal to 100"),
        ({"allocation_pct": "150"}, 422, "less than or equal to 100"),
        ({"fee_bps": "-1"}, 422, "greater than or equal to 0"),
        ({"strategy_id": "nope"}, 422, "Unknown strategy"),
        ({"source": "coinbase", "interval": "1m", "start_date": "2020-01-01"}, 422, "maximum is"),
    ],
)
def test_backtest_validation(user_client: TestClient, overrides: dict[str, object], status: int, fragment: str) -> None:
    resp = user_client.post(f"{API}/backtests", json=demo_backtest(**overrides))
    assert resp.status_code == status, resp.text
    assert fragment in resp.json()["error"]["message"]


def test_users_cannot_access_each_others_backtests(user_client: TestClient, other_client: TestClient) -> None:
    rid = run_backtest(user_client)["id"]
    for path in ("", "/chart", "/fills", "/trades", "/equity", "/export/trades.csv", "/metrics"):
        assert other_client.get(f"{API}/backtests/{rid}{path}").status_code == 404, path
    assert other_client.delete(f"{API}/backtests/{rid}").status_code == 404
    assert other_client.post(f"{API}/backtests/{rid}/cancel").status_code == 404
    assert other_client.get(f"{API}/backtests").json()["total"] == 0
    assert user_client.get(f"{API}/backtests").json()["total"] == 1


def test_list_filter_sort_compare_cancel_delete(user_client: TestClient) -> None:
    a = run_backtest(user_client, name="Alpha run")
    b = run_backtest(user_client, strategy_id="rsi_reversion", name="Beta run")
    listing = user_client.get(f"{API}/backtests", params={"sort": "return_pct", "order": "desc"}).json()
    returns = [Decimal(i["return_pct"]) for i in listing["items"]]
    assert returns == sorted(returns, reverse=True)
    filtered = user_client.get(f"{API}/backtests", params={"strategy_id": "rsi_reversion"}).json()
    assert [i["id"] for i in filtered["items"]] == [b["id"]]
    searched = user_client.get(f"{API}/backtests", params={"q": "alpha"}).json()
    assert [i["id"] for i in searched["items"]] == [a["id"]]

    compare = user_client.get(f"{API}/backtests/compare", params=[("ids", a["id"]), ("ids", b["id"])])
    assert compare.status_code == 200
    items = compare.json()
    assert [i["backtest"]["id"] for i in items] == [a["id"], b["id"]]
    assert all(len(i["curve"]) > 10 for i in items)
    assert user_client.get(f"{API}/backtests/compare", params=[("ids", a["id"])]).status_code == 422

    assert user_client.post(f"{API}/backtests/{a['id']}/cancel").status_code == 409  # already completed
    assert user_client.delete(f"{API}/backtests/{a['id']}").status_code == 204
    assert user_client.get(f"{API}/backtests/{a['id']}").status_code == 404


def test_provider_backtest_uses_cache(user_client: TestClient, fake_coinbase: FakeProvider) -> None:
    end = (datetime.now(tz=UTC) - timedelta(days=2)).date()
    start = end - timedelta(days=20)
    body = {
        "source": "coinbase",
        "interval": "1h",
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "params": {"fast_period": 5, "slow_period": 20},
    }
    first = run_backtest(user_client, **body)
    assert first["status"] == "completed", first.get("error_message")
    calls_after_first = len(fake_coinbase.calls)
    assert calls_after_first >= 1
    second = run_backtest(user_client, **body)
    assert second["status"] == "completed"
    assert len(fake_coinbase.calls) == calls_after_first  # served from the Postgres cache
    assert first["data_fingerprint"] == second["data_fingerprint"]
    assert first["metrics"] == second["metrics"]
    assert first["dataset"]["kind"] == "provider_cache" and first["is_demo_data"] is False


def test_provider_outage_fails_cleanly(user_client: TestClient, fake_coinbase: FakeProvider) -> None:
    fake_coinbase.fail = True
    end = (datetime.now(tz=UTC) - timedelta(days=2)).date()
    detail = run_backtest(
        user_client,
        source="coinbase",
        interval="1h",
        start_date=(end - timedelta(days=5)).isoformat(),
        end_date=end.isoformat(),
    )
    assert detail["status"] == "failed"
    assert "fake provider is down" in detail["error_message"]
    assert detail["metrics"] is None
