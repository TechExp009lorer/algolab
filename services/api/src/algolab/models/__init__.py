"""SQLAlchemy ORM models. Importing this package registers every table on ``Base.metadata``."""

from algolab.models.accounts import (
    CompletedTrade,
    EquitySnapshot,
    SimulatedFill,
    SimulatedOrder,
    SimulationEvent,
    VirtualAccount,
    VirtualCashTransaction,
    VirtualPosition,
)
from algolab.models.market import (
    HistoricalCandle,
    Instrument,
    MarketDataCoverage,
    MarketDataset,
    MarketDataSource,
)
from algolab.models.simulation import (
    PaperTradingSession,
    SimulationMetrics,
    SimulationParameter,
    SimulationRun,
    StrategyDefinition,
)
from algolab.models.users import User, UserSession, UserSettings

__all__ = [
    "CompletedTrade",
    "EquitySnapshot",
    "HistoricalCandle",
    "Instrument",
    "MarketDataCoverage",
    "MarketDataSource",
    "MarketDataset",
    "PaperTradingSession",
    "SimulatedFill",
    "SimulatedOrder",
    "SimulationEvent",
    "SimulationMetrics",
    "SimulationParameter",
    "SimulationRun",
    "StrategyDefinition",
    "User",
    "UserSession",
    "UserSettings",
    "VirtualAccount",
    "VirtualCashTransaction",
    "VirtualPosition",
]
