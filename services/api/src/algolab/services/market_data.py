"""Database-aware market-data service.

* Resolves which dataset a simulation uses (provider cache, DEMO DATA fixture, or a user's CSV import).
* Fetches only the *missing* ranges from real providers and caches candles in Postgres
  (``market_data_coverage`` tracks fetched ranges). Very recent ranges are never marked covered so a
  provider's publication delay cannot create permanent holes.
* Validates every candle before storage (see ``marketdata.validation``) and never fills gaps.
* Computes a SHA-256 fingerprint of the exact candles used by a backtest for reproducibility.
"""

from __future__ import annotations

import hashlib
import logging
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import and_, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from algolab.domain.enums import AssetClass, DatasetKind
from algolab.domain.intervals import Interval, ensure_utc, utcnow
from algolab.domain.models import Candle, InstrumentSpec
from algolab.marketdata.base import MarketDataError, MarketDataProvider
from algolab.marketdata.csv_import import CsvImportResult, parse_csv
from algolab.marketdata.registry import CSV_SOURCE_ID, ProviderRegistry
from algolab.marketdata.validation import ValidationReport, find_gaps, validate_candles
from algolab.models import HistoricalCandle, Instrument, MarketDataCoverage, MarketDataset, User
from algolab.services.errors import NotFoundError, UpstreamDataError, ValidationFailedError

logger = logging.getLogger(__name__)

RECENT_UNCOVERED_MIN = timedelta(minutes=10)
INSERT_BATCH = 5000


@dataclass(frozen=True, slots=True)
class LoadedCandles:
    dataset: MarketDataset
    warmup: list[Candle]
    window: list[Candle]
    report: ValidationReport

    @property
    def all(self) -> list[Candle]:
        return [*self.warmup, *self.window]


def instrument_spec(instrument: Instrument) -> InstrumentSpec:
    return InstrumentSpec(
        symbol=instrument.symbol,
        asset_class=AssetClass(instrument.asset_class),
        price_increment=instrument.price_increment,
        quantity_increment=instrument.quantity_increment,
        min_quantity=instrument.min_quantity,
        min_notional=instrument.min_notional,
        name=instrument.name,
    )


def get_instrument(db: Session, symbol: str) -> Instrument:
    instrument = db.scalar(select(Instrument).where(Instrument.symbol == symbol, Instrument.is_active.is_(True)))
    if instrument is None:
        raise NotFoundError(f"Unknown instrument '{symbol}'")
    return instrument


def provider_variant(provider: MarketDataProvider) -> str:
    """Datasets from the same source but different feeds/adjustments must not be mixed."""
    if provider.id == "alpaca":
        settings = getattr(provider, "_settings", None)
        if settings is not None:
            return f"{settings.alpaca_historical_feed}:{settings.alpaca_adjustment}"
    return ""


# ------------------------------------------------------------------------------------------------
# dataset resolution
# ------------------------------------------------------------------------------------------------


def get_or_create_cache_dataset(
    db: Session, provider: MarketDataProvider, instrument: Instrument, interval: Interval
) -> MarketDataset:
    variant = provider_variant(provider)
    values = {
        "id": uuid.uuid4(),
        "source_id": provider.id,
        "instrument_id": instrument.id,
        "interval": interval.value,
        "kind": DatasetKind.PROVIDER_CACHE.value,
        "label": f"{provider.info.name} · {instrument.symbol} · {interval.value}",
        "variant": variant,
        "version": "",
    }
    db.execute(
        insert(MarketDataset)
        .values(**values)
        .on_conflict_do_nothing(
            index_elements=["source_id", "instrument_id", "interval", "variant", "version"],
            index_where=MarketDataset.owner_user_id.is_(None),
        )
    )
    dataset = db.scalar(
        select(MarketDataset).where(
            MarketDataset.source_id == provider.id,
            MarketDataset.instrument_id == instrument.id,
            MarketDataset.interval == interval.value,
            MarketDataset.variant == variant,
            MarketDataset.version == "",
            MarketDataset.owner_user_id.is_(None),
        )
    )
    assert dataset is not None
    return dataset


