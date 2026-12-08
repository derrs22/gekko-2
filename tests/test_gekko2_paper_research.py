from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import patch

import pytest

from gekko2.access_control import ActorContext, AuthorizationError, WorkspaceRole
from gekko2.event_store import StreamVersionConflict
from gekko2.local_api import PaperWorkspace
from gekko2.paper_desk import DeskBlocked
from gekko2.paper_research import PaperResearch, parse_daily_csv, signal


def daily_csv(prices, end=None):
    end = end or datetime.now(timezone.utc).replace(hour=21, minute=0, second=0, microsecond=0) - timedelta(days=1)
    times = []
    cursor = end
    while len(times) < len(prices):
        if cursor.weekday() < 5:
            times.append(cursor)
        cursor -= timedelta(days=1)
    return "timestamp,close,volume\n" + "\n".join(f"{at.isoformat()},{p},1000" for at, p in zip(reversed(times), prices))


def ready(tmp_path, strategy="trend", prices=None):
    state = PaperWorkspace(tmp_path / "research.db")
    state.desk_action("configure", {"version": 0, "capital": "10000", "tradeRisk": "1", "portfolioRisk": "5", "exposure": "100", "feeBps": "10"})
    state.save_library({"version": 0, "selected": [strategy]})
    prices = prices or [100 + i / 2 for i in range(200)]
    state.desk_action("observe", {"symbol": "AAPL", "price": str(prices[-1]), "effectiveAt": datetime.now(timezone.utc).isoformat()})
    state.research_action("import_history", {"version": 0, "symbol": "AAPL", "source": "Fictional test fixture", "completed": True, "csv": daily_csv(prices)})
    return state


def run(state, **options):
    body = {"id": "test-run", "quantity": "10", "stopPercent": "2", "versions": PaperResearch(state).versions(), **options}
    return state.research_action("run", body)["research"]["runs"][0], body


def promote(state, research):
    return state.research_action("promote", {"runId": research["id"], "candidateId": research["candidates"][0]["id"]})


def test_python_trace_draft_approval_and_fill_survive_restart(tmp_path):
    state = ready(tmp_path)
    result, body = run(state)
    assert result["candidates"][0]["status"] == "ready"
    assert {s["agent"] for s in result["stages"]} == {"octopus", "hawk", "owl", "beaver", "gekko"}
    assert not state.snapshot()["desk"]["proposals"] and not state.reviews()["items"]
    assert "rows" not in state.snapshot()["research"]["windows"][0]
    initial_events = len(state.events.load("research:personal:runs"))
    state.research_action("run", body)
    assert len(state.events.load("research:personal:runs")) == initial_events
    data = promote(state, result)
    draft = data["desk"]["proposals"][0]
    assert draft["researchSource"] == "python:owl" and draft["historyId"]
    assert draft["orderStatus"] is None and data["reviews"]["items"][0]["status"] == "pending"
    with pytest.raises(DeskBlocked, match="approval"):
        state.desk_action("execute", {"id": draft["id"]})
    state.decide_review({"id": draft["id"], "version": state.reviews()["version"], "decision": "approved"})
    filled = state.desk_action("execute", {"id": draft["id"]})
    assert filled["desk"]["proposals"][0]["orderStatus"] == "filled"
    assert any(e["source"] == "python:owl" and e["kind"] == "research" for e in filled["journal"])
    restored = PaperWorkspace(tmp_path / "research.db")
    assert restored.snapshot()["research"]["runs"][0]["id"] == result["id"]
    assert restored.snapshot()["desk"]["account"] == filled["desk"]["account"]


def test_risk_sizing_and_idempotent_concurrent_promotion(tmp_path):
    state = ready(tmp_path)
    result, _ = run(state, quantity="10000")
    candidate = result["candidates"][0]
    assert 0 < Decimal(candidate["quantity"]) < 10000
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(lambda _: promote(PaperWorkspace(tmp_path / "research.db"), result), range(2)))
    assert len(state.snapshot()["desk"]["proposals"]) == 1
    assert len(state.reviews()["items"]) == 1
    assert not state.snapshot()["desk"]["account"]["positions"]


