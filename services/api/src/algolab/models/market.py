from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, Identity, Index, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from algolab.db.base import Base, CreatedAtMixin, TimestampMixin, enum_check
from algolab.domain.enums import AssetClass, CandleQuality, DatasetKind
from algolab.domain.intervals import Interval


class MarketDataSource(CreatedAtMixin, Base):
    __tablename__ = "market_data_sources"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text, default="")
    is_synthetic: Mapped[bool] = mapped_column(default=False)
    requires_credentials: Mapped[bool] = mapped_column(default=False)
    supports_live: Mapped[bool] = mapped_column(default=False)
    supports_historical: Mapped[bool] = mapped_column(default=True)


class Instrument(CreatedAtMixin, Base):
    __tablename__ = "instruments"
    __table_args__ = (
        CheckConstraint(enum_check("asset_class", AssetClass), name="asset_class_valid"),
        CheckConstraint("price_increment > 0 AND quantity_increment > 0", name="increments_positive"),
        CheckConstraint("min_quantity > 0 AND min_notional >= 0", name="minimums_valid"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    symbol: Mapped[str] = mapped_column(String(32), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    asset_class: Mapped[str] = mapped_column(String(16))
    exchange: Mapped[str] = mapped_column(String(64))
    base_currency: Mapped[str] = mapped_column(String(16))
    quote_currency: Mapped[str] = mapped_column(String(16))
    price_increment: Mapped[Decimal]
    quantity_increment: Mapped[Decimal]
    min_quantity: Mapped[Decimal]
    min_notional: Mapped[Decimal]
    default_source_id: Mapped[str] = mapped_column(ForeignKey("market_data_sources.id"))
    is_active: Mapped[bool] = mapped_column(default=True, server_default=text("true"))


class MarketDataset(TimestampMixin, Base):
    """A versioned series of candles for one instrument/interval from one source.

    * ``provider_cache``: shared cache of a real provider (owner NULL), filled on demand.
    * ``demo_fixture``: bundled synthetic DEMO DATA (owner NULL), immutable, checksummed.
    * ``csv_import``: user-uploaded data, private to its owner.
    """

    __tablename__ = "market_datasets"
    __table_args__ = (
        CheckConstraint(enum_check("interval", Interval), name="interval_valid"),
        CheckConstraint(enum_check("kind", DatasetKind), name="kind_valid"),
        CheckConstraint("(kind = 'csv_import') = (owner_user_id IS NOT NULL)", name="owner_matches_kind"),
        Index(
            "uq_market_datasets_shared",
            "source_id",
            "instrument_id",
            "interval",
            "variant",
            "version",
            unique=True,
            postgresql_where=text("owner_user_id IS NULL"),
        ),
        Index("ix_market_datasets_owner_user_id", "owner_user_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    source_id: Mapped[str] = mapped_column(ForeignKey("market_data_sources.id"))
    instrument_id: Mapped[int] = mapped_column(ForeignKey("instruments.id"))
    interval: Mapped[str] = mapped_column(String(8))
    kind: Mapped[str] = mapped_column(String(24))
    owner_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    label: Mapped[str] = mapped_column(String(200))
    variant: Mapped[str] = mapped_column(String(64), default="", server_default="")
    version: Mapped[str] = mapped_column(String(32), default="", server_default="")
    checksum: Mapped[str | None] = mapped_column(String(64))
    candle_count: Mapped[int] = mapped_column(default=0, server_default="0")
    first_ts: Mapped[datetime | None]
    last_ts: Mapped[datetime | None]
    quality_report: Mapped[dict[str, Any] | None]

    instrument: Mapped[Instrument] = relationship()
    source: Mapped[MarketDataSource] = relationship()


class HistoricalCandle(Base):
    __tablename__ = "historical_candles"
    __table_args__ = (
        CheckConstraint("high >= low", name="high_gte_low"),
        CheckConstraint("high >= open AND high >= close", name="high_bounds"),
        CheckConstraint("low <= open AND low <= close", name="low_bounds"),
        CheckConstraint("low > 0", name="prices_positive"),
        CheckConstraint("volume >= 0", name="volume_non_negative"),
        CheckConstraint(enum_check("quality", CandleQuality), name="quality_valid"),
    )

    dataset_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("market_datasets.id", ondelete="CASCADE"), primary_key=True
    )
    ts: Mapped[datetime] = mapped_column(primary_key=True)
    open: Mapped[Decimal]
    high: Mapped[Decimal]
    low: Mapped[Decimal]
    close: Mapped[Decimal]
    volume: Mapped[Decimal]
    quality: Mapped[str] = mapped_column(String(16), default="ok", server_default="ok")
    ingested_at: Mapped[datetime] = mapped_column(server_default=text("now()"))


class MarketDataCoverage(Base):
    """Time ranges already fetched from a provider into a cache dataset (avoids refetching)."""

    __tablename__ = "market_data_coverage"
    __table_args__ = (
        CheckConstraint("end_ts > start_ts", name="range_valid"),
        Index("ix_market_data_coverage_dataset_start", "dataset_id", "start_ts"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    dataset_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("market_datasets.id", ondelete="CASCADE"))
    start_ts: Mapped[datetime]
    end_ts: Mapped[datetime]
    fetched_at: Mapped[datetime] = mapped_column(server_default=text("now()"))
