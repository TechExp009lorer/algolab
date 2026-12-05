from __future__ import annotations

import uuid
from datetime import date

from fastapi import APIRouter, File, Form, Query, UploadFile, status
from fastapi.responses import Response
from sqlalchemy import delete, or_, select
from sqlalchemy.exc import IntegrityError

from algolab.api.deps import CurrentUser, DbSession, RegistryDep
from algolab.api.presenters import candle_out, dataset_out
from algolab.api.schemas.common import ERROR_RESPONSES
from algolab.api.schemas.market import (
    CandlesOut,
    CsvImportOut,
    InstrumentOut,
    InstrumentSourceOut,
    ProviderStatusOut,
    QuoteOut,
    SourceOut,
)
from algolab.domain.enums import AssetClass, DatasetKind
from algolab.domain.intervals import Interval, utcnow
from algolab.marketdata.base import MarketDataError
from algolab.marketdata.csv_import import MAX_CSV_BYTES
from algolab.marketdata.registry import CSV_SOURCE_ID
from algolab.models import Instrument, MarketDataset, SimulationRun
from algolab.services import market_data as md
from algolab.services.backtests import window_bounds
from algolab.services.errors import ConflictError, NotFoundError, UpstreamDataError, ValidationFailedError
from algolab.services.provider_status import get_status

router = APIRouter(tags=["market data"], responses=ERROR_RESPONSES)

MAX_CANDLES_RESPONSE = 5000


@router.get("/instruments", response_model=list[InstrumentOut], summary="Tradable (virtual) instruments")
def list_instruments(db: DbSession, registry: RegistryDep, _: CurrentUser) -> list[InstrumentOut]:
    out = []
    for inst in db.scalars(select(Instrument).where(Instrument.is_active.is_(True)).order_by(Instrument.id)):
        asset_class = AssetClass(inst.asset_class)
        sources = []
        for provider in registry.all():
            intervals = [iv.value for iv in provider.info.intervals if provider.supports(inst.symbol, asset_class, iv)]
            if intervals:
                sources.append(
                    InstrumentSourceOut(source_id=provider.id, intervals=intervals, live=provider.info.supports_live)
                )
        item = InstrumentOut.model_validate(inst)
        item.sources = sources
        out.append(item)
    return out


@router.get("/market-data/sources", response_model=list[SourceOut], summary="Market-data providers and their status")
def list_sources(registry: RegistryDep, _: CurrentUser, include_status: bool = True) -> list[SourceOut]:
    out = []
    for provider in registry.all():
        info = provider.info
        status_obj = get_status(provider.id) if include_status else None
        out.append(
            SourceOut(
                id=info.id,
                name=info.name,
                description=info.description,
                asset_classes=sorted(a.value for a in info.asset_classes),
                intervals=[i.value for i in info.intervals],
                supports_historical=info.supports_historical,
                supports_live=info.supports_live,
                is_synthetic=info.is_synthetic,
                requires_credentials=info.requires_credentials,
                configured=provider.is_configured(),
                data_notice=info.data_notice,
                status=ProviderStatusOut(
                    state=status_obj.state,
                    message=status_obj.message,
                    checked_at=status_obj.checked_at,
                    latency_ms=status_obj.latency_ms,
                )
                if status_obj
                else None,
            )
        )
    return out


@router.get("/market-data/datasets", summary="Datasets available to the current user (demo, caches, own CSV imports)")
def list_datasets(
    db: DbSession,
    user: CurrentUser,
    instrument: str | None = Query(default=None, max_length=32),
    interval: Interval | None = None,
    source: str | None = Query(default=None, max_length=32),
) -> list[dict[str, object]]:
    stmt = (
        select(MarketDataset, Instrument.symbol)
        .join(Instrument, Instrument.id == MarketDataset.instrument_id)
        .where(or_(MarketDataset.owner_user_id.is_(None), MarketDataset.owner_user_id == user.id))
        .order_by(Instrument.symbol, MarketDataset.interval, MarketDataset.source_id)
    )
    if instrument:
        stmt = stmt.where(Instrument.symbol == instrument)
    if interval:
        stmt = stmt.where(MarketDataset.interval == interval.value)
    if source:
        stmt = stmt.where(MarketDataset.source_id == source)
    return [dataset_out(ds, symbol, user.id).model_dump(mode="json") for ds, symbol in db.execute(stmt)]


@router.post(
    "/market-data/datasets/import",
    response_model=CsvImportOut,
    status_code=status.HTTP_201_CREATED,
    summary="Import historical OHLCV candles from a CSV file (private to you)",
)
def import_csv(
    db: DbSession,
    user: CurrentUser,
    file: UploadFile = File(...),
    instrument: str = Form(..., max_length=32),
    interval: Interval = Form(...),
    label: str = Form(default="", max_length=200),
) -> CsvImportOut:
    content = file.file.read(MAX_CSV_BYTES + 1)
    if len(content) > MAX_CSV_BYTES:
        raise ValidationFailedError(f"CSV file is larger than {MAX_CSV_BYTES // (1024 * 1024)} MB")
    inst = md.get_instrument(db, instrument)
    dataset, _ = md.import_csv_dataset(
        db,
        user=user,
        instrument=inst,
        interval=interval,
        label=label.strip() or f"CSV · {inst.symbol} · {interval.value} · {(file.filename or 'upload')[:60]}",
        filename=file.filename or "upload.csv",
        content=content,
    )
    return CsvImportOut(dataset=dataset_out(dataset, inst.symbol, user.id), report=dataset.quality_report or {})


