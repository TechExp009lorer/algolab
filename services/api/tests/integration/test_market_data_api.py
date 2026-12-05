from __future__ import annotations

from fastapi.testclient import TestClient

from tests.integration.conftest import API, run_backtest

CSV_OK = """timestamp,open,high,low,close,volume
2024-01-01,100,110,95,105,1000
2024-01-02,105,112,101,110,900
2024-01-02,105,112,101,110,900
2024-01-03,110,111,90,92,1500
2024-01-04,92,99,91,98,800
2024-01-05,98,97,96,96,10
2024-01-07,96,100,95,99,500
not-a-date,1,1,1,1,1
"""


def _csv_rows(n: int) -> str:
    lines = ["date,open,high,low,close,volume"]
    price = 100.0
    for i in range(n):
        day = f"2023-{1 + i // 28:02d}-{1 + i % 28:02d}"
        nxt = price * (1.03 if (i // 7) % 2 == 0 else 0.97)
        lines.append(f"{day},{price:.2f},{max(price, nxt) + 1:.2f},{min(price, nxt) - 1:.2f},{nxt:.2f},100")
        price = nxt
    return "\n".join(lines) + "\n"


def test_instruments_and_sources(user_client: TestClient) -> None:
    instruments = user_client.get(f"{API}/instruments").json()
    symbols = [i["symbol"] for i in instruments]
    assert symbols == ["BTC-USD", "ETH-USD", "AAPL", "MSFT", "NVDA", "TSLA", "AMZN"]
    btc = instruments[0]
    assert btc["quantity_increment"] == "0.00000001" and btc["price_increment"] == "0.01"
    assert {s["source_id"] for s in btc["sources"]} >= {"demo", "coinbase", "simulated"}
    sources = {s["id"]: s for s in user_client.get(f"{API}/market-data/sources").json()}
    assert sources["demo"]["is_synthetic"] is True and sources["demo"]["supports_live"] is False
    assert sources["simulated"]["is_synthetic"] is True


def test_demo_datasets_and_candles(user_client: TestClient) -> None:
    datasets = user_client.get(f"{API}/market-data/datasets", params={"instrument": "BTC-USD", "interval": "1d"}).json()
    demo = [d for d in datasets if d["is_demo"]]
    assert len(demo) == 1 and demo[0]["label"].startswith("DEMO DATA")
    candles = user_client.get(
        f"{API}/market-data/candles",
        params={
            "instrument": "BTC-USD",
            "source": "demo",
            "interval": "1d",
            "start_date": "2024-01-01",
            "end_date": "2024-01-31",
        },
    ).json()
    assert len(candles["candles"]) == 31 and candles["is_synthetic"] is True
    times = [c["time"] for c in candles["candles"]]
    assert times == sorted(times) and len(set(times)) == len(times)


def test_csv_import_report_and_ownership(user_client: TestClient, other_client: TestClient) -> None:
    resp = user_client.post(
        f"{API}/market-data/datasets/import",
        files={"file": ("prices.csv", CSV_OK, "text/csv")},
        data={"instrument": "AAPL", "interval": "1d", "label": "My AAPL"},
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    report = body["report"]
    assert body["dataset"]["owned"] is True and body["dataset"]["label"] == "My AAPL"
    assert report["duplicates_removed"] == 1
    reasons = " | ".join(r["reason"] for r in report["rejected"])
    assert "line 9" in reasons  # unparsable timestamp
    assert "high is below open/close" in reasons  # 2024-01-05 row
    assert body["dataset"]["candle_count"] == 5
    # 2024-01-05 rejected and 2024-01-06 is a Saturday: gap report counts the missing trading day (Jan 5)
    assert report["total_missing_candles"] == 1
    dsid = body["dataset"]["id"]
    assert all(d["id"] != dsid for d in other_client.get(f"{API}/market-data/datasets").json())
    assert other_client.delete(f"{API}/market-data/datasets/{dsid}").status_code == 404
    assert user_client.delete(f"{API}/market-data/datasets/{dsid}").status_code == 204


def test_csv_dataset_backtest_and_delete_protection(user_client: TestClient, other_client: TestClient) -> None:
    resp = user_client.post(
        f"{API}/market-data/datasets/import",
        files={"file": ("aapl.csv", _csv_rows(200), "text/csv")},
        data={"instrument": "AAPL", "interval": "1d"},
    )
    assert resp.status_code == 201, resp.text
    dsid = resp.json()["dataset"]["id"]
    detail = run_backtest(
        user_client,
        instrument="AAPL",
        source="csv",
        dataset_id=dsid,
        start_date="2023-01-01",
        end_date="2023-12-31",
        params={"fast_period": 3, "slow_period": 8},
    )
    assert detail["status"] == "completed", detail.get("error_message")
    assert detail["metrics"]["fills_total"] > 0
    assert detail["is_demo_data"] is False
    # whole shares for equities
    fills = user_client.get(f"{API}/backtests/{detail['id']}/fills").json()["items"]
    assert all("." not in f["quantity"] for f in fills)
    assert user_client.delete(f"{API}/market-data/datasets/{dsid}").status_code == 409  # used by a backtest
    other = other_client.post(
        f"{API}/backtests",
        json={
            "strategy_id": "sma_crossover",
            "instrument": "AAPL",
            "source": "csv",
            "dataset_id": dsid,
            "interval": "1d",
            "start_date": "2023-01-01",
            "end_date": "2023-12-31",
        },
    )
    assert other.status_code == 404


def test_csv_import_errors(user_client: TestClient) -> None:
    missing = user_client.post(
        f"{API}/market-data/datasets/import",
        files={"file": ("x.csv", "time,open,close\n2024-01-01,1,2\n", "text/csv")},
        data={"instrument": "AAPL", "interval": "1d"},
    )
    assert missing.status_code == 422 and "missing required column" in missing.json()["error"]["message"]
    binary = user_client.post(
        f"{API}/market-data/datasets/import",
        files={"file": ("x.csv", b"\xff\xfe\x00bad", "text/csv")},
        data={"instrument": "AAPL", "interval": "1d"},
    )
    assert binary.status_code == 422


def test_simulated_quote_is_labeled(user_client: TestClient) -> None:
    q = user_client.get(f"{API}/market-data/quote", params={"instrument": "BTC-USD", "source": "simulated"}).json()
    assert q["is_synthetic"] is True and "SIMULATED" in q["notice"]
    assert (
        user_client.get(f"{API}/market-data/quote", params={"instrument": "BTC-USD", "source": "demo"}).status_code
        == 422
    )


def test_strategy_definitions_and_preview(user_client: TestClient) -> None:
    strategies = {s["id"]: s for s in user_client.get(f"{API}/strategies").json()}
    assert set(strategies) == {"sma_crossover", "rsi_reversion", "macd_crossover"}
    sma = strategies["sma_crossover"]
    assert sma["default_params"] == {"fast_period": 20.0, "slow_period": 50.0}
    assert sma["constraints"][0]["left"] == "fast_period" and sma["constraints"][0]["right"] == "slow_period"
    assert "BUY" in sma["buy_rule"] and sma["risks"]
    preview = user_client.post(
        f"{API}/strategies/rsi_reversion/preview",
        json={
            "instrument": "BTC-USD",
            "source": "demo",
            "interval": "1d",
            "start_date": "2023-01-01",
            "end_date": "2023-12-31",
            "params": {"period": 14},
        },
    )
    assert preview.status_code == 200, preview.text
    body = preview.json()
    assert len(body["candles"]) == 365 and len(body["indicators"]["rsi"]) == 365
    assert body["signals"] and {s["side"] for s in body["signals"]} <= {"buy", "sell"}
    bad = user_client.post(
        f"{API}/strategies/rsi_reversion/preview",
        json={
            "instrument": "BTC-USD",
            "source": "demo",
            "interval": "1d",
            "start_date": "2023-01-01",
            "end_date": "2023-12-31",
            "params": {"oversold": 80},
        },
    )
    assert bad.status_code == 422
