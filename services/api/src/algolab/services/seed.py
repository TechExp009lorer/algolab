"""Idempotent seeding of reference data: data sources, instruments, strategies and DEMO DATA."""

from __future__ import annotations

import logging
from dataclasses import asdict
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from algolab.db.session import session_scope
from algolab.domain.enums import AssetClass, DatasetKind
from algolab.domain.intervals import Interval
from algolab.marketdata.demo import DemoDataProvider
from algolab.marketdata.instruments import INSTRUMENTS
from algolab.marketdata.registry import CSV_SOURCE_ID
from algolab.marketdata.validation import validate_candles
from algolab.models import HistoricalCandle, Instrument, MarketDataset, MarketDataSource, StrategyDefinition
from algolab.strategies import STRATEGIES

logger = logging.getLogger(__name__)

SOURCES: tuple[dict[str, Any], ...] = (
    {
        "id": "coinbase",
        "name": "Coinbase Exchange",
        "description": "Public Coinbase Exchange market data for crypto (real-time, no API key).",
        "is_synthetic": False,
        "requires_credentials": False,
        "supports_live": True,
        "supports_historical": True,
    },
    {
        "id": "alpaca",
        "name": "Alpaca Market Data",
        "description": "US equities market data via Alpaca Market Data API v2 (server-side API keys required).",
        "is_synthetic": False,
        "requires_credentials": True,
        "supports_live": True,
        "supports_historical": True,
    },
    {
        "id": "demo",
        "name": "Demo Data (synthetic)",
        "description": "DEMO DATA: versioned synthetic OHLCV fixtures for offline backtesting. Not real prices.",
        "is_synthetic": True,
        "requires_credentials": False,
        "supports_live": False,
        "supports_historical": True,
    },
    {
        "id": CSV_SOURCE_ID,
        "name": "CSV import",
        "description": "Historical OHLCV data uploaded by the user as CSV (private to the uploader).",
        "is_synthetic": False,
        "requires_credentials": False,
        "supports_live": False,
        "supports_historical": True,
    },
    {
        "id": "simulated",
        "name": "Simulated feed (synthetic)",
        "description": "Deterministic synthetic real-time feed for testing paper trading. Not market data.",
        "is_synthetic": True,
        "requires_credentials": False,
        "supports_live": True,
        "supports_historical": True,
    },
)


def seed_sources(db: Session) -> None:
    for src in SOURCES:
        stmt = insert(MarketDataSource).values(**src)
        db.execute(stmt.on_conflict_do_update(index_elements=["id"], set_={k: v for k, v in src.items() if k != "id"}))


def seed_instruments(db: Session) -> None:
    for inst in INSTRUMENTS:
        values = {
            "symbol": inst.symbol,
            "name": inst.name,
            "asset_class": inst.asset_class.value,
            "exchange": inst.exchange,
            "base_currency": inst.base_currency,
            "quote_currency": inst.quote_currency,
            "price_increment": inst.price_increment,
            "quantity_increment": inst.quantity_increment,
            "min_quantity": inst.min_quantity,
            "min_notional": inst.min_notional,
            "default_source_id": inst.default_source,
        }
        stmt = insert(Instrument).values(**values)
        db.execute(
            stmt.on_conflict_do_update(
                index_elements=["symbol"], set_={k: v for k, v in values.items() if k != "symbol"}
            )
        )


def seed_strategies(db: Session) -> None:
    for cls in STRATEGIES.values():
        values = {
            "id": cls.id,
            "name": cls.name,
            "version": cls.version,
            "description": cls.description,
            "parameter_schema": {
                "parameters": [asdict(p) for p in cls.parameter_specs()],
                "constraints": [asdict(c) for c in cls.info.constraints],
                "json_schema": cls.params_model.model_json_schema(),
            },
            "default_params": cls.params_model().model_dump(),
        }
        stmt = insert(StrategyDefinition).values(**values)
        db.execute(
            stmt.on_conflict_do_update(index_elements=["id"], set_={k: v for k, v in values.items() if k != "id"})
        )


def seed_demo_datasets(db: Session, provider: DemoDataProvider | None = None) -> list[dict[str, Any]]:
    """Load every fixture into its own immutable dataset. Skips datasets whose checksum is unchanged."""
    provider = provider or DemoDataProvider()
    instruments = {i.symbol: i for i in db.scalars(select(Instrument))}
    loaded: list[dict[str, Any]] = []
    for entry in provider.datasets():
        symbol, interval = entry["symbol"], Interval(entry["interval"])
        instrument = instruments[symbol]
        existing = db.scalar(
            select(MarketDataset).where(
                MarketDataset.source_id == "demo",
                MarketDataset.instrument_id == instrument.id,
                MarketDataset.interval == interval.value,
                MarketDataset.version == provider.version,
                MarketDataset.owner_user_id.is_(None),
            )
        )
        if existing is not None and existing.checksum == entry["sha256"] and existing.candle_count == entry["rows"]:
            continue
        if existing is not None:
            raise RuntimeError(
                f"Demo dataset {symbol} {interval.value} {provider.version} exists with different content; "
                "fixture versions are immutable — publish changed fixtures as a new version."
            )
        candles = provider.load(symbol, interval)
        valid, report = validate_candles(candles, interval, AssetClass(instrument.asset_class))
        if report.rejected_count:
            raise RuntimeError(f"Demo fixture {entry['file']} failed validation: {report.to_dict()['rejected'][:3]}")
        dataset = MarketDataset(
            source_id="demo",
            instrument_id=instrument.id,
            interval=interval.value,
            kind=DatasetKind.DEMO_FIXTURE.value,
            label=f"DEMO DATA · {symbol} · {interval.value} · {provider.version}",
            version=provider.version,
            checksum=entry["sha256"],
            candle_count=len(valid),
            first_ts=valid[0].ts,
            last_ts=valid[-1].ts,
            quality_report=report.to_dict(),
        )
        db.add(dataset)
        db.flush()
        rows = [
            {
                "dataset_id": dataset.id,
                "ts": c.ts,
                "open": c.open,
                "high": c.high,
                "low": c.low,
                "close": c.close,
                "volume": c.volume,
                "quality": "zero_volume" if c.volume == 0 else "ok",
            }
            for c in valid
        ]
        for i in range(0, len(rows), 5000):
            db.execute(insert(HistoricalCandle), rows[i : i + 5000])
        loaded.append({"symbol": symbol, "interval": interval.value, "rows": len(rows)})
        logger.info("loaded demo dataset", extra={"symbol": symbol, "interval": interval.value, "rows": len(rows)})
    return loaded


def seed_reference_data(load_demo: bool = True) -> dict[str, Any]:
    with session_scope() as db:
        seed_sources(db)
        seed_instruments(db)
        seed_strategies(db)
        loaded = seed_demo_datasets(db) if load_demo else []
        counts = {
            "sources": db.scalar(select(func.count()).select_from(MarketDataSource)),
            "instruments": db.scalar(select(func.count()).select_from(Instrument)),
            "strategies": db.scalar(select(func.count()).select_from(StrategyDefinition)),
            "demo_datasets": db.scalar(
                select(func.count()).select_from(MarketDataset).where(MarketDataset.source_id == "demo")
            ),
            "demo_datasets_loaded_now": loaded,
        }
    return counts
