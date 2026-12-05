"""Application configuration loaded from environment variables (12-factor style).

Every setting has a documented default suitable for local development. Production deployments must
override the secrets; :func:`Settings.validate_for_production` refuses unsafe combinations.
"""

from __future__ import annotations

import tempfile
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

INSECURE_DEV_SECRET = "dev-insecure-secret-change-me-0123456789abcdef"  # noqa: S105 - documented dev default


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env",), env_file_encoding="utf-8", extra="ignore")

    # --- General ---------------------------------------------------------------------------------
    environment: Literal["development", "test", "production"] = "development"
    log_level: str = "INFO"
    log_json: bool = True
    api_prefix: str = "/api/v1"

    # --- Persistence ------------------------------------------------------------------------------
    database_url: str = "postgresql+psycopg://algolab:algolab@localhost:5544/algolab"
    database_pool_size: int = Field(default=10, ge=1, le=100)
    database_max_overflow: int = Field(default=10, ge=0, le=100)
    redis_url: str = "redis://localhost:6390/0"
    celery_broker_url: str = "redis://localhost:6390/1"

    # --- Security ---------------------------------------------------------------------------------
    secret_key: SecretStr = SecretStr(INSECURE_DEV_SECRET)
    session_cookie_name: str = "algolab_session"
    csrf_cookie_name: str = "algolab_csrf"
    csrf_header_name: str = "X-CSRF-Token"
    session_ttl_hours: int = Field(default=24 * 7, ge=1, le=24 * 90)
    session_idle_timeout_hours: int = Field(default=48, ge=1, le=24 * 30)
    cookie_secure: bool = False
    cookie_samesite: Literal["lax", "strict"] = "lax"
    cors_origins: str = "http://localhost:3100"
    forwarded_allow_ips: str = "127.0.0.1"
    login_rate_limit_attempts: int = Field(default=10, ge=1)
    login_rate_limit_window_seconds: int = Field(default=900, ge=1)
    register_rate_limit_attempts: int = Field(default=20, ge=1)
    register_rate_limit_window_seconds: int = Field(default=3600, ge=1)
    rate_limit_backend: Literal["redis", "memory"] = "redis"

    # --- Simulation engine ------------------------------------------------------------------------
    task_execution_mode: Literal["celery", "inline"] = "celery"
    # touched by the Celery beat scheduler on every loop; `algolab.cli scheduler-health` checks its age
    beat_heartbeat_file: Path = Path(tempfile.gettempdir()) / "algolab-beat-heartbeat"
    backtest_max_candles: int = Field(default=50_000, ge=100, le=500_000)
    backtest_timeout_seconds: int = Field(default=300, ge=10, le=3600)
    risk_free_rate_annual: Decimal = Decimal("0")
    default_virtual_balance: Decimal = Decimal("100000")

    # --- Live paper trading ----------------------------------------------------------------------
    paper_tick_seconds: int = Field(default=15, ge=2, le=600)
    paper_signal_grace_seconds: int = Field(default=300, ge=0, le=86_400)
    paper_max_quote_age_seconds: int = Field(default=60, ge=1, le=3600)
    paper_max_catchup_candles: int = Field(default=500, ge=10, le=10_000)
    paper_stale_after_intervals: float = Field(default=2.0, ge=1.0, le=50.0)
    enable_simulated_feed: bool = True
    sse_max_stream_seconds: int = Field(default=300, ge=1, le=3600)

    # --- Market data providers -------------------------------------------------------------------
    http_timeout_seconds: float = Field(default=15.0, gt=0, le=120)
    http_max_retries: int = Field(default=4, ge=0, le=10)
    market_data_user_agent: str = "AlgoLab/0.1 (educational trading simulator)"
    coinbase_base_url: str = "https://api.exchange.coinbase.com"
    coinbase_requests_per_second: float = Field(default=5.0, gt=0, le=10)
    alpaca_api_key_id: SecretStr | None = None
    alpaca_api_secret_key: SecretStr | None = None
    alpaca_data_base_url: str = "https://data.alpaca.markets"
    alpaca_subscription: Literal["basic", "algo_trader_plus"] = "basic"
    alpaca_live_feed: Literal["iex", "sip", "delayed_sip"] = "iex"
    alpaca_historical_feed: Literal["iex", "sip"] = "sip"
    alpaca_adjustment: Literal["raw", "split", "dividend", "all"] = "split"
    alpaca_requests_per_minute: int = Field(default=180, ge=1, le=10_000)

    @model_validator(mode="after")
    def _validate_production(self) -> Settings:
        if self.environment == "production":
            problems: list[str] = []
            if (
                self.secret_key.get_secret_value() == INSECURE_DEV_SECRET
                or len(self.secret_key.get_secret_value()) < 32
            ):
                problems.append("SECRET_KEY must be set to a random value of at least 32 characters")
            if not self.cookie_secure:
                problems.append("COOKIE_SECURE must be true in production (HTTPS only)")
            if "*" in self.cors_origin_list:
                problems.append("CORS_ORIGINS must list explicit origins in production")
            if problems:
                raise ValueError("Unsafe production configuration: " + "; ".join(problems))
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def alpaca_configured(self) -> bool:
        return bool(
            self.alpaca_api_key_id
            and self.alpaca_api_secret_key
            and self.alpaca_api_key_id.get_secret_value()
            and self.alpaca_api_secret_key.get_secret_value()
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