def test_changed_choices_history_or_versions_block_stale_research(tmp_path):
    state = ready(tmp_path)
    result, body = run(state)
    with pytest.raises(StreamVersionConflict):
        state.research_action("run", {**body, "quantity": "20"})
    state.save_agents({"version": 0, "agents": {a: "manual" for a in state.agent_choices()["agents"]}})
    with pytest.raises(DeskBlocked, match="inputs changed"):
        promote(state, result)
    paused, _ = run(state, id="manual-run")
    assert not paused["candidates"] and all(s["status"] == "waiting" for s in paused["stages"])
    with pytest.raises(StreamVersionConflict):
        state.research_action("run", {**body, "id": "old-versions"})


def test_new_history_invalidates_generated_draft_and_rollbacks_are_atomic(tmp_path):
    state = ready(tmp_path)
    result, _ = run(state)
    original = state.events.append
    def failing(*args, **kwargs):
        if len(args) > 1 and args[1] == "RESEARCH_PROPOSAL_PREPARED":
            raise OSError("test disk failure")
        return original(*args, **kwargs)
    with patch.object(state.events, "append", side_effect=failing), pytest.raises(OSError):
        promote(state, result)
    assert not state.snapshot()["desk"]["proposals"] and not state.reviews()["items"]
    draft = promote(state, result)["desk"]["proposals"][0]
    state.decide_review({"id": draft["id"], "version": state.reviews()["version"], "decision": "approved"})
    state.research_action("import_history", {"version": 1, "symbol": "AAPL", "source": "New fictional fixture", "completed": True, "csv": daily_csv([100 + i / 2 for i in range(200)])})
    with pytest.raises(DeskBlocked, match="inputs or agent choices changed"):
        state.desk_action("execute", {"id": draft["id"]})
    assert not state.snapshot()["desk"]["account"]["positions"]


def test_stale_missing_and_moved_quotes_do_not_create_candidates(tmp_path):
    state = ready(tmp_path)
    state.desk_action("observe", {"symbol": "AAPL", "price": "250", "effectiveAt": datetime.now(timezone.utc).isoformat()})
    result, _ = run(state)
    assert result["candidates"][0]["status"] == "blocked" and "2 percent" in result["candidates"][0]["reason"]
    with pytest.raises(DeskBlocked, match="ready"):
        promote(state, result)
    state = ready(tmp_path / "old")
    state.research_action("import_history", {"version": 1, "symbol": "AAPL", "source": "Old fixture", "completed": True, "csv": daily_csv([100+i/2 for i in range(200)], end=datetime.now(timezone.utc)-timedelta(days=9))})
    result, _ = run(state)
    assert "96 hours" in result["candidates"][0]["reason"]
    state = ready(tmp_path / "freshness")
    later = datetime.now(timezone.utc) + timedelta(minutes=6)
    with patch("gekko2.paper_research.datetime") as clock:
        clock.now.return_value = later
        clock.fromisoformat.side_effect = datetime.fromisoformat
        result, _ = run(state)
    assert "stale" in result["candidates"][0]["reason"]


def test_presets_do_not_include_current_close_in_prior_breakout():
    now = datetime.now(timezone.utc)
    rows = parse_daily_csv(daily_csv([100]*20+[110]).replace(",110,1000", ",110,2000"), now)
    assert signal("breakout", rows)[0]
    assert not signal("breakout", parse_daily_csv(daily_csv([100]*21), now))[0]
    assert signal("mean_reversion", parse_daily_csv(daily_csv([100]*19+[80]), now))[0]
    assert not signal("mean_reversion", parse_daily_csv(daily_csv([100]*20), now))[0]
    assert not signal("trend", rows)[0]


