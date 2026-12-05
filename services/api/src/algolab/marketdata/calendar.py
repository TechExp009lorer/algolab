"""US equity (NYSE/Nasdaq) regular-session calendar.

Rule-based implementation of the NYSE holiday schedule (Rule 7.2) so the simulator can tell a stale
data feed apart from a closed market, and can count missing candles without flagging nights, weekends
and holidays as gaps. Covers:

* weekends;
* New Year's Day (Sunday -> Monday; Saturday is *not* observed on the prior Friday), MLK Day,
  Presidents' Day, Good Friday, Memorial Day, Juneteenth (from 2022), Independence Day, Labor Day,
  Thanksgiving and Christmas, with Saturday -> Friday / Sunday -> Monday observance;
* one-off closures listed in ``SPECIAL_CLOSURES``;
* 1:00 p.m. early closes on July 3, the day after Thanksgiving and Christmas Eve (when trading days).

Regular session: 09:30-16:00 America/New_York. Extended hours are not simulated.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, date, datetime, time, timedelta
from functools import lru_cache
from zoneinfo import ZoneInfo

from algolab.domain.intervals import Interval, ensure_utc

NEW_YORK = ZoneInfo("America/New_York")
REGULAR_OPEN = time(9, 30)
REGULAR_CLOSE = time(16, 0)
EARLY_CLOSE = time(13, 0)

SPECIAL_CLOSURES: dict[int, frozenset[date]] = {
    2018: frozenset({date(2018, 12, 5)}),  # National Day of Mourning (G. H. W. Bush)
    2025: frozenset({date(2025, 1, 9)}),  # National Day of Mourning (J. Carter)
}


def _easter_sunday(year: int) -> date:
    """Anonymous Gregorian computus."""
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    ell = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * ell) // 451
    month, day = divmod(h + ell - 7 * m + 114, 31)
    return date(year, month, day + 1)


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    first = date(year, month, 1)
    offset = (weekday - first.weekday()) % 7
    return first + timedelta(days=offset + 7 * (n - 1))


def _last_weekday(year: int, month: int, weekday: int) -> date:
    nxt = date(year + (month // 12), month % 12 + 1, 1)
    last = nxt - timedelta(days=1)
    return last - timedelta(days=(last.weekday() - weekday) % 7)


def _observed(d: date) -> date:
    if d.weekday() == 5:
        return d - timedelta(days=1)
    if d.weekday() == 6:
        return d + timedelta(days=1)
    return d


@lru_cache(maxsize=64)
def holidays(year: int) -> frozenset[date]:
    days: set[date] = set()
    new_year = date(year, 1, 1)
    if new_year.weekday() == 6:
        days.add(date(year, 1, 2))
    elif new_year.weekday() < 5:
        days.add(new_year)
    days.add(_nth_weekday(year, 1, 0, 3))  # MLK Day
    days.add(_nth_weekday(year, 2, 0, 3))  # Washington's Birthday
    days.add(_easter_sunday(year) - timedelta(days=2))  # Good Friday
    days.add(_last_weekday(year, 5, 0))  # Memorial Day
    if year >= 2022:
        days.add(_observed(date(year, 6, 19)))  # Juneteenth
    days.add(_observed(date(year, 7, 4)))  # Independence Day
    days.add(_nth_weekday(year, 9, 0, 1))  # Labor Day
    days.add(_nth_weekday(year, 11, 3, 4))  # Thanksgiving
    days.add(_observed(date(year, 12, 25)))  # Christmas
    days |= SPECIAL_CLOSURES.get(year, frozenset())
    return frozenset(days)


def is_trading_day(d: date) -> bool:
    return d.weekday() < 5 and d not in holidays(d.year)


@lru_cache(maxsize=64)
def early_closes(year: int) -> frozenset[date]:
    candidates = {
        date(year, 7, 3),
        _nth_weekday(year, 11, 3, 4) + timedelta(days=1),  # day after Thanksgiving
        date(year, 12, 24),
    }
    return frozenset(d for d in candidates if is_trading_day(d))


def session_bounds(d: date) -> tuple[datetime, datetime] | None:
    """UTC open/close of the regular session on trading day ``d`` (None if the market is closed)."""
    if not is_trading_day(d):
        return None
    close_time = EARLY_CLOSE if d in early_closes(d.year) else REGULAR_CLOSE
    open_dt = datetime.combine(d, REGULAR_OPEN, tzinfo=NEW_YORK).astimezone(UTC)
    close_dt = datetime.combine(d, close_time, tzinfo=NEW_YORK).astimezone(UTC)
    return open_dt, close_dt


def trading_date(ts: datetime) -> date:
    """Calendar date of ``ts`` in New York (the exchange's local trading date)."""
    return ensure_utc(ts).astimezone(NEW_YORK).date()


def is_market_open(ts: datetime) -> bool:
    bounds = session_bounds(trading_date(ts))
    if bounds is None:
        return False
    return bounds[0] <= ensure_utc(ts) < bounds[1]


def next_session_open(ts: datetime) -> datetime:
    ts = ensure_utc(ts)
    d = trading_date(ts)
    for _ in range(15):
        bounds = session_bounds(d)
        if bounds is not None and ts < bounds[0]:
            return bounds[0]
        d += timedelta(days=1)
    raise RuntimeError("no trading session found within 15 days")  # pragma: no cover


def trading_days(start: date, end: date) -> Iterator[date]:
    """Trading days in [start, end)."""
    d = start
    while d < end:
        if is_trading_day(d):
            yield d
        d += timedelta(days=1)


def bar_overlaps_session(bar_start: datetime, interval: Interval) -> bool:
    """True when an intraday bar overlaps the regular session (used to drop extended-hours bars)."""
    bounds = session_bounds(trading_date(bar_start))
    if bounds is None:
        return False
    bar_end = ensure_utc(bar_start) + interval.delta
    return ensure_utc(bar_start) < bounds[1] and bar_end > bounds[0]


def expected_intraday_starts(d: date, interval: Interval) -> list[datetime]:
    """Clock-aligned bar starts expected on trading day ``d`` (first bar may begin before 09:30)."""
    bounds = session_bounds(d)
    if bounds is None:
        return []
    start = interval.floor(bounds[0])
    out: list[datetime] = []
    while start < bounds[1]:
        out.append(start)
        start += interval.delta
    return out


def daily_key(d: date) -> datetime:
    """Daily equity bars are keyed by trading date at 00:00 UTC (documented convention)."""
    return datetime(d.year, d.month, d.day, tzinfo=UTC)
