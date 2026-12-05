from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Annotated, Any, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, PlainSerializer


def _decimal_to_str(value: Decimal) -> str:
    if not value.is_finite():
        return str(value)
    normalized = value.normalize()
    return format(normalized, "f")


# Monetary amounts, prices and quantities are serialized as exact decimal strings (no float rounding).
DecimalStr = Annotated[Decimal, PlainSerializer(_decimal_to_str, return_type=str, when_used="json")]

T = TypeVar("T")


class ApiModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class PageOut(ApiModel, Generic[T]):
    items: list[T]
    page: int
    page_size: int
    total: int
    pages: int


class ErrorInfo(BaseModel):
    code: str
    message: str
    details: Any = None


class ErrorResponse(BaseModel):
    error: ErrorInfo
    request_id: str | None = None


class TimeValue(BaseModel):
    """Chart point: ``time`` is a UTC Unix timestamp in seconds (what lightweight-charts expects)."""

    time: int
    value: float


def unix(ts: datetime) -> int:
    return int(ts.timestamp())


def page_out(page: Any, items: list[Any]) -> dict[str, Any]:
    return {"items": items, "page": page.page, "page_size": page.page_size, "total": page.total, "pages": page.pages}


ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    401: {"model": ErrorResponse, "description": "Authentication required"},
    403: {"model": ErrorResponse, "description": "CSRF token missing/invalid or forbidden"},
    404: {"model": ErrorResponse, "description": "Not found (or not owned by the current user)"},
    422: {"model": ErrorResponse, "description": "Validation error"},
}
