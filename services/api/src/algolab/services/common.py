from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Generic, TypeVar

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

T = TypeVar("T")

MAX_PAGE_SIZE = 200


@dataclass(frozen=True, slots=True)
class Page(Generic[T]):
    items: list[T]
    page: int
    page_size: int
    total: int

    @property
    def pages(self) -> int:
        return max(1, math.ceil(self.total / self.page_size)) if self.page_size else 1


def paginate(db: Session, stmt: Select[Any], page: int, page_size: int) -> Page[Any]:
    page = max(page, 1)
    page_size = min(max(page_size, 1), MAX_PAGE_SIZE)
    total = int(db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0)
    items = list(db.scalars(stmt.limit(page_size).offset((page - 1) * page_size)))
    return Page(items=items, page=page, page_size=page_size, total=total)


def params_from_rows(rows: Sequence[Any]) -> dict[str, int | float]:
    """Stored parameter values are NUMERIC; integral values become ints, others floats."""
    out: dict[str, int | float] = {}
    for row in rows:
        value: Decimal = row.value
        out[row.name] = int(value) if value == value.to_integral_value() else float(value)
    return out


def downsample_indices(values: Sequence[float], max_points: int) -> list[int]:
    """Bucketed min/max downsampling that always keeps the first/last point and each bucket's extremes
    (so peaks and drawdown troughs survive)."""
    n = len(values)
    if n <= max_points or max_points < 4:
        return list(range(n))
    buckets = max_points // 2
    size = (n - 2) / buckets
    keep = {0, n - 1}
    for b in range(buckets):
        lo = 1 + int(b * size)
        hi = min(n - 1, 1 + int((b + 1) * size))
        if lo >= hi:
            continue
        segment = range(lo, hi)
        keep.add(min(segment, key=values.__getitem__))
        keep.add(max(segment, key=values.__getitem__))
    return sorted(keep)
