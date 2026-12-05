"""Strategy registry. Adding a strategy = implement ``Strategy`` and register it here.

The execution engine only depends on the ``Strategy`` interface, so new strategies require no engine
changes.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from pydantic import ValidationError

from algolab.strategies.base import Strategy
from algolab.strategies.macd_crossover import MacdCrossoverStrategy
from algolab.strategies.rsi_reversion import RsiReversionStrategy
from algolab.strategies.sma_crossover import SmaCrossoverStrategy

STRATEGIES: dict[str, type[Strategy]] = {
    cls.id: cls for cls in (SmaCrossoverStrategy, RsiReversionStrategy, MacdCrossoverStrategy)
}


class UnknownStrategyError(KeyError):
    pass


class StrategyParamsError(ValueError):
    def __init__(self, strategy_id: str, errors: list[dict[str, Any]]) -> None:
        self.strategy_id = strategy_id
        self.errors = errors
        parts = []
        for e in errors:
            loc = ".".join(map(str, e.get("loc", ())))
            msg = str(e["msg"]).removeprefix("Value error, ")
            parts.append(f"{loc}: {msg}" if loc else msg)
        super().__init__(f"Invalid parameters for {strategy_id}: {'; '.join(parts)}")


def get_strategy_class(strategy_id: str) -> type[Strategy]:
    try:
        return STRATEGIES[strategy_id]
    except KeyError as exc:
        raise UnknownStrategyError(strategy_id) from exc


def create_strategy(strategy_id: str, params: Mapping[str, Any] | None = None) -> Strategy:
    cls = get_strategy_class(strategy_id)
    try:
        parsed = cls.params_model.model_validate(dict(params or {}))
    except ValidationError as exc:
        errors = [
            {
                "loc": list(err.get("loc", ())),
                "msg": str(err.get("msg", "invalid")).removeprefix("Value error, "),
                "type": err.get("type"),
            }
            for err in exc.errors(include_url=False)
        ]
        raise StrategyParamsError(strategy_id, errors) from exc
    return cls(parsed)


def default_params(strategy_id: str) -> dict[str, Any]:
    return get_strategy_class(strategy_id).params_model().model_dump()
