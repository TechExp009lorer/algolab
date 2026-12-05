from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator

from algolab.api.schemas.common import ApiModel, DecimalStr


class UserOut(ApiModel):
    id: uuid.UUID
    email: str
    display_name: str
    created_at: datetime
    last_login_at: datetime | None


class UserSettingsOut(ApiModel):
    theme: str
    display_timezone: str
    default_starting_capital: DecimalStr
    default_fee_bps: DecimalStr
    default_slippage_bps: DecimalStr
    default_allocation_pct: DecimalStr


class MeOut(BaseModel):
    user: UserOut
    settings: UserSettingsOut
    csrf_token: str
    session_expires_at: datetime


class SettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    theme: Literal["dark", "light", "system"] | None = None
    display_timezone: str | None = Field(default=None, max_length=64)
    default_starting_capital: Decimal | None = Field(default=None, ge=Decimal("100"), le=Decimal("100000000"))
    default_fee_bps: Decimal | None = Field(default=None, ge=Decimal("0"), le=Decimal("500"))
    default_slippage_bps: Decimal | None = Field(default=None, ge=Decimal("0"), le=Decimal("500"))
    default_allocation_pct: Decimal | None = Field(default=None, gt=Decimal("0"), le=Decimal("100"))

    @field_validator("display_timezone")
    @classmethod
    def _tz(cls, value: str | None) -> str | None:
        if value is None:
            return value
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError("unknown time zone") from exc
        return value


class ProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str = Field(min_length=1, max_length=80)


class VirtualAccountReset(BaseModel):
    model_config = ConfigDict(extra="forbid")

    initial_balance: Decimal = Field(ge=Decimal("1000"), le=Decimal("100000000"), decimal_places=2)