def resolve_dataset(
    db: Session,
    *,
    user: User,
    source_id: str,
    instrument: Instrument,
    interval: Interval,
    registry: ProviderRegistry,
    dataset_id: uuid.UUID | None = None,
) -> MarketDataset:
    """Find the dataset a backtest should read, enforcing ownership for CSV imports."""
    if source_id == CSV_SOURCE_ID:
        if dataset_id is None:
            raise ValidationFailedError("dataset_id is required when the data source is a CSV import")
        dataset = db.get(MarketDataset, dataset_id)
        if dataset is None or dataset.owner_user_id != user.id:
            raise NotFoundError("Dataset not found")
        if dataset.instrument_id != instrument.id or dataset.interval != interval.value:
            raise ValidationFailedError("The selected dataset does not match the instrument/interval")
        return dataset

    if source_id == "demo":
        dataset = db.scalar(
            select(MarketDataset)
            .where(
                MarketDataset.source_id == "demo",
                MarketDataset.instrument_id == instrument.id,
                MarketDataset.interval == interval.value,
                MarketDataset.owner_user_id.is_(None),
            )
            .order_by(MarketDataset.version.desc())
        )
        if dataset is None:
            raise ValidationFailedError(
                f"No DEMO DATA for {instrument.symbol} at {interval.value}. Demo data covers 1h and 1d intervals; "
                "run `python -m algolab.cli seed` if datasets are missing."
            )
        return dataset

    try:
        provider = registry.get(source_id)
    except MarketDataError as exc:
        raise ValidationFailedError(str(exc)) from exc
    asset_class = AssetClass(instrument.asset_class)
    if not provider.supports(instrument.symbol, asset_class, interval):
        raise ValidationFailedError(
            f"{provider.info.name} does not provide {instrument.symbol} at the {interval.value} interval"
        )
    if not provider.info.supports_historical:
        raise ValidationFailedError(f"{provider.info.name} does not provide historical data")
    return get_or_create_cache_dataset(db, provider, instrument, interval)


# ------------------------------------------------------------------------------------------------
# provider cache
# ------------------------------------------------------------------------------------------------


def missing_ranges(
    db: Session, dataset_id: uuid.UUID, start: datetime, end: datetime
) -> list[tuple[datetime, datetime]]:
    rows = db.execute(
        select(MarketDataCoverage.start_ts, MarketDataCoverage.end_ts)
        .where(
            MarketDataCoverage.dataset_id == dataset_id,
            MarketDataCoverage.end_ts > start,
            MarketDataCoverage.start_ts < end,
        )
        .order_by(MarketDataCoverage.start_ts)
    ).all()
    gaps: list[tuple[datetime, datetime]] = []
    cursor = start
    for row_start, row_end in rows:
        if row_start > cursor:
            gaps.append((cursor, min(row_start, end)))
        cursor = max(cursor, row_end)
        if cursor >= end:
            break
    if cursor < end:
        gaps.append((cursor, end))
    return gaps


def store_candles(db: Session, dataset_id: uuid.UUID, candles: Sequence[Candle]) -> None:
    rows = [
        {
            "dataset_id": dataset_id,
            "ts": c.ts,
            "open": c.open,
            "high": c.high,
            "low": c.low,
            "close": c.close,
            "volume": c.volume,
            "quality": "zero_volume" if c.volume == 0 else "ok",
        }
        for c in candles
    ]
    for i in range(0, len(rows), INSERT_BATCH):
        db.execute(insert(HistoricalCandle).on_conflict_do_nothing(), rows[i : i + INSERT_BATCH])


def refresh_dataset_stats(db: Session, dataset: MarketDataset) -> None:
    count, first, last = db.execute(
        select(func.count(), func.min(HistoricalCandle.ts), func.max(HistoricalCandle.ts)).where(
            HistoricalCandle.dataset_id == dataset.id
        )
    ).one()
    dataset.candle_count = int(count)
    dataset.first_ts = first
    dataset.last_ts = last


