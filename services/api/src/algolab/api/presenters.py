"""Convert ORM objects / service results into API response models."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from algolab.api.schemas.backtests import BacktestDetailOut, BacktestSummaryOut, MetricsOut
from algolab.api.schemas.common import TimeValue, unix
from algolab.api.schemas.market import CandleOut, DatasetOut
from algolab.api.schemas.simulation import EquityOut, EquityPointOut, MarkerOut, PositionOut
from algolab.api.schemas.strategies import ConstraintOut, ParameterOut, SeriesSpecOut, SignalOut, StrategyOut
from algolab.domain.decimal_utils import HUNDRED
from algolab.domain.models import Candle
from algolab.models import (
    Instrument,
    MarketDataset,
    SimulatedFill,
    SimulationEvent,
    SimulationRun,
    VirtualAccount,
    VirtualPosition,
)
from algolab.services.backtests import EquityPointOut as EquityPointRecord
from algolab.services.common import params_from_rows
from algolab.strategies import STRATEGIES, get_strategy_class


def candle_out(c: Candle) -> CandleOut:
    return CandleOut(
        time=unix(c.ts),
        open=float(c.open),
        high=float(c.high),
        low=float(c.low),
        close=float(c.close),
        volume=float(c.volume),
    )


def dataset_out(ds: MarketDataset, symbol: str, user_id: object) -> DatasetOut:
    return DatasetOut(
        id=ds.id,
        source_id=ds.source_id,
        kind=ds.kind,
        label=ds.label,
        instrument=symbol,
        interval=ds.interval,
        version=ds.version,
        candle_count=ds.candle_count,
        first_ts=ds.first_ts,
        last_ts=ds.last_ts,
        is_demo=ds.source_id == "demo",
        owned=ds.owner_user_id is not None and ds.owner_user_id == user_id,
        created_at=ds.created_at,
        quality_report=ds.quality_report,
    )


def strategy_out(strategy_id: str) -> StrategyOut:
    cls = get_strategy_class(strategy_id)
    default = cls(cls.params_model())
    info = cls.info
    return StrategyOut(
        id=cls.id,
        name=cls.name,
        version=cls.version,
        description=cls.description,
        objective=info.objective,
        indicators_used=list(info.indicators_used),
        buy_rule=info.buy_rule,
        sell_rule=info.sell_rule,
        risks=list(info.risks),
        parameters=[ParameterOut(**_asdict(p)) for p in cls.parameter_specs()],
        constraints=[ConstraintOut(**_asdict(c)) for c in info.constraints],
        series=[SeriesSpecOut(**_asdict(s)) for s in info.series],
        default_params={k: float(v) for k, v in cls.params_model().model_dump().items()},
        warmup_bars_default=default.warmup_bars,
        history_bars_default=default.history_bars,
    )


def _asdict(obj: Any) -> dict[str, Any]:
    return {name: getattr(obj, name) for name in obj.__slots__}


def all_strategies() -> list[StrategyOut]:
    return [strategy_out(sid) for sid in STRATEGIES]


def position_out(position: VirtualPosition | None, symbol: str) -> PositionOut | None:
    if position is None:
        return None
    qty = position.quantity
    mark = position.last_price
    market_value = (qty * mark).quantize(Decimal("0.00000001")) if mark is not None else None
    unrealized = (
        (market_value - position.cost_basis)
        if market_value is not None and qty > 0
        else (Decimal(0) if market_value is not None else None)
    )
    return PositionOut(
        instrument=symbol,
        quantity=qty,
        cost_basis=position.cost_basis,
        average_cost=(position.cost_basis / qty).quantize(Decimal("0.0000000001")) if qty > 0 else None,
        realized_pnl=position.realized_pnl,
        mark_price=mark,
        mark_ts=position.last_price_at,
        market_value=market_value,
        unrealized_pnl=unrealized,
        unrealized_pct=(
            (unrealized / position.cost_basis * HUNDRED).quantize(Decimal("0.0001"))
            if unrealized is not None and position.cost_basis > 0
            else None
        ),
        opened_at=position.opened_at,
    )


def backtest_summary(run: SimulationRun) -> BacktestSummaryOut:
    m = run.metrics
    strategy_cls = STRATEGIES.get(run.strategy_id)
    return BacktestSummaryOut(
        id=run.id,
        name=run.name,
        status=run.status,
        strategy_id=run.strategy_id,
        strategy_name=strategy_cls.name if strategy_cls else run.strategy_id,
        instrument=run.instrument.symbol,
        asset_class=run.instrument.asset_class,
        source_id=run.source_id,
        interval=run.interval,
        start_at=run.start_at,
        end_at=run.end_at,
        starting_capital=run.starting_capital,
        created_at=run.created_at,
        completed_at=run.completed_at,
        progress_message=run.progress_message,
        error_message=run.error_message,
        is_demo_data=run.source_id == "demo",
        return_pct=m.return_pct if m else None,
        net_pnl=m.net_pnl if m else None,
        max_drawdown_pct=m.max_drawdown_pct if m else None,
        win_rate_pct=m.win_rate_pct if m else None,
        closed_trades=m.closed_trades if m else None,
        benchmark_return_pct=m.benchmark_return_pct if m else None,
    )


def backtest_detail(db: Session, run: SimulationRun) -> BacktestDetailOut:
    summary = backtest_summary(run)
    account = db.scalar(select(VirtualAccount).where(VirtualAccount.simulation_run_id == run.id))
    position = db.scalar(select(VirtualPosition).where(VirtualPosition.account_id == account.id)) if account else None
    return BacktestDetailOut(
        **summary.model_dump(),
        params={k: float(v) for k, v in params_from_rows(run.parameters).items()},
        allocation_pct=run.allocation_pct,
        fee_bps=run.fee_bps,
        slippage_bps=run.slippage_bps,
        risk_free_rate=run.risk_free_rate,
        engine_version=run.engine_version,
        strategy_version=run.strategy_version,
        data_fingerprint=run.data_fingerprint,
        candles_used=run.candles_used,
        warmup_candles=run.warmup_candles,
        window_candles=run.window_candles,
        data_quality=run.data_quality,
        dataset=dataset_out(run.dataset, run.instrument.symbol, run.user_id) if run.dataset else None,
        metrics=MetricsOut.model_validate(run.metrics) if run.metrics else None,
        position=position_out(position, run.instrument.symbol),
        started_at=run.started_at,
    )


def equity_out(points: Sequence[EquityPointRecord], total: int, starting_capital: Decimal) -> EquityOut:
    return EquityOut(
        starting_capital=starting_capital,
        total_points=total,
        points=[
            EquityPointOut(
                time=unix(p.ts),
                equity=float(p.equity),
                cash=float(p.cash),
                position_value=float(p.position_value),
                benchmark=float(p.benchmark_equity) if p.benchmark_equity is not None else None,
                drawdown_pct=float(p.drawdown_pct) if p.drawdown_pct is not None else None,
            )
            for p in points
        ],
    )


def markers_out(fills: Sequence[SimulatedFill]) -> list[MarkerOut]:
    return [
        MarkerOut(
            time=unix(f.filled_at), fill_id=f.id, side=f.side, price=f.price, quantity=f.quantity, filled_at=f.filled_at
        )
        for f in fills
    ]


def signals_out(events: Sequence[SimulationEvent]) -> list[SignalOut]:
    out = []
    for e in events:
        side = str(e.payload.get("side", "")) if isinstance(e.payload, dict) else ""
        if e.ts is not None and side:
            out.append(SignalOut(time=unix(e.ts), side=side, reason=e.message))
    return out


def series_out(series: dict[str, list[tuple[datetime, float]]]) -> dict[str, list[TimeValue]]:
    return {key: [TimeValue(time=unix(ts), value=v) for ts, v in values] for key, values in series.items()}


def instrument_symbol(db: Session, instrument_id: int) -> str:
    instrument = db.get(Instrument, instrument_id)
    return instrument.symbol if instrument else "?"
