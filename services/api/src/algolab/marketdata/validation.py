"""Normalization and validation of OHLCV candles from any source.

Checks: UTC timestamps aligned to the interval, chronological ordering, uniqueness (identical
duplicates dropped, conflicting duplicates rejected), positive finite prices, valid OHLC relationships
(high >= max(open, close, low); low <= min(open, close)), non-negative volume, and missing candles.

Gaps are *reported*, never filled: the simulator does not invent candles. Equity gaps are measured
against the regular-session calendar, so nights/weekends/holidays are not counted as missing data.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from itertools import pairwise
from typing import Any

from algolab.domain.enums import AssetClass
from algolab.domain.intervals import Interval
from algolab.domain.models import Candle
from algolab.marketdata import calendar

MAX_REPORTED_ITEMS = 50


@dataclass(frozen=True, slots=True)
class RejectedCandle:
    index: int
    ts: str | None
    reason: str


@dataclass(frozen=True, slots=True)
class DataGap:
    after: datetime
    before: datetime
    missing_candles: int


@dataclass(slots=True)
class ValidationReport:
    received: int = 0
    accepted: int = 0
    duplicates_removed: int = 0
    reordered: bool = False
    zero_volume_candles: int = 0
    total_missing_candles: int = 0
    rejected: list[RejectedCandle] = field(default_factory=list)
    gaps: list[DataGap] = field(default_factory=list)
    first_ts: datetime | None = None
    last_ts: datetime | None = None

    @property
    def rejected_count(self) -> int:
        return len(self.rejected)

    def to_dict(self) -> dict[str, Any]:
        return {
            "received": self.received,
            "accepted": self.accepted,
            "duplicates_removed": self.duplicates_removed,
            "reordered": self.reordered,
            "zero_volume_candles": self.zero_volume_candles,
            "rejected_count": len(self.rejected),
            "rejected": [
                {"index": r.index, "ts": r.ts, "reason": r.reason} for r in self.rejected[:MAX_REPORTED_ITEMS]
            ],
            "gap_count": len(self.gaps),
            "total_missing_candles": self.total_missing_candles,
            "gaps": [
                {"after": g.after.isoformat(), "before": g.before.isoformat(), "missing_candles": g.missing_candles}
                for g in self.gaps[:MAX_REPORTED_ITEMS]
            ],
            "first_ts": self.first_ts.isoformat() if self.first_ts else None,
            "last_ts": self.last_ts.isoformat() if self.last_ts else None,
        }


def _check_candle(c: Candle, interval: Interval, asset_class: AssetClass) -> str | None:
    if asset_class is AssetClass.EQUITY and interval is Interval.D1:
        if (c.ts.hour, c.ts.minute, c.ts.second, c.ts.microsecond) != (0, 0, 0, 0):
            return "daily equity candles must be keyed at 00:00 UTC of the trading date"
    elif not interval.is_aligned(c.ts):
        return f"timestamp is not aligned to the {interval.value} interval"
    prices = (c.open, c.high, c.low, c.close)
    if any(not p.is_finite() for p in (*prices, c.volume)):
        return "non-finite value"
    if any(p <= 0 for p in prices):
        return "prices must be positive"
    if c.volume < 0:
        return "volume must be non-negative"
    if c.high < c.low:
        return "high is below low"
    if c.high < max(c.open, c.close):
        return "high is below open/close"
    if c.low > min(c.open, c.close):
        return "low is above open/close"
    return None


def validate_candles(
    candles: Sequence[Candle], interval: Interval, asset_class: AssetClass
) -> tuple[list[Candle], ValidationReport]:
    report = ValidationReport(received=len(candles))
    valid: list[tuple[int, Candle]] = []
    for idx, c in enumerate(candles):
        problem = _check_candle(c, interval, asset_class)
        if problem:
            report.rejected.append(RejectedCandle(idx, c.ts.isoformat(), problem))
        else:
            valid.append((idx, c))

    if any(b[1].ts < a[1].ts for a, b in pairwise(valid)):
        report.reordered = True
    valid.sort(key=lambda item: (item[1].ts, item[0]))

    unique: list[Candle] = []
    for idx, c in valid:
        if unique and unique[-1].ts == c.ts:
            if unique[-1] == c:
                report.duplicates_removed += 1
            else:
                report.rejected.append(
                    RejectedCandle(idx, c.ts.isoformat(), "conflicting duplicate timestamp (first occurrence kept)")
                )
            continue
        unique.append(c)

    report.accepted = len(unique)
    report.zero_volume_candles = sum(1 for c in unique if c.volume == 0)
    if unique:
        report.first_ts, report.last_ts = unique[0].ts, unique[-1].ts
    report.gaps = find_gaps(unique, interval, asset_class)
    report.total_missing_candles = sum(g.missing_candles for g in report.gaps)
    return unique, report


def find_gaps(candles: Sequence[Candle], interval: Interval, asset_class: AssetClass) -> list[DataGap]:
    gaps: list[DataGap] = []
    for prev, cur in pairwise(candles):
        missing = missing_between(prev.ts, cur.ts, interval, asset_class)
        if missing > 0:
            gaps.append(DataGap(prev.ts, cur.ts, missing))
    return gaps


def missing_between(prev_ts: datetime, next_ts: datetime, interval: Interval, asset_class: AssetClass) -> int:
    """Number of expected candles strictly between two consecutive candles."""
    if asset_class is AssetClass.CRYPTO:
        steps = int((next_ts - prev_ts) / interval.delta)
        return max(steps - 1, 0)
    if interval is Interval.D1:
        start = prev_ts.date() + timedelta(days=1)
        return sum(1 for _ in calendar.trading_days(start, next_ts.date()))
    count = 0
    d = calendar.trading_date(prev_ts)
    end = calendar.trading_date(next_ts)
    while d <= end:
        for slot in calendar.expected_intraday_starts(d, interval):
            if prev_ts < slot < next_ts:
                count += 1
        d += timedelta(days=1)
    return count