def ensure_provider_candles(
    db: Session,
    *,
    dataset: MarketDataset,
    provider: MarketDataProvider,
    symbol: str,
    asset_class: AssetClass,
    interval: Interval,
    start: datetime,
    end: datetime,
    now: datetime | None = None,
) -> ValidationReport:
    """Fetch and cache candles for [start, end) that are not already covered."""
    now = now or utcnow()
    end = min(ensure_utc(end), interval.floor(now))  # completed candles only
    combined = ValidationReport()
    if end <= start:
        return combined
    coverage_cap = now - max(interval.delta * 2, RECENT_UNCOVERED_MIN)
    for gap_start, gap_end in missing_ranges(db, dataset.id, ensure_utc(start), end):
        try:
            fetched = provider.fetch_candles(symbol, interval, gap_start, gap_end)
        except MarketDataError as exc:
            raise UpstreamDataError(str(exc)) from exc
        valid, report = validate_candles(fetched, interval, asset_class)
        store_candles(db, dataset.id, valid)
        combined.received += report.received
        combined.accepted += report.accepted
        combined.duplicates_removed += report.duplicates_removed
        combined.rejected.extend(report.rejected)
        covered_end = min(gap_end, coverage_cap)
        if covered_end > gap_start:
            db.add(MarketDataCoverage(dataset_id=dataset.id, start_ts=gap_start, end_ts=covered_end))
        logger.info(
            "fetched provider candles",
            extra={
                "source": provider.id,
                "symbol": symbol,
                "interval": interval.value,
                "start": gap_start.isoformat(),
                "end": gap_end.isoformat(),
                "accepted": report.accepted,
                "rejected": report.rejected_count,
            },
        )
    refresh_dataset_stats(db, dataset)
    return combined


