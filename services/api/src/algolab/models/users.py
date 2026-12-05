from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from algolab.db.base import Base, CreatedAtMixin, TimestampMixin


class User(TimestampMixin, Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("email = lower(email)", name="email_lowercase"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(320), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    display_name: Mapped[str] = mapped_column(String(80))
    is_active: Mapped[bool] = mapped_column(default=True, server_default=text("true"))
    last_login_at: Mapped[datetime | None]

    settings: Mapped[UserSettings] = relationship(back_populates="user", uselist=False, cascade="all, delete-orphan")


class UserSession(CreatedAtMixin, Base):
    """Server-side authentication session. Only a SHA-256 hash of the cookie token is stored."""

    __tablename__ = "user_sessions"
    __table_args__ = (Index("ix_user_sessions_expires_at", "expires_at"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime]
    last_seen_at: Mapped[datetime]
    revoked_at: Mapped[datetime | None]
    ip_address: Mapped[str | None] = mapped_column(String(64))
    user_agent: Mapped[str | None] = mapped_column(String(400))

    user: Mapped[User] = relationship()


class UserSettings(Base):
    __tablename__ = "user_settings"
    __table_args__ = (
        CheckConstraint("theme IN ('dark', 'light', 'system')", name="theme_valid"),
        CheckConstraint("default_starting_capital > 0", name="capital_positive"),
        CheckConstraint("default_fee_bps >= 0 AND default_fee_bps <= 1000", name="fee_range"),
        CheckConstraint("default_slippage_bps >= 0 AND default_slippage_bps <= 1000", name="slippage_range"),
        CheckConstraint("default_allocation_pct > 0 AND default_allocation_pct <= 100", name="allocation_range"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    theme: Mapped[str] = mapped_column(String(10), default="dark", server_default="dark")
    display_timezone: Mapped[str] = mapped_column(String(64), default="UTC", server_default="UTC")
    default_starting_capital: Mapped[Decimal] = mapped_column(default=Decimal("10000"), server_default="10000")
    default_fee_bps: Mapped[Decimal] = mapped_column(default=Decimal("10"), server_default="10")
    default_slippage_bps: Mapped[Decimal] = mapped_column(default=Decimal("5"), server_default="5")
    default_allocation_pct: Mapped[Decimal] = mapped_column(default=Decimal("100"), server_default="100")
    updated_at: Mapped[datetime] = mapped_column(server_default=text("now()"), onupdate=text("now()"))

    user: Mapped[User] = relationship(back_populates="settings")
