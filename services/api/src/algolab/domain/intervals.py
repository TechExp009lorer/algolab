from __future__ import annotations

from datetime import UTC, datetime, timedelta
from enum import StrEnum


class Interval(StrEnum):
    """Supported candle intervals. Values are the public API identifiers."""

    M1 = "1m"
    M5 = "5m"
    M15 = "15m"
    H1 = "1h"
    H6 = "6h"
    D1 = "1d"

    @property
    def seconds(self) -> int:
        return _SECONDS[self]

    @property
    def delta(self) -> timedelta:
        return timedelta(seconds=self.seconds)

    @property
    def label(self) -> str:
        return _LABELS[self]

    @property
    def is_intraday(self) -> bool:
        return self is not Interval.D1

    def floor(self, ts: datetime) -> datetime:
        """Floor a timestamp to the start of the UTC-aligned interval bucket containing it."""
        ts = ensure_utc(ts)
        epoch = int(ts.timestamp())
        return datetime.fromtimestamp(epoch - (epoch % self.seconds), tz=UTC)

    def is_aligned(self, ts: datetime) -> bool:
        ts = ensure_utc(ts)
        return ts.microsecond == 0 and int(ts.timestamp()) % self.seconds == 0


_SECONDS: dict[Interval, int] = {
    Interval.M1: 60,
    Interval.M5: 300,
    Interval.M15: 900,
    Interval.H1: 3600,
    Interval.H6: 21600,
    Interval.D1: 86400,
}

_LABELS: dict[Interval, str] = {
    Interval.M1: "1 minute",
    Interval.M5: "5 minutes",
    Interval.M15: "15 minutes",
    Interval.H1: "1 hour",
    Interval.H6: "6 hours",
    Interval.D1: "1 day",
}


def ensure_utc(ts: datetime) -> datetime:
    """Return ``ts`` as an aware UTC datetime. Naive datetimes are rejected to avoid silent bugs."""
    if ts.tzinfo is None:
        raise ValueError(f"naive datetime not allowed: {ts!r}")
    return ts.astimezone(UTC)


def utcnow() -> datetime:
    return datetime.now(tz=UTC)