def test_csv_and_permission_boundaries_fail_closed(tmp_path):
    state = ready(tmp_path)
    good = daily_csv([100]*20)
    now = datetime.now(timezone.utc)
    for text in (good.replace(",100,1000", ",NaN,1000"), good.replace("timestamp", "date"),
                 good.replace(",100,1000", ",100,-2"), good.replace("+00:00", ""),
                 daily_csv([100]*20, end=now+timedelta(days=14)), daily_csv([100]*401)):
        with pytest.raises((ValueError, DeskBlocked)):
            parse_daily_csv(text, now)
    rows = good.splitlines()
    with pytest.raises(DeskBlocked, match="ordered"):
        parse_daily_csv("\n".join([rows[0], rows[2], rows[1], *rows[3:]]), now)
    owner = state.actor
    state.members.grant(owner, state.workspace, "reader", WorkspaceRole.VIEWER)
    state.actor = ActorContext("reader")
    with pytest.raises(AuthorizationError):
        run(state)
    state.actor = owner
    other = PaperWorkspace(tmp_path / "research.db", workspace="other")
    assert not other.snapshot()["research"]["runs"]
    with pytest.raises(DeskBlocked, match="not found"):
        other.research_action("promote", {"runId": "test-run", "candidateId": "AAPL:trend"})


def test_unsupported_presets_are_visible_and_not_fabricated(tmp_path):
    state = ready(tmp_path, strategy="pairs")
    result, _ = run(state)
    assert not result["candidates"] and "pairs" in result["stages"][0]["summary"]


def test_remove_history_preserves_audit_invalidates_drafts_and_survives_restart(tmp_path):
    state = ready(tmp_path)
    result, _ = run(state)
    draft = promote(state, result)["desk"]["proposals"][0]
    state.decide_review({"id": draft["id"], "version": state.reviews()["version"], "decision": "approved"})
    account = state.snapshot()["desk"]["account"]
    body = {"version": 1, "symbol": "AAPL"}
    snapshot = state.research_action("remove_history", body)
    assert snapshot["research"]["version"] == 2 and not snapshot["research"]["windows"]
    assert snapshot["desk"]["account"] == account
    assert state.events.load("research:personal:history")[0].payload["rows"]
    assert state.events.verify_stream("research:personal:history")
    with pytest.raises(StreamVersionConflict):
        state.research_action("remove_history", body)
    with pytest.raises(DeskBlocked, match="inputs or agent choices changed"):
        state.desk_action("execute", {"id": draft["id"]})
    unpromoted, _ = run(ready(tmp_path / "promotion"))
    other = PaperWorkspace(tmp_path / "promotion" / "research.db")
    other.research_action("remove_history", body)
    with pytest.raises(DeskBlocked, match="inputs changed"):
        promote(other, unpromoted)
    restored = PaperWorkspace(tmp_path / "research.db")
    assert not restored.snapshot()["research"]["windows"]
    restored.research_action("import_history", {"version": 2, "symbol": "AAPL", "source": "Reimport fixture",
                           "completed": True, "csv": daily_csv([100]*20)})
    assert restored.snapshot()["research"]["windows"][0]["source"] == "Reimport fixture"


def test_removal_frees_watchlist_slot_and_checks_authority_and_conflicts(tmp_path):
    state = ready(tmp_path)
    for i in range(9):
        state.research_action("import_history", {"version": i+1, "symbol": f"TEST{i}", "source": "Fixture",
                             "completed": True, "csv": daily_csv([100]*20)})
    body = {"version": 10, "symbol": "AAPL"}
    owner = state.actor
    state.members.grant(owner, state.workspace, "reader", WorkspaceRole.VIEWER)
    state.actor = ActorContext("reader")
    with pytest.raises(AuthorizationError):
        state.research_action("remove_history", body)
    state.actor = owner
    with pytest.raises(DeskBlocked, match="not in"):
        state.research_action("remove_history", {**body, "symbol": "MISSING"})
    with pytest.raises(ValueError):
        state.research_action("remove_history", {**body, "version": True})
    with pytest.raises(DeskBlocked, match="10 symbols"):
        state.research_action("import_history", {"version": 10, "symbol": "EXTRA", "source": "Fixture",
                             "completed": True, "csv": daily_csv([100]*20)})
    with ThreadPoolExecutor(max_workers=2) as pool:
        def remove(_):
            try:
                PaperWorkspace(tmp_path / "research.db").research_action("remove_history", body)
                return "removed"
            except StreamVersionConflict:
                return "conflict"
        assert sorted(pool.map(remove, range(2))) == ["conflict", "removed"]
    state.research_action("import_history", {"version": 11, "symbol": "EXTRA", "source": "Fixture",
                         "completed": True, "csv": daily_csv([100]*20)})
    assert len(state.snapshot()["research"]["windows"]) == 10


