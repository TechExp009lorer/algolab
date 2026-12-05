"""Calendar, candle validation, CSV import, demo fixtures and the simulated feed."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from itertools import pairwise

import pytest

from algolab.domain.enums import AssetClass
from algolab.domain.intervals import Interval
from algolab.domain.models import Candle
from algolab.marketdata import calendar
from algolab.marketdata.csv_import import CsvFormatError, parse_csv
from algolab.marketdata.demo import DemoDataProvider, FixtureIntegrityError
from algolab.marketdata.simulated import SimulatedFeedProvider
from algolab.marketdata.validation import validate_candles

D = Decimal


def c(ts: datetime, o: str = "100", h: str = "101", low: str = "99", cl: str = "100.5", v: str = "1") -> Candle:
    return Candle(ts=ts, open=D(o), high=D(h), low=D(low), close=D(cl), volume=D(v))


# ------------------------------------------------------------------ calendar ------------------


@pytest.mark.parametrize(
    ("day", "closed"),
    [
        (date(2025, 1, 1), True),  # New Year's Day
        (date(2025, 1, 9), True),  # National Day of Mourning (special closure)
        (date(2025, 1, 20), True),  # MLK Day
        (date(2025, 4, 18), True),  # Good Friday (Easter 2025-04-20)
        (date(2025, 6, 19), True),  # Juneteenth
        (date(2026, 7, 3), True),  # Independence Day observed (July 4 is a Saturday)
        (date(2025, 11, 27), True),  # Thanksgiving
        (date(2022, 12, 26), True),  # Christmas observed (Dec 25 is a Sunday)
        (date(2022, 12, 31), False),  # Saturday New Year's is NOT observed on Friday -> but Saturday anyway
        (date(2021, 12, 31), False),  # Friday: New Year's 2022 on Saturday is not observed
        (date(2025, 7, 3), False),  # early close, still a trading day
        (date(2025, 3, 15), True),  # Saturday
    ],
)
def test_nyse_holidays(day: date, closed: bool) -> None:
    if day.weekday() >= 5:
        assert not calendar.is_trading_day(day)
    else:
        assert calendar.is_trading_day(day) is not closed


def test_session_bounds_handle_dst_and_early_closes() -> None:
    winter = calendar.session_bounds(date(2025, 1, 6))
    summer = calendar.session_bounds(date(2025, 7, 7))
    early = calendar.session_bounds(date(2025, 11, 28))
    assert winter == (datetime(2025, 1, 6, 14, 30, tzinfo=UTC), datetime(2025, 1, 6, 21, 0, tzinfo=UTC))
    assert summer == (datetime(2025, 7, 7, 13, 30, tzinfo=UTC), datetime(2025, 7, 7, 20, 0, tzinfo=UTC))
    assert early is not None and early[1] == datetime(2025, 11, 28, 18, 0, tzinfo=UTC)  # 13:00 ET
    assert calendar.session_bounds(date(2025, 12, 25)) is None


def test_market_open_and_next_open() -> None:
    assert calendar.is_market_open(datetime(2025, 1, 6, 15, 0, tzinfo=UTC))
    assert not calendar.is_market_open(datetime(2025, 1, 6, 21, 0, tzinfo=UTC))  # 16:00 ET close
    friday_evening = datetime(2025, 1, 10, 22, 0, tzinfo=UTC)
    assert calendar.next_session_open(friday_evening) == datetime(2025, 1, 13, 14, 30, tzinfo=UTC)


def test_expected_intraday_bars() -> None:
    hours = calendar.expected_intraday_starts(date(2025, 1, 6), Interval.H1)
    assert [h.hour for h in hours] == [14, 15, 16, 17, 18, 19, 20]  # 09:00..15:00 ET clock hours
    assert len(calendar.expected_intraday_starts(date(2025, 1, 6), Interval.M5)) == 78


# ------------------------------------------------------------------ validation ----------------


def test_validation_sorts_dedupes_and_rejects_invalid_rows() -> None:
    t = datetime(2024, 1, 1, tzinfo=UTC)
    day = timedelta(days=1)
    raw = [
        c(t + 2 * day),
        c(t),
        c(t + day),
        c(t + day),  # identical duplicate -> removed
        c(t + day, cl="100.7"),  # conflicting duplicate -> rejected
        c(t + 3 * day, h="99"),  # high below open/close -> rejected
        c(t + 4 * day, low="101"),  # low above open/close -> rejected
        c(t + 5 * day, v="-1"),  # negative volume -> rejected
        c(t + 6 * day + timedelta(hours=3)),  # not aligned to 1d -> rejected
        c(t + 9 * day, v="0"),
    ]
    candles, report = validate_candles(raw, Interval.D1, AssetClass.CRYPTO)
    assert [x.ts for x in candles] == [t, t + day, t + 2 * day, t + 9 * day]
    assert report.reordered and report.duplicates_removed == 1
    reasons = sorted(r.reason for r in report.rejected)
    assert any("conflicting duplicate" in r for r in reasons)
    assert "high is below open/close" in reasons and "low is above open/close" in reasons
    assert "volume must be non-negative" in reasons
    assert any("not aligned" in r for r in reasons)
    assert report.zero_volume_candles == 1
    # missing 2024-01-04 .. 2024-01-09 -> 6 candles, reported, never filled
    assert report.total_missing_candles == 6 and len(report.gaps) == 1


def test_equity_gaps_ignore_weekends_and_holidays() -> None:
    fri = datetime(2025, 1, 17, tzinfo=UTC)
    tue = datetime(2025, 1, 21, tzinfo=UTC)  # Monday 20th is MLK Day
    _, report = validate_candles([c(fri), c(tue)], Interval.D1, AssetClass.EQUITY)
    assert report.gaps == []
    wed = datetime(2025, 1, 22, tzinfo=UTC)
    fri2 = datetime(2025, 1, 24, tzinfo=UTC)
    _, report = validate_candles([c(wed), c(fri2)], Interval.D1, AssetClass.EQUITY)
    assert report.total_missing_candles == 1  # Thursday 23rd missing


# ------------------------------------------------------------------ CSV import ----------------


def test_csv_import_parses_aliases_epochs_and_reports_problems() -> None:
    content = (
        b"Date,O,H,L,C,Vol\n"
        b"1704067200,100,110,95,105,10\n"  # epoch seconds
        b"2024-01-02T00:00:00Z,105,112,101,110,11\n"
        b"2024-01-03,110,111,90,92,12\n"
        b"2024-01-04,abc,1,1,1,1\n"
    )
    result = parse_csv(content, Interval.D1, AssetClass.CRYPTO)
    assert [x.ts.day for x in result.candles] == [1, 2, 3]
    assert result.report.received == 4 and result.report.accepted == 3
    assert result.report.rejected[0].reason.startswith("line 5")
    assert result.columns["open"] == "O"


def test_csv_import_requires_columns_and_utf8() -> None:
    with pytest.raises(CsvFormatError, match="missing required column"):
        parse_csv(b"time,open\n2024-01-01,1\n", Interval.D1, AssetClass.CRYPTO)
    with pytest.raises(CsvFormatError, match="UTF-8"):
        parse_csv(b"\xff\xfe\x00", Interval.D1, AssetClass.CRYPTO)


def test_csv_daily_equity_uses_trading_date() -> None:
    content = b"timestamp,open,high,low,close,volume\n2024-01-02T00:00:00-05:00,1,2,0.5,1.5,10\n"
    result = parse_csv(content, Interval.D1, AssetClass.EQUITY)
    assert result.candles[0].ts == datetime(2024, 1, 2, tzinfo=UTC)


# ------------------------------------------------------------------ demo fixtures -------------


def test_demo_fixtures_are_valid_checksummed_and_labeled() -> None:
    provider = DemoDataProvider()
    assert provider.manifest["label"] == "DEMO DATA"
    assert len(provider.datasets()) == 14
    candles = provider.load("BTC-USD", Interval.D1)
    valid, report = validate_candles(candles, Interval.D1, AssetClass.CRYPTO)
    assert len(valid) == 1826 and report.rejected_count == 0 and report.gaps == []
    assert provider.info.is_synthetic and not provider.info.supports_live
    with pytest.raises(Exception, match="does not provide live quotes"):
        provider.fetch_quote("BTC-USD")


def test_demo_fixture_tampering_is_detected(monkeypatch: pytest.MonkeyPatch) -> None:
    provider = DemoDataProvider()
    entries = provider.datasets()
    entries[0] = {**entries[0], "sha256": "0" * 64}
    monkeypatch.setattr(DemoDataProvider, "datasets", lambda self: entries)
    with pytest.raises(FixtureIntegrityError):
        provider.load(entries[0]["symbol"], Interval(entries[0]["interval"]))


# ------------------------------------------------------------------ simulated feed ------------


def test_simulated_feed_is_deterministic_and_only_returns_completed_candles() -> None:
    now = datetime(2026, 1, 1, 12, 0, 30, tzinfo=UTC)
    feed = SimulatedFeedProvider(clock=lambda: now)
    candles = feed.fetch_candles("BTC-USD", Interval.M1, now - timedelta(minutes=10), now + timedelta(minutes=10))
    assert candles[-1].ts == datetime(2026, 1, 1, 11, 59, tzinfo=UTC)  # 12:00 candle still forming
    assert candles[0].ts == datetime(2026, 1, 1, 11, 51, tzinfo=UTC)  # first bucket starting at/after 11:50:30
    assert len(candles) == 9
    again = SimulatedFeedProvider(clock=lambda: now).fetch_candles(
        "BTC-USD", Interval.M1, now - timedelta(minutes=10), now
    )
    assert again == candles
    _, report = validate_candles(candles, Interval.M1, AssetClass.CRYPTO)
    assert report.rejected_count == 0
    for prev, cur in pairwise(candles):
        assert cur.open == prev.close  # continuous synthetic path
    quote = feed.fetch_quote("BTC-USD")
    assert quote.is_synthetic and quote.bid is not None and quote.ask is not None and quote.bid < quote.ask
    assert not feed.supports("AAPL", AssetClass.EQUITY, Interval.M1)
