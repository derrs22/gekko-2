"""One saved timeframe governs chart, research and bounded adaptation evidence."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import patch

import pytest

from gekko2.event_store import StreamVersionConflict
from gekko2.indicator_evidence import indicator_evidence
from gekko2.local_api import PaperWorkspace
from gekko2.paper_desk import DeskBlocked
from gekko2.paper_research import PaperResearch, signal
from tests.test_gekko2_paper_research import daily_csv, promote, ready, run


def choose(state, timeframe, **changes):
    library = state.library()
    return state.save_library({"version": library["version"], "selected": library["selected"],
                               "timeframe": timeframe, **changes})


def weekly_setup(tmp_path):
    state = ready(tmp_path)
    parameters = state.library()["parameters"]
    parameters["trend"].update(fast=5, slow=20)
    choose(state, "weekly", parameters=parameters, indicators=["sma", "rsi"])
    return state


def test_timeframe_defaults_survives_restart_and_omitted_fields_preserve_it(tmp_path):
    state = ready(tmp_path)
    assert state.library()["timeframe"] == "daily"
    assert set(state.library()["supportedTimeframes"]) == {"daily", "weekly", "monthly"}
    choose(state, "monthly")
    state = PaperWorkspace(tmp_path / "research.db")
    assert state.library()["timeframe"] == "monthly"
    state.save_library({"version": 2, "selected": ["trend", "breakout"]})
    state.save_library({"version": 3, "selected": ["trend"], "indicators": ["sma"]})
    assert state.library()["timeframe"] == "monthly" and state.library()["indicators"] == ["sma"]
    with pytest.raises(StreamVersionConflict):
        state.save_library({"version": 3, "selected": ["trend"], "timeframe": "daily"})
    assert state.library()["timeframe"] == "monthly" and state.library()["version"] == 4
    assert PaperResearch(state).windows()["AAPL"]["count"] == 200


@pytest.mark.parametrize("timeframe", ["hourly", "1m", "automatic", None, [], 1])
def test_unsupported_timeframe_changes_nothing(tmp_path, timeframe):
    state = ready(tmp_path)
    before = state.library()
    with pytest.raises(ValueError):
        choose(state, timeframe)
    assert state.library() == before


def test_chart_research_indicators_and_filters_share_weekly_rows(tmp_path):
    state = weekly_setup(tmp_path)
    rules = state.agent_choices()["rules"]
    rules["hawk"]["conditions"] = [{"metric": "sma20", "operator": "gt", "value": "100"}]
    state.save_rules({"version": 0, "rules": rules})
    chart = state.market_history("AAPL")
    raw = PaperResearch(state).windows()["AAPL"]
    assert chart["timeframe"] == "weekly" and chart["libraryVersion"] == 2
    assert chart["count"] == len(chart["rows"]) < chart["dailyCount"] == 200
    with patch("gekko2.paper_research.signal", wraps=signal) as strategy:
        result, _ = run(state)
    assert strategy.call_args.args[1] == chart["rows"]
    assert result["timeframe"] == "weekly" and len(result["candidates"]) == 1
    candidate = result["candidates"][0]
    assert candidate["timeframe"] == "weekly" and candidate["barCount"] == chart["count"]
    assert candidate["status"] == "ready"
    assert Decimal(candidate["referencePrice"]) == Decimal(raw["rows"][-1]["close"])
    expected_mean = sum(Decimal(r["close"]) for r in chart["rows"][-20:]) / 20
    assert Decimal(candidate["ruleChecks"][0]["actual"]) == expected_mean
    evidence = result["indicatorEvidence"][0]
    assert evidence["timeframe"] == "weekly" and evidence["barCount"] == chart["count"]
    assert evidence["indicators"] == indicator_evidence(chart["rows"], state.library()["indicators"])
    sma = next(item for item in evidence["indicators"] if item["id"] == "sma")
    assert chart["overlays"][0]["points"][-1]["value"] == sma["values"]["value"]
    assert PaperResearch(state).windows()["AAPL"] == raw


def test_monthly_insufficient_history_never_shortens_parameters_or_falls_back(tmp_path):
    state = ready(tmp_path)
    choose(state, "monthly", indicators=["sma", "ema"])
    result, _ = run(state)
    chart = state.market_history("AAPL")
    assert chart["timeframe"] == "monthly" and chart["count"] < 20
    candidate = result["candidates"][0]
    assert candidate["timeframe"] == "monthly" and candidate["status"] != "ready"
    assert candidate["parameters"] == {"fast": 50, "slow": 200}
    assert "200" in candidate["explanation"]
    assert all(i["status"] == "unavailable" for i in result["indicatorEvidence"][0]["indicators"])
    assert all(i["status"] == "unavailable" and not i["points"] for i in chart["overlays"])
    assert not state.reviews()["items"]


def test_no_completed_monthly_bucket_is_safely_blocked(tmp_path):
    now = datetime(2026, 10, 30, 23, tzinfo=timezone.utc)
    state = PaperWorkspace(tmp_path / "empty-period.db")
    state.save_library({"version": 0, "selected": ["trend"], "indicators": ["obv"], "timeframe": "monthly"})
    text = daily_csv(list(range(100, 120)), end=datetime(2026, 10, 29, 21, tzinfo=timezone.utc))
    with patch("gekko2.paper_research.datetime") as clock:
        clock.now.return_value = now
        clock.fromisoformat.side_effect = datetime.fromisoformat
        state.research_action("import_history", {"version": 0, "symbol": "AAPL", "source": "Synthetic completed daily rows",
                                                "completed": True, "csv": text})
        result, _ = run(state)
    candidate = result["candidates"][0]
    assert candidate["barCount"] == 0 and candidate["status"] == "blocked"
    assert result["indicatorEvidence"][0]["indicators"][0]["status"] == "unavailable"
    assert not state.reviews()["items"]


def test_timeframe_change_invalidates_research_approval_and_simulation(tmp_path):
    state = ready(tmp_path)
    result, _ = run(state)
    draft = promote(state, result)["desk"]["proposals"][0]
    state.decide_review({"id": draft["id"], "version": state.reviews()["version"], "decision": "approved"})
    other, previous_body = run(state, id="awaiting-review")
    choose(state, "weekly")
    with pytest.raises(StreamVersionConflict):
        state.research_action("run", {**previous_body, "id": "outdated-inputs"})
    with pytest.raises(DeskBlocked, match="inputs changed"):
        promote(state, other)
    with pytest.raises(DeskBlocked, match="Configuration changed"):
        state.desk_action("execute", {"id": draft["id"]})
    assert state.events.find("research-run:personal:test-run").payload["timeframe"] == "daily"
    assert not state.events.load(draft["intentId"])


def test_pending_approval_cannot_survive_a_timeframe_change(tmp_path):
    state = ready(tmp_path)
    result, _ = run(state)
    draft = promote(state, result)["desk"]["proposals"][0]
    choose(state, "monthly")
    with pytest.raises(ValueError, match="configuration changed"):
        state.decide_review({"id": draft["id"], "version": state.reviews()["version"], "decision": "approved"})
    assert state.reviews()["items"][0]["status"] == "pending"


def test_adaptation_uses_selected_rows_and_preserves_timeframe(tmp_path):
    state = weekly_setup(tmp_path)
    result, _ = run(state)
    chart = state.market_history("AAPL")
    state.adaptation_action("configure", {"version": 0, "enabled": True, "automatic": False,
                                          "boundaries": {"trend": {"fast": {"minimum": 5, "maximum": 10}}}})
    with patch("gekko2.local_adaptation.signal", wraps=signal) as strategy:
        state.adaptation_action("propose", {"id": "weekly-adaptation", "runId": result["id"], "strategy": "trend",
                                             "changes": {"fast": 6}, "reason": "Compare a user-approved bar period"})
    assert all(call.args[1] == chart["rows"] for call in strategy.call_args_list)
    draft = state.snapshot()["adaptation"]["items"][0]
    assert draft["timeframe"] == "weekly"
    state.adaptation_action("decide", {"id": "weekly-adaptation", "decision": "apply"})
    assert state.library()["timeframe"] == "weekly" and state.library()["parameters"]["trend"]["fast"] == 6


def test_adaptation_retains_source_run_cutoff_across_a_weekly_boundary(tmp_path):
    state = ready(tmp_path)
    choose(state, "weekly")
    latest = datetime.fromisoformat(PaperResearch(state).windows()["AAPL"]["lastAt"])
    boundary = latest.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=7 - latest.weekday())
    run_at, adaptation_at = boundary - timedelta(minutes=1), boundary + timedelta(minutes=1)
    state.adaptation_action("configure", {"version": 0, "enabled": True, "automatic": False,
                                          "boundaries": {"trend": {"fast": {"minimum": 20, "maximum": 60}}}})
    with patch("gekko2.paper_research.datetime") as research_clock, patch("gekko2.local_adaptation.datetime") as adaptation_clock:
        research_clock.fromisoformat.side_effect = datetime.fromisoformat
        adaptation_clock.fromisoformat.side_effect = datetime.fromisoformat
        research_clock.now.return_value = run_at
        result, _ = run(state)
        frozen_rows = PaperResearch(state).analysis_windows(run_at)["AAPL"]["rows"]
        assert len(PaperResearch(state).analysis_windows(adaptation_at)["AAPL"]["rows"]) == len(frozen_rows) + 1
        research_clock.now.return_value = adaptation_at
        adaptation_clock.now.return_value = adaptation_at
        with patch("gekko2.local_adaptation.signal", wraps=signal) as strategy:
            state.adaptation_action("propose", {"id": "boundary-adaptation", "runId": result["id"], "strategy": "trend",
                                                 "changes": {"fast": 45}, "reason": "Compare against the frozen source run"})
        assert all(call.args[1] == frozen_rows for call in strategy.call_args_list)
        draft = state.snapshot()["adaptation"]["items"][0]
        assert draft["evidence"][0]["barCount"] == len(frozen_rows)
