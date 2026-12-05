from __future__ import annotations

from enum import StrEnum


class AssetClass(StrEnum):
    CRYPTO = "crypto"
    EQUITY = "equity"


class OrderSide(StrEnum):
    BUY = "buy"
    SELL = "sell"


class OrderStatus(StrEnum):
    PENDING = "pending"
    FILLED = "filled"
    REJECTED = "rejected"
    CANCELLED = "cancelled"
    EXPIRED = "expired"


class OrderReason(StrEnum):
    SIGNAL = "signal"
    STOP_LIQUIDATION = "stop_liquidation"


class PriceSource(StrEnum):
    NEXT_CANDLE_OPEN = "next_candle_open"
    LIVE_QUOTE = "live_quote"


class RunStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class SessionStatus(StrEnum):
    CREATED = "created"
    INITIALIZING = "initializing"
    RUNNING = "running"
    PAUSED = "paused"
    STOPPED = "stopped"
    ERROR = "error"


class AccountKind(StrEnum):
    MAIN = "main"
    BACKTEST = "backtest"
    PAPER = "paper"


class CashTransactionType(StrEnum):
    INITIAL_DEPOSIT = "initial_deposit"
    ALLOCATION_OUT = "allocation_out"
    ALLOCATION_IN = "allocation_in"
    RELEASE_OUT = "release_out"
    RELEASE_IN = "release_in"
    BUY = "buy"
    SELL = "sell"
    FEE = "fee"
    RESET_ADJUSTMENT = "reset_adjustment"


class DataStatus(StrEnum):
    UNKNOWN = "unknown"
    FRESH = "fresh"
    STALE = "stale"
    MARKET_CLOSED = "market_closed"
    PROVIDER_ERROR = "provider_error"


class CandleQuality(StrEnum):
    OK = "ok"
    ZERO_VOLUME = "zero_volume"


class DatasetKind(StrEnum):
    PROVIDER_CACHE = "provider_cache"
    DEMO_FIXTURE = "demo_fixture"
    CSV_IMPORT = "csv_import"


class EventSeverity(StrEnum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


class EventType(StrEnum):
    WARMUP_COMPLETE = "warmup_complete"
    SIGNAL = "signal"
    SIGNAL_IGNORED = "signal_ignored"
    SIGNAL_SKIPPED_STALE = "signal_skipped_stale"
    ORDER_CREATED = "order_created"
    ORDER_FILLED = "order_filled"
    ORDER_REJECTED = "order_rejected"
    ORDER_CANCELLED = "order_cancelled"
    ORDER_EXPIRED = "order_expired"
    POSITION_OPEN_AT_END = "position_open_at_end"
    DATA_GAP = "data_gap"
    DATA_STALE = "data_stale"
    DATA_RECOVERED = "data_recovered"
    MARKET_CLOSED = "market_closed"
    PROVIDER_ERROR = "provider_error"
    SESSION_CREATED = "session_created"
    SESSION_STARTED = "session_started"
    SESSION_RUNNING = "session_running"
    SESSION_PAUSED = "session_paused"
    SESSION_RESUMED = "session_resumed"
    SESSION_STOPPED = "session_stopped"
    SESSION_ERROR = "session_error"
    CAPITAL_RESERVED = "capital_reserved"
    CAPITAL_RELEASED = "capital_released"
    CANDLE_PROCESSED = "candle_processed"