def test_full_candle_csv_preserves_prices_without_fabricating_legacy_fields():
    now = datetime.now(timezone.utc)
    legacy = daily_csv([100] * 20)
    old_rows = parse_daily_csv(legacy, now)
    assert "open" not in old_rows[0]
    lines = legacy.splitlines()
    full = "timestamp,open,high,low,close,volume\n" + "\n".join(
        line.replace(",100,1000", ",99,101,98,100,1000") for line in lines[1:])
    rows = parse_daily_csv(full, now)
    assert rows[0]["open"] == "99" and rows[0]["high"] == "101" and rows[0]["low"] == "98"
    assert signal("mean_reversion", rows) == signal("mean_reversion", old_rows)
    for invalid in (full.replace(",99,101,98,", ",99,97,98,"),
                    full.replace(",99,101,98,", ",NaN,101,98,")):
        with pytest.raises((DeskBlocked, ValueError)):
            parse_daily_csv(invalid, now)


def test_rotation_ranks_aligned_watchlist_and_requires_positive_returns():
    from gekko2.paper_research import rotation_signals
    now = datetime.now(timezone.utc)
    windows = {f"S{i}": {"rows": parse_daily_csv(daily_csv([100]*60+[100+i]), now), "provenance": "manual_csv"}
               for i in range(7)}
    result = rotation_signals(windows)
    assert {s for s, (matched, _, _) in result.items() if matched} == {"S2", "S3", "S4", "S5", "S6"}
    assert "rank 1 of 7" in result["S6"][2] and result["S6"][1] == Decimal("0.06")
    windows["S0"]["rows"][-1]["close"] = "106"
    result = rotation_signals(windows)
    assert "rank 1 of 7" in result["S0"][2] and "rank 2 of 7" in result["S6"][2]
    for mutation in ("short", "dates", "source"):
        altered = {s: {**w, "rows": [dict(r) for r in w["rows"]]} for s,w in windows.items()}
        if mutation == "short": altered["S0"]["rows"] = altered["S0"]["rows"][-60:]
        if mutation == "dates": altered["S0"]["rows"][0]["at"] = "2020-01-01T21:00:00+00:00"
        if mutation == "source": altered["S0"]["provenance"] = "alpaca:iex"
        assert not any(value[0] for value in rotation_signals(altered).values())


def test_rotation_uses_shared_risk_and_keeps_approval_and_version_guards(tmp_path):
    state = ready(tmp_path, strategy="rotation")
    initial, _ = run(state, id="single-symbol")
    assert initial["candidates"][0]["status"] == "no_signal"
    state.research_action("import_history", {"version": 1, "symbol": "MSFT", "source": "Fictional fixture", "completed": True, "csv": daily_csv([100]*200)})
    result, _ = run(state, id="aligned-watchlist", quantity="10000")
    candidate = result["candidates"][0]
    assert candidate["symbol"] == "AAPL" and candidate["status"] == "ready"
    assert 0 < Decimal(candidate["quantity"]) < 10000
    draft = promote(state, result)["desk"]["proposals"][0]
    assert draft["strategyId"] == "rotation" and draft["orderStatus"] is None
    with pytest.raises(DeskBlocked, match="approval"):
        state.desk_action("execute", {"id": draft["id"]})
    state.research_action("remove_history", {"version": 2, "symbol": "MSFT"})
    with pytest.raises(DeskBlocked, match="inputs changed"):
        state.research_action("promote", {"runId":result["id"], "candidateId":"MSFT:rotation"})


