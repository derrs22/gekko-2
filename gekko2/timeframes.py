"""Completed UTC bars from validated daily imports, without fetching or filling gaps.

Period completeness describes the supplied sessions, not an exchange-calendar
certification. A leading period is omitted when its start predates the import.
The daily import's existing 400-row limit remains unchanged.
"""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from itertools import groupby


TIMEFRAMES = {"daily": "Daily", "weekly": "Weekly", "monthly": "Monthly"}


def validate_timeframe(value):
    if not isinstance(value, str) or value not in TIMEFRAMES:
        raise ValueError("Choose a supported timeframe: daily, weekly or monthly")
    return value


def aggregate_rows(rows, timeframe, now):
    """Copy daily rows or combine only closed weekly/monthly UTC periods."""
    timeframe = validate_timeframe(timeframe)
    if not isinstance(now, datetime) or now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("Timeframe aggregation requires a timezone-aware clock")
    now = now.astimezone(timezone.utc)
    entries = []
    for row in rows:
        at = datetime.fromisoformat(row["at"])
        if at.tzinfo is None or at.utcoffset() is None or at > now:
            raise ValueError("Every session timestamp must be timezone-aware and not in the future")
        entries.append((at.astimezone(timezone.utc).date(), row))
    if timeframe == "daily":
        return [dict(row) for _, row in entries]
    if not entries:
        return []

    def period_start(entry):
        day = entry[0]
        return day - timedelta(days=day.weekday()) if timeframe == "weekly" else day.replace(day=1)

    bars = []
    for start, grouped in groupby(entries, period_start):
        end = (start + timedelta(days=7) if timeframe == "weekly" else
               start.replace(year=start.year + (start.month == 12), month=start.month % 12 + 1))
        if start < entries[0][0] or end > now.date():
            continue
        sessions = [row for _, row in grouped]
        bar = {"at": sessions[-1]["at"], "close": sessions[-1]["close"],
               "volume": str(sum((Decimal(row["volume"]) for row in sessions), Decimal(0)))}
        if all(all(row.get(key) is not None for key in ("open", "high", "low")) for row in sessions):
            bar.update(open=sessions[0]["open"],
                       high=str(max(Decimal(row["high"]) for row in sessions)),
                       low=str(min(Decimal(row["low"]) for row in sessions)))
        bars.append(bar)
    return bars


def timeframe_window(window, timeframe, now):
    """Retain raw daily freshness/provenance while exposing selected-timeframe bars."""
    rows = aggregate_rows(window["rows"], timeframe, now)
    return {**window, "rows": rows, "count": len(rows), "timeframe": timeframe,
            "dailyCount": len(window["rows"]), "lastBarAt": rows[-1]["at"] if rows else None}
