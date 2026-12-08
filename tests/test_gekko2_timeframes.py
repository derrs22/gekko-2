"""Aggregation uses only supplied completed sessions and closed UTC periods."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone

import pytest

from gekko2.timeframes import TIMEFRAMES, aggregate_rows, timeframe_window, validate_timeframe


def row(day, close="10", volume="1", **candle):
    return {"at": f"{day}T21:00:00+00:00", "close": close, "volume": volume, **candle}


def now(day):
    return datetime.fromisoformat(f"{day}T00:00:00+00:00")


@pytest.mark.parametrize("value", ["daily", "weekly", "monthly"])
def test_supported_timeframes(value):
    assert validate_timeframe(value) == value
    assert TIMEFRAMES[value] == value.title()


@pytest.mark.parametrize("value", [None, True, 1, [], {}, "hourly", "Daily", " daily"])
def test_unsupported_timeframes_fail_closed(value):
    with pytest.raises(ValueError, match="timeframe"):
        validate_timeframe(value)
    with pytest.raises(ValueError, match="timeframe"):
        aggregate_rows([], value, now("2026-10-10"))


def test_daily_parity_and_window_metadata_without_mutation():
    rows = [row("2026-10-01", "11"), row("2026-10-02", "12")]
    window = {"id": "history-1", "symbol": "AAPL", "source": "User CSV",
              "provenance": "manual_csv", "completedAttested": True,
              "rows": rows, "count": 2, "lastAt": rows[-1]["at"]}
    original = deepcopy(window)
    result = timeframe_window(window, "daily", now("2026-10-03"))
    assert result == {**original, "timeframe": "daily", "dailyCount": 2, "lastBarAt": rows[-1]["at"]}
    assert result is not window and result["rows"] is not rows
    result["rows"][0]["close"] = "999"
    assert window == original


def test_weekly_excludes_current_midweek_period_and_sums_decimal_candles():
    rows = [row("2026-09-28", "12", "0.1", open="10.0", high="15.00", low="9"),
            row("2026-10-02", "80", "0.2", open="12", high="100.0", low="7"),
            row("2026-10-05", "999", "1000", open="80", high="1000", low="70")]
    original = deepcopy(rows)
    bars = aggregate_rows(rows, "weekly", now("2026-10-07"))
    assert bars == [{"at": rows[1]["at"], "open": "10.0", "high": "100.0", "low": "7",
                     "close": "80", "volume": "0.3"}]
    assert rows == original


def test_leading_partial_week_and_unclosed_week_are_not_used():
    days = ["2026-09-30", "2026-10-02", "2026-10-05", "2026-10-09", "2026-10-12"]
    rows = [row(day, str(index + 10)) for index, day in enumerate(days)]
    window = {"id": "raw", "source": "Manual", "provenance": "manual_csv", "rows": rows,
              "count": 5, "lastAt": rows[-1]["at"]}
    result = timeframe_window(window, "weekly", datetime(2026, 10, 12, 22, tzinfo=timezone.utc))
    assert result["rows"] == [{"at": rows[3]["at"], "close": "13", "volume": "2"}]
    assert result["count"] == 1 and result["dailyCount"] == 5
    assert result["lastAt"] == rows[-1]["at"]
    assert result["lastBarAt"] == rows[3]["at"]
    assert result["id"] == "raw" and result["provenance"] == "manual_csv"


@pytest.mark.parametrize("start,end,boundary", [
    ("2023-12-01", "2023-12-31", "2024-01-01"),
    ("2024-02-01", "2024-02-29", "2024-03-01"),
    ("2025-02-01", "2025-02-28", "2025-03-01"),
])
def test_month_and_year_boundaries_close_only_at_next_utc_month(start, end, boundary):
    rows = [row(start, "10"), row(end, "20")]
    assert aggregate_rows(rows, "monthly", now(boundary) - timedelta(seconds=1)) == []
    assert aggregate_rows(rows, "monthly", now(boundary)) == [
        {"at": rows[-1]["at"], "close": "20", "volume": "2"}]


def test_leading_partial_month_is_excluded_without_certifying_exchange_calendar():
    rows = [row("2024-01-02"), row("2024-01-31"), row("2024-02-01"), row("2024-02-29")]
    assert aggregate_rows(rows, "monthly", now("2024-03-01")) == [
        {"at": rows[-1]["at"], "close": "10", "volume": "2"}]


def test_period_membership_uses_utc_instead_of_timestamp_local_date():
    rows = [row("2024-02-01"), {"at": "2024-03-01T00:30:00+08:00", "close": "20", "volume": "1"}]
    assert aggregate_rows(rows, "monthly", now("2024-03-01")) == [
        {"at": rows[-1]["at"], "close": "20", "volume": "2"}]


@pytest.mark.parametrize("last_candle", [{}, {"open": "10", "high": "12"}])
def test_mixed_or_partial_candles_remain_close_only(last_candle):
    rows = [row("2026-09-28", open="10", high="12", low="9"), row("2026-10-02", **last_candle)]
    assert aggregate_rows(rows, "weekly", now("2026-10-05")) == [
        {"at": rows[-1]["at"], "close": "10", "volume": "2"}]


def test_zero_completed_bars_is_valid_and_keeps_raw_freshness():
    rows = [row("2026-10-06"), row("2026-10-07")]
    window = {"id": "raw", "rows": rows, "count": 2, "lastAt": rows[-1]["at"]}
    result = timeframe_window(window, "weekly", now("2026-10-08"))
    assert result["rows"] == [] and result["count"] == 0 and result["dailyCount"] == 2
    assert result["lastAt"] == rows[-1]["at"] and result["lastBarAt"] is None
    assert aggregate_rows([], "monthly", now("2026-10-08")) == []


@pytest.mark.parametrize("timeframe", ["daily", "weekly", "monthly"])
@pytest.mark.parametrize("at", ["2026-10-11T21:00:00+00:00", "2026-10-01T21:00:00"])
def test_future_or_naive_session_timestamps_are_never_used(timeframe, at):
    with pytest.raises(ValueError, match="timestamp"):
        aggregate_rows([{**row("2026-10-01"), "at": at}], timeframe, now("2026-10-10"))


def test_aggregation_requires_timezone_aware_clock():
    with pytest.raises(ValueError, match="timezone"):
        aggregate_rows([], "weekly", datetime(2026, 10, 10))
