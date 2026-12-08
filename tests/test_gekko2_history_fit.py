"""History-fit metadata uses real completed periods without mutating research inputs."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from gekko2.local_api import PaperWorkspace
from gekko2.paper_research import PaperResearch
from gekko2.timeframes import TIMEFRAMES, aggregate_rows


def imported(tmp_path, dates):
    state = PaperWorkspace(tmp_path / "history-fit.db")
    state.save_library({"version": 0, "selected": ["trend", "breakout"]})
    csv = "timestamp,close,volume\n" + "\n".join(
        f"{day.isoformat()},{100 + index},1000" for index, day in enumerate(dates)
    )
    state.research_action("import_history", {
        "version": 0, "symbol": "NVDA", "source": "Fictional history-fit fixture",
        "completed": True, "csv": csv,
    })
    return state


def snapshot_at(state, at):
    class FixedClock(datetime):
        @classmethod
        def now(cls, tz=None):
            assert tz == timezone.utc
            return at

    with patch("gekko2.paper_research.datetime", FixedClock):
        return PaperResearch(state).snapshot()


def september_dates():
    return [datetime(2026, 9, 1, 21, tzinfo=timezone.utc) + timedelta(days=index)
            for index in range(30)]


def test_all_timeframe_counts_match_saved_rows_and_do_not_write_events(tmp_path):
    state = imported(tmp_path, september_dates())
    now = datetime(2026, 10, 1, tzinfo=timezone.utc)
    before = deepcopy(PaperResearch(state).windows())
    parameters = deepcopy(state.library())
    with patch.object(state.events, "append", side_effect=AssertionError("Snapshot must not write")):
        window = snapshot_at(state, now)["windows"][0]
    assert window["barCounts"] == {
        frame: len(aggregate_rows(before["NVDA"]["rows"], frame, now)) for frame in TIMEFRAMES
    } == {"daily": 30, "weekly": 3, "monthly": 1}
    assert window["count"] == window["dailyCount"] == window["barCount"] == 30
    assert window["lastAt"] == before["NVDA"]["lastAt"]
    assert "rows" not in window
    assert PaperResearch(state).windows() == before
    assert state.library() == parameters


def test_counts_follow_utc_period_closure_without_relabeling_data_freshness(tmp_path):
    state = imported(tmp_path, september_dates())
    before = snapshot_at(state, datetime(2026, 9, 30, 22, tzinfo=timezone.utc))["windows"][0]
    after = snapshot_at(state, datetime(2026, 10, 1, tzinfo=timezone.utc))["windows"][0]
    next_week = snapshot_at(state, datetime(2026, 10, 5, tzinfo=timezone.utc))["windows"][0]
    assert before["barCounts"] == {"daily": 30, "weekly": 3, "monthly": 0}
    assert after["barCounts"] == {"daily": 30, "weekly": 3, "monthly": 1}
    assert next_week["barCounts"] == {"daily": 30, "weekly": 4, "monthly": 1}
    assert before["lastAt"] == after["lastAt"] == next_week["lastAt"]


def test_sparse_valid_daily_csv_is_not_given_an_invented_eighty_week_cap(tmp_path):
    end = datetime(2026, 9, 28, 21, tzinfo=timezone.utc)
    dates = [end - timedelta(days=7 * index) for index in reversed(range(400))]
    state = imported(tmp_path, dates)
    window = snapshot_at(state, datetime(2026, 10, 1, tzinfo=timezone.utc))["windows"][0]
    assert window["dailyCount"] == 400
    assert window["barCounts"]["weekly"] == 399 > 80
    assert window["barCounts"]["monthly"] == len(aggregate_rows(
        PaperResearch(state).windows()["NVDA"]["rows"], "monthly",
        datetime(2026, 10, 1, tzinfo=timezone.utc),
    ))
    assert state.library()["parameters"]["trend"]["slow"] == 200


def test_counts_are_independent_of_selected_frame_and_keep_custom_parameters(tmp_path):
    state = imported(tmp_path, september_dates())
    parameters = deepcopy(state.library()["parameters"])
    parameters["trend"] = {"fast": 5, "slow": 25}
    expected = {"daily": 30, "weekly": 3, "monthly": 1}
    raw = deepcopy(PaperResearch(state).windows())
    for frame in TIMEFRAMES:
        state.save_library({"version": state.library()["version"], "selected": ["trend", "breakout"],
                            "timeframe": frame, "parameters": parameters})
        window = snapshot_at(state, datetime(2026, 10, 1, tzinfo=timezone.utc))["windows"][0]
        assert window["barCounts"] == expected
        assert window["timeframe"] == frame and window["barCount"] == expected[frame]
        assert state.library()["parameters"] == parameters
        assert PaperResearch(state).windows() == raw


def test_snapshot_captures_one_clock_for_all_counts_and_selected_frame(tmp_path):
    state = imported(tmp_path, september_dates())
    state.save_library({"version": state.library()["version"], "selected": ["trend"], "timeframe": "monthly"})
    calls = []

    class CrossingClock(datetime):
        @classmethod
        def now(cls, tz=None):
            assert tz == timezone.utc
            calls.append(True)
            return datetime(2026, 9, 30, 22, tzinfo=timezone.utc) if len(calls) == 1 else datetime(2026, 10, 5, tzinfo=timezone.utc)

    with patch("gekko2.paper_research.datetime", CrossingClock):
        window = PaperResearch(state).snapshot()["windows"][0]
    assert len(calls) == 1
    assert window["barCount"] == window["barCounts"]["monthly"] == 0
    assert window["barCounts"]["weekly"] == 3