def warmup_lookback(interval: Interval, asset_class: AssetClass, bars: int) -> timedelta:
    """Calendar time that comfortably contains ``bars`` candles (accounts for market closures)."""
    if asset_class is AssetClass.CRYPTO:
        return interval.delta * (bars + 5)
    if interval is Interval.D1:
        return timedelta(days=int(bars * 1.5) + 10)
    bars_per_day = max(1, int(6.5 * 3600 // interval.seconds))
    return timedelta(days=int(bars / bars_per_day * 1.6) + 6)


# ------------------------------------------------------------------------------------------------
# reading candles
# ------------------------------------------------------------------------------------------------


def _to_candle(row: HistoricalCandle) -> Candle:
    return Candle(ts=row.ts, open=row.open, high=row.high, low=row.low, close=row.close, volume=row.volume)


def read_candles(
    db: Session, dataset_id: uuid.UUID, start: datetime, end: datetime, limit: int | None = None
) -> list[Candle]:
    stmt = (
        select(HistoricalCandle)
        .where(HistoricalCandle.dataset_id == dataset_id, HistoricalCandle.ts >= start, HistoricalCandle.ts < end)
        .order_by(HistoricalCandle.ts)
    )
    if limit is not None:
        stmt = stmt.limit(limit)
    return [_to_candle(r) for r in db.scalars(stmt)]


def read_candles_before(db: Session, dataset_id: uuid.UUID, before: datetime, count: int) -> list[Candle]:
    if count <= 0:
        return []
    rows = db.scalars(
        select(HistoricalCandle)
        .where(HistoricalCandle.dataset_id == dataset_id, HistoricalCandle.ts < before)
        .order_by(HistoricalCandle.ts.desc())
        .limit(count)
    ).all()
    return [_to_candle(r) for r in reversed(rows)]


def count_candles(db: Session, dataset_id: uuid.UUID, start: datetime, end: datetime) -> int:
    return int(
        db.scalar(
            select(func.count()).where(
                and_(HistoricalCandle.dataset_id == dataset_id, HistoricalCandle.ts >= start, HistoricalCandle.ts < end)
            )
        )
        or 0
    )


def load_simulation_candles(
    db: Session,
    *,
    dataset: MarketDataset,
    instrument: Instrument,
    interval: Interval,
    window_start: datetime,
    window_end: datetime,
    warmup_bars: int,
    registry: ProviderRegistry,
    max_candles: int,
) -> LoadedCandles:
    asset_class = AssetClass(instrument.asset_class)
    if dataset.kind == DatasetKind.PROVIDER_CACHE.value:
        provider = registry.get(dataset.source_id)
        fetch_start = window_start - warmup_lookback(interval, asset_class, warmup_bars)
        ensure_provider_candles(
            db,
            dataset=dataset,
            provider=provider,
            symbol=instrument.symbol,
            asset_class=asset_class,
            interval=interval,
            start=fetch_start,
            end=window_end,
        )
    window = read_candles(db, dataset.id, window_start, window_end, limit=max_candles + 1)
    if not window:
        raise ValidationFailedError(
            "No market data is available for the selected instrument, interval and date range"
            + (
                f" (dataset covers {dataset.first_ts:%Y-%m-%d} to {dataset.last_ts:%Y-%m-%d})"
                if dataset.first_ts and dataset.last_ts
                else ""
            )
        )
    if len(window) > max_candles:
        raise ValidationFailedError(
            f"The selected range contains more than {max_candles:,} candles; "
            "choose a shorter range or a larger interval"
        )
    warmup = read_candles_before(db, dataset.id, window_start, warmup_bars)
    report = ValidationReport(received=len(window), accepted=len(window))
    report.gaps = find_gaps(window, interval, asset_class)
    report.total_missing_candles = sum(g.missing_candles for g in report.gaps)
    report.first_ts, report.last_ts = window[0].ts, window[-1].ts
    return LoadedCandles(dataset=dataset, warmup=warmup, window=window, report=report)


def fingerprint(candles: Sequence[Candle]) -> str:
    """SHA-256 over the canonical text of the candles (stable across processes and machines)."""
    h = hashlib.sha256()
    for c in candles:
        h.update(
            f"{c.ts.isoformat()}|{c.open.normalize():f}|{c.high.normalize():f}|{c.low.normalize():f}|"
            f"{c.close.normalize():f}|{c.volume.normalize():f}\n".encode()
        )
    return h.hexdigest()


# ------------------------------------------------------------------------------------------------
# CSV import
# ------------------------------------------------------------------------------------------------


def import_csv_dataset(
    db: Session,
    *,
    user: User,
    instrument: Instrument,
    interval: Interval,
    label: str,
    filename: str,
    content: bytes,
) -> tuple[MarketDataset, CsvImportResult]:
    try:
        result = parse_csv(content, interval, AssetClass(instrument.asset_class))
    except ValueError as exc:
        raise ValidationFailedError(f"CSV import failed: {exc}") from exc
    if not result.candles:
        raise ValidationFailedError(
            "CSV import produced no valid candles",
            details=result.report.to_dict(),
        )
    report = result.report.to_dict()
    report["volume_provided"] = result.volume_provided
    report["filename"] = filename[:200]
    dataset = MarketDataset(
        source_id=CSV_SOURCE_ID,
        instrument_id=instrument.id,
        interval=interval.value,
        kind=DatasetKind.CSV_IMPORT.value,
        owner_user_id=user.id,
        label=label[:200] or f"CSV · {instrument.symbol} · {interval.value}",
        version="",
        checksum=hashlib.sha256(content).hexdigest(),
        candle_count=len(result.candles),
        first_ts=result.candles[0].ts,
        last_ts=result.candles[-1].ts,
        quality_report=report,
    )
    db.add(dataset)
    db.flush()
    store_candles(db, dataset.id, result.candles)
    return dataset, result


def dataset_summary(dataset: MarketDataset) -> dict[str, Any]:
    return {
        "id": dataset.id,
        "source_id": dataset.source_id,
        "kind": dataset.kind,
        "label": dataset.label,
        "interval": dataset.interval,
        "version": dataset.version,
        "candle_count": dataset.candle_count,
        "first_ts": dataset.first_ts,
        "last_ts": dataset.last_ts,
    }
