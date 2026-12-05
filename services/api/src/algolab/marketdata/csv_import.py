"""CSV import of historical OHLCV data (user-owned datasets).

Accepted format (header row required, column names case-insensitive):

* ``timestamp`` (aliases: time, date, datetime, ts) — ISO 8601 (``2024-01-02T15:00:00Z``), a date
  (``2024-01-02``) or Unix epoch seconds/milliseconds. Timestamps without a timezone are interpreted
  as UTC. For daily *equity* data the trading date is used (keyed at 00:00 UTC).
* ``open``, ``high``, ``low``, ``close`` (aliases: o, h, l, c)
* ``volume`` (aliases: vol, v) — optional; missing volume is stored as 0 and reported.

Rows that cannot be parsed or that fail validation are rejected and listed in the import report;
nothing is fabricated to fill gaps.
"""

from __future__ import annotations

import io
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation

import pandas as pd

from algolab.domain.enums import AssetClass
from algolab.domain.intervals import Interval
from algolab.domain.models import Candle
from algolab.marketdata import calendar
from algolab.marketdata.validation import RejectedCandle, ValidationReport, validate_candles

MAX_CSV_BYTES = 10 * 1024 * 1024
MAX_CSV_ROWS = 200_000

ALIASES: dict[str, tuple[str, ...]] = {
    "timestamp": ("timestamp", "time", "date", "datetime", "ts"),
    "open": ("open", "o"),
    "high": ("high", "h"),
    "low": ("low", "l"),
    "close": ("close", "c"),
    "volume": ("volume", "vol", "v"),
}
REQUIRED = ("timestamp", "open", "high", "low", "close")


class CsvFormatError(ValueError):
    pass


@dataclass(slots=True)
class CsvImportResult:
    candles: list[Candle]
    report: ValidationReport
    volume_provided: bool
    columns: dict[str, str]


def _parse_timestamp(value: str, interval: Interval, asset_class: AssetClass) -> datetime:
    text = value.strip()
    if not text:
        raise ValueError("empty timestamp")
    if text.lstrip("-").isdigit():
        number = int(text)
        seconds = number / 1000 if abs(number) >= 10**12 else number
        parsed = datetime.fromtimestamp(seconds, tz=UTC)
        aware = True
    else:
        normalized = text[:-1] + "+00:00" if text.endswith(("Z", "z")) else text
        parsed = datetime.fromisoformat(normalized.replace(" ", "T", 1) if "T" not in normalized else normalized)
        aware = parsed.tzinfo is not None
        if not aware:
            parsed = parsed.replace(tzinfo=UTC)
    if asset_class is AssetClass.EQUITY and interval is Interval.D1:
        trading_day = calendar.trading_date(parsed) if aware else parsed.date()
        return calendar.daily_key(trading_day)
    return parsed.astimezone(UTC)


def _decimal(value: str, field: str) -> Decimal:
    try:
        d = Decimal(value.strip().replace(",", ""))
    except InvalidOperation as exc:
        raise ValueError(f"{field} is not a number") from exc
    if not d.is_finite():
        raise ValueError(f"{field} is not finite")
    return d


def parse_csv(content: bytes, interval: Interval, asset_class: AssetClass) -> CsvImportResult:
    if len(content) > MAX_CSV_BYTES:
        raise CsvFormatError(f"file is larger than {MAX_CSV_BYTES // (1024 * 1024)} MB")
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise CsvFormatError("file must be UTF-8 encoded text") from exc
    try:
        frame = pd.read_csv(io.StringIO(text), dtype=str, keep_default_na=False, skipinitialspace=True)
    except (pd.errors.ParserError, pd.errors.EmptyDataError) as exc:
        raise CsvFormatError(f"could not parse CSV: {exc}") from exc
    if len(frame) > MAX_CSV_ROWS:
        raise CsvFormatError(f"too many rows ({len(frame)}); the limit is {MAX_CSV_ROWS}")

    lowered = {str(col).strip().lower(): str(col) for col in frame.columns}
    mapping: dict[str, str] = {}
    for canonical, aliases in ALIASES.items():
        for alias in aliases:
            if alias in lowered:
                mapping[canonical] = lowered[alias]
                break
    missing = [c for c in REQUIRED if c not in mapping]
    if missing:
        raise CsvFormatError(
            "missing required column(s): "
            + ", ".join(missing)
            + " (expected timestamp, open, high, low, close[, volume])"
        )
    volume_provided = "volume" in mapping

    candles: list[Candle] = []
    parse_rejects: list[RejectedCandle] = []
    for row_number, row in enumerate(frame.to_dict(orient="records"), start=2):  # header is line 1
        raw_ts = str(row[mapping["timestamp"]])
        try:
            candles.append(
                Candle(
                    ts=_parse_timestamp(raw_ts, interval, asset_class),
                    open=_decimal(str(row[mapping["open"]]), "open"),
                    high=_decimal(str(row[mapping["high"]]), "high"),
                    low=_decimal(str(row[mapping["low"]]), "low"),
                    close=_decimal(str(row[mapping["close"]]), "close"),
                    volume=_decimal(str(row[mapping["volume"]]), "volume") if volume_provided else Decimal(0),
                )
            )
        except (ValueError, TypeError, OverflowError, OSError) as exc:
            parse_rejects.append(RejectedCandle(row_number, raw_ts or None, f"line {row_number}: {exc}"))

    accepted, report = validate_candles(candles, interval, asset_class)
    report.received = len(frame)
    report.rejected = parse_rejects + report.rejected
    return CsvImportResult(accepted, report, volume_provided, mapping)
