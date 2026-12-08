import pytest
from gekko2.local_adaptation import LocalAdaptation
from gekko2.paper_desk import DeskBlocked
from gekko2.access_control import ActorContext, AuthorizationError
from tests.test_gekko2_paper_research import ready,run,promote

def policy(automatic=True):
    return {"version":0,"enabled":True,"automatic":automatic,"boundaries":{"trend":{"fast":{"minimum":10,"maximum":30}}}}

def proposal():
    return {"id":"adapt-one","runId":"test-run","strategy":"trend","changes":{"fast":25},"reason":"User requested a different fast average; compare current signals."}

def test_automatic_atomic_change_and_replay(tmp_path):
    state=ready(tmp_path);result,_=run(state)
    state.adaptation_action("configure",policy())
    state.adaptation_action("propose",proposal())
    assert state.library()["parameters"]["trend"]["fast"]==25
    assert LocalAdaptation(state).snapshot()["items"][0]["status"]=="applied"
    assert LocalAdaptation(state).snapshot()["items"][0]["evidence"][0]["symbol"]=="AAPL"
    state.adaptation_action("propose",proposal())
    assert state.library()["version"]==2
    with pytest.raises(DeskBlocked,match="inputs changed"):promote(state,result)
    assert not state.snapshot()["desk"]["proposals"]

def test_review_and_policy_drift(tmp_path):
    state=ready(tmp_path);run(state);state.adaptation_action("configure",policy(False))
    state.adaptation_action("propose",proposal())
    assert state.library()["parameters"]["trend"]["fast"]==50
    state.adaptation_action("configure",{**policy(False),"version":1})
    with pytest.raises(DeskBlocked,match="boundaries changed"):state.adaptation_action("decide",{"id":"adapt-one","decision":"apply"})
    state.adaptation_action("decide",{"id":"adapt-one","decision":"reject"})
    assert LocalAdaptation(state).snapshot()["items"][0]["status"]=="rejected"

def test_validation_no_risk_changes_and_rollback(tmp_path):
    state=ready(tmp_path);run(state);state.adaptation_action("configure",policy())
    for changes in ({"fast":31},{"fast":True},{"tradeRisk":2},{"fast":100,"slow":50}):
        with pytest.raises((DeskBlocked,ValueError)):state.adaptation_action("propose",{**proposal(),"changes":changes})
    assert not LocalAdaptation(state).snapshot()["items"] and state.library()["version"]==1
    state.actor=ActorContext("unknown")
    with pytest.raises(AuthorizationError):state.adaptation_action("propose",proposal())

def test_review_applies_once_and_preserves_account(tmp_path):
    state=ready(tmp_path);run(state);state.adaptation_action("configure",policy(False))
    account=state.snapshot()["desk"]["account"]
    state.adaptation_action("propose",proposal())
    for _ in range(2):state.adaptation_action("decide",{"id":"adapt-one","decision":"apply"})
    assert state.library()["version"]==2 and state.snapshot()["desk"]["account"]==account


def test_restart_and_stale_evidence_block_approval(tmp_path):
    from gekko2.local_api import PaperWorkspace
    state=ready(tmp_path);run(state);state.adaptation_action("configure",policy(False))
    state.adaptation_action("propose",proposal())
    restored=PaperWorkspace(tmp_path/"research.db")
    assert LocalAdaptation(restored).snapshot()["items"][0]["status"]=="pending"
    restored.save_library({"version":1,"selected":["trend","breakout"]})
    with pytest.raises(DeskBlocked,match="evidence changed"):restored.adaptation_action("decide",{"id":"adapt-one","decision":"apply"})
    assert restored.library()["parameters"]["trend"]["fast"]==50


def test_corrupt_research_run_blocks_adaptation(tmp_path):
    import sqlite3
    state=ready(tmp_path);run(state);state.adaptation_action("configure",policy())
    with sqlite3.connect(tmp_path/"research.db") as connection:
        connection.execute("UPDATE events SET event_hash='tampered' WHERE stream_id='research:personal:runs'")
    with pytest.raises(DeskBlocked,match="audit failed"):state.adaptation_action("propose",proposal())
    assert not LocalAdaptation(state).snapshot()["items"] and state.library()["version"]==1