@router.delete(
    "/market-data/datasets/{dataset_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete one of your CSV datasets",
)
def delete_dataset(dataset_id: uuid.UUID, db: DbSession, user: CurrentUser) -> Response:
    dataset = db.get(MarketDataset, dataset_id)
    if dataset is None or dataset.owner_user_id != user.id or dataset.kind != DatasetKind.CSV_IMPORT.value:
        raise NotFoundError("Dataset not found")
    in_use = db.scalar(select(SimulationRun.id).where(SimulationRun.dataset_id == dataset_id).limit(1))
    if in_use is not None:
        raise ConflictError("This dataset is used by saved backtests; delete those backtests first")
    try:
        db.execute(delete(MarketDataset).where(MarketDataset.id == dataset_id))
        db.flush()
    except IntegrityError as exc:
        raise ConflictError("This dataset is still referenced and cannot be deleted") from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/market-data/candles", response_model=CandlesOut, summary="Historical candles (cached; max 5000)")
def get_candles(
    db: DbSession,
    user: CurrentUser,
    registry: RegistryDep,
    instrument: str = Query(max_length=32),
    source: str = Query(max_length=32),
    interval: Interval = Query(),
    start_date: date = Query(),
    end_date: date = Query(),
    dataset_id: uuid.UUID | None = None,
) -> CandlesOut:
    if end_date < start_date:
        raise ValidationFailedError("end_date must be on or after start_date")
    inst = md.get_instrument(db, instrument)
    dataset = md.resolve_dataset(
        db, user=user, source_id=source, instrument=inst, interval=interval, registry=registry, dataset_id=dataset_id
    )
    start, end = window_bounds(start_date, end_date)
    if dataset.kind == DatasetKind.PROVIDER_CACHE.value:
        from algolab.services.backtests import estimate_candles

        if estimate_candles(interval, AssetClass(inst.asset_class), start, end) > MAX_CANDLES_RESPONSE * 2:
            raise ValidationFailedError("Range too large for a preview; choose a shorter range or larger interval")
        md.ensure_provider_candles(
            db,
            dataset=dataset,
            provider=registry.get(dataset.source_id),
            symbol=inst.symbol,
            asset_class=AssetClass(inst.asset_class),
            interval=interval,
            start=start,
            end=end,
        )
    candles = md.read_candles(db, dataset.id, start, end, limit=MAX_CANDLES_RESPONSE)
    return CandlesOut(
        instrument=inst.symbol,
        interval=interval.value,
        source=source,
        dataset_id=dataset.id,
        is_synthetic=source in ("demo", "simulated"),
        candles=[candle_out(c) for c in candles],
        quality=dataset.quality_report,
    )


@router.get("/market-data/quote", response_model=QuoteOut, summary="Latest quote from a live provider")
def get_quote(
    db: DbSession,
    _: CurrentUser,
    registry: RegistryDep,
    instrument: str = Query(max_length=32),
    source: str = Query(max_length=32),
) -> QuoteOut:
    inst = md.get_instrument(db, instrument)
    if source in ("demo", CSV_SOURCE_ID):
        raise ValidationFailedError("Historical-only sources do not provide live quotes")
    try:
        provider = registry.get(source)
    except MarketDataError as exc:
        raise ValidationFailedError(str(exc)) from exc
    if AssetClass(inst.asset_class) not in provider.info.asset_classes:
        raise ValidationFailedError(f"{provider.info.name} does not cover {inst.symbol}")
    try:
        quote = provider.fetch_quote(inst.symbol)
    except MarketDataError as exc:
        raise UpstreamDataError(str(exc)) from exc
    age = max((utcnow() - quote.ts).total_seconds(), 0.0)
    fresh = age <= 120
    if quote.is_synthetic:
        notice = "SIMULATED — synthetic price, not market data"
    elif quote.delay_seconds:
        notice = f"Delayed by {quote.delay_seconds // 60} minutes ({quote.feed})"
    elif provider.id == "alpaca" and quote.feed == "iex":
        notice = "Real-time IEX venue quote only (not the consolidated market)"
    else:
        notice = "Real-time quote" if fresh else "Last available quote (market may be closed)"
    return QuoteOut(
        instrument=inst.symbol,
        source=provider.id,
        feed=quote.feed,
        ts=quote.ts,
        bid=quote.bid,
        ask=quote.ask,
        last=quote.last,
        age_seconds=round(age, 1),
        freshness="fresh" if fresh else "stale",
        is_realtime=quote.is_realtime,
        delay_seconds=quote.delay_seconds,
        is_synthetic=quote.is_synthetic,
        notice=notice,
    )