def test_saved_parameters_change_results_survive_restart_and_invalidate_drafts(tmp_path):
    state = ready(tmp_path)
    initial, _ = run(state)
    draft = promote(state, initial)["desk"]["proposals"][0]
    state.decide_review({"id":draft["id"], "version":state.reviews()["version"], "decision":"approved"})
    parameters = state.library()["parameters"]
    parameters["trend"] = {"fast": 10, "slow": 30}
    state.save_library({"version":1,"selected":["trend"],"parameters":parameters})
    restored = PaperWorkspace(tmp_path / "research.db")
    assert restored.library()["parameters"]["trend"] == {"fast":10,"slow":30}
    with pytest.raises(DeskBlocked, match="Configuration changed"):
        restored.desk_action("execute", {"id":draft["id"]})
    fresh, _ = run(restored, id="new-parameters")
    assert fresh["candidates"][0]["parameters"] == {"fast":10,"slow":30}
    assert "SMA(10)" in fresh["candidates"][0]["explanation"]
    restored.save_library({"version":2,"selected":["trend","breakout"]})
    assert restored.library()["parameters"]["trend"]["fast"] == 10
    rows = parse_daily_csv(daily_csv([100]*19+[80]), datetime.now(timezone.utc))
    assert signal("mean_reversion", rows)[0]
    assert not signal("mean_reversion", rows, {"lookback":20,"entry_z":5})[0]
    assert not signal("trend", rows, {"fast":10,"slow":30})[0]
    rows = parse_daily_csv(daily_csv([100]*20+[110]).replace(",110,1000",",110,2000"),datetime.now(timezone.utc))
    assert signal("breakout", rows)[0]
    assert not signal("breakout",rows,{"lookback":20,"volume_multiple":3})[0]


def test_parameter_validation_authority_versions_and_atomic_rollback(tmp_path):
    from copy import deepcopy
    state = ready(tmp_path)
    defaults = state.library()["parameters"]
    invalid = [None]
    for value in (True, float("nan"), float("inf"), 4, 101, 10**1000, 10.5, "10"):
        parameters = deepcopy(defaults);parameters["trend"]["fast"] = value;invalid.append(parameters)
    parameters = deepcopy(defaults);parameters["trend"] = {"fast":50,"slow":20};invalid.append(parameters)
    parameters = deepcopy(defaults);parameters["rotation"]["unknown"] = 1;invalid.append(parameters)
    parameters = deepcopy(defaults);del parameters["rotation"];invalid.append(parameters)
    for parameters in invalid:
        with pytest.raises(ValueError):
            state.save_library({"version":1,"selected":["trend"],"parameters":parameters})
        assert state.library()["version"] == 1
    with pytest.raises(StreamVersionConflict):
        state.save_library({"version":0,"selected":["trend"],"parameters":defaults})
    with patch.object(state, "snapshot", side_effect=OSError("test response failure")), pytest.raises(OSError):
        state.save_library({"version":1,"selected":["trend"],"parameters":defaults})
    assert state.library()["version"] == 1
    owner = state.actor
    state.members.grant(owner,state.workspace,"viewer",WorkspaceRole.VIEWER)
    state.actor = ActorContext("viewer")
    with pytest.raises(AuthorizationError):
        state.save_library({"version":1,"selected":["trend"],"parameters":defaults})


def test_rotation_uses_custom_lookback_and_rank_limit():
    from gekko2.paper_research import rotation_signals
    now = datetime.now(timezone.utc)
    windows = {symbol:{"rows":parse_daily_csv(daily_csv([100]*19+[close]),now),"provenance":"manual_csv"}
               for symbol,close in (("AAPL",110),("MSFT",120))}
    assert not any(value[0] for value in rotation_signals(windows).values())
    result = rotation_signals(windows,{"lookback":10,"selection_count":1})
    assert not result["AAPL"][0] and result["MSFT"][0]
    assert "10-bar" in result["MSFT"][2]
