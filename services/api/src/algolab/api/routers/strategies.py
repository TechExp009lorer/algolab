from __future__ import annotations

from fastapi import APIRouter

from algolab.api.deps import CurrentUser, DbSession, RegistryDep, SettingsDep
from algolab.api.presenters import all_strategies, candle_out, series_out, strategy_out
from algolab.api.schemas.common import ERROR_RESPONSES, unix
from algolab.api.schemas.strategies import SignalOut, StrategyOut, StrategyPreviewOut, StrategyPreviewRequest
from algolab.domain.enums import AssetClass
from algolab.domain.intervals import Interval
from algolab.services import market_data as md
from algolab.services.backtests import build_strategy, estimate_candles, strategy_series, window_bounds
from algolab.services.errors import NotFoundError, ValidationFailedError
from algolab.strategies import STRATEGIES

router = APIRouter(prefix="/strategies", tags=["strategies"], responses=ERROR_RESPONSES)

PREVIEW_MAX_CANDLES = 5000


@router.get("", response_model=list[StrategyOut], summary="Strategy definitions, rules and parameter schemas")
def list_strategies(_: CurrentUser) -> list[StrategyOut]:
    return all_strategies()


@router.get("/{strategy_id}", response_model=StrategyOut, summary="One strategy definition")
def get_strategy(strategy_id: str, _: CurrentUser) -> StrategyOut:
    if strategy_id not in STRATEGIES:
        raise NotFoundError("Strategy not found")
    return strategy_out(strategy_id)


@router.post(
    "/{strategy_id}/preview",
    response_model=StrategyPreviewOut,
    summary="Indicator and signal outputs over historical data (no orders are simulated)",
)
def preview(
    strategy_id: str,
    req: StrategyPreviewRequest,
    db: DbSession,
    user: CurrentUser,
    registry: RegistryDep,
    settings: SettingsDep,
) -> StrategyPreviewOut:
    if strategy_id not in STRATEGIES:
        raise NotFoundError("Strategy not found")
    if req.end_date < req.start_date:
        raise ValidationFailedError("end_date must be on or after start_date")
    strategy = build_strategy(strategy_id, req.params)
    inst = md.get_instrument(db, req.instrument)
    start, end = window_bounds(req.start_date, req.end_date)
    if estimate_candles(req.interval, AssetClass(inst.asset_class), start, end) > PREVIEW_MAX_CANDLES:
        raise ValidationFailedError(f"Previews are limited to about {PREVIEW_MAX_CANDLES:,} candles")
    dataset = md.resolve_dataset(
        db,
        user=user,
        source_id=req.source,
        instrument=inst,
        interval=req.interval,
        registry=registry,
        dataset_id=req.dataset_id,
    )
    loaded = md.load_simulation_candles(
        db,
        dataset=dataset,
        instrument=inst,
        interval=Interval(req.interval),
        window_start=start,
        window_end=end,
        warmup_bars=strategy.history_bars,
        registry=registry,
        max_candles=PREVIEW_MAX_CANDLES,
    )
    series = strategy_series(strategy, loaded.all)
    strategy.reset()
    signals = []
    for candle in loaded.all:
        step = strategy.on_candle(candle)
        if step.signal is not None and candle.ts >= start:
            signals.append(SignalOut(time=unix(candle.ts), side=step.signal.side.value, reason=step.signal.reason))
    return StrategyPreviewOut(
        candles=[candle_out(c) for c in loaded.window],
        indicators=series_out({k: [(ts, v) for ts, v in vals if ts >= start] for k, vals in series.items()}),
        signals=signals,
        warmup_bars=strategy.warmup_bars,
        params={k: float(v) for k, v in strategy.params.model_dump().items()},
    )
