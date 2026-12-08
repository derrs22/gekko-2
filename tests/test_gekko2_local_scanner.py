from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
import sqlite3

import pytest

from gekko2.access_control import ActorContext, AuthorizationError, WorkspaceRole
from gekko2.local_api import PaperWorkspace
from gekko2.local_scanner import LocalScanner, start_scanner
from gekko2.paper_desk import DeskBlocked
from tests.test_gekko2_paper_research import ready


def settings(version=0, **changes):
    return {"version":version,"enabled":True,"intervalMinutes":15,"quantity":"1","stopPercent":"2",**changes}


def test_disabled_default_enable_restart_no_orders_and_concurrent_deduplication(tmp_path):
    state = ready(tmp_path)
    scanner = LocalScanner(state)
    assert not scanner.snapshot()["enabled"] and not scanner.tick()
    state.save_scanner(settings())
    now = datetime.now(timezone.utc)
    def tick(_):
        return LocalScanner(PaperWorkspace(tmp_path / "research.db")).tick(now)
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(tick, range(2))) == [False,True]
    restored = PaperWorkspace(tmp_path / "research.db")
    snapshot = restored.snapshot()
    assert snapshot["scanner"]["enabled"] and snapshot["scanner"]["latest"]["status"] == "completed"
    assert len(snapshot["research"]["runs"]) == 1
    assert not snapshot["desk"]["proposals"] and not snapshot["reviews"]["items"]
    assert not snapshot["desk"]["account"]["positions"]
    assert LocalScanner(restored).tick(now+timedelta(minutes=15))
    assert restored.snapshot()["scanner"]["latest"]["status"] == "unchanged"
    assert len(restored.snapshot()["research"]["runs"]) == 1
    restored.save_scanner(settings(1, enabled=False))
    assert not LocalScanner(restored).tick(now+timedelta(days=1))


def test_new_evidence_runs_and_manual_stages_pause(tmp_path):
    state = ready(tmp_path)
    state.save_scanner(settings())
    scanner = LocalScanner(state)
    now = datetime.now(timezone.utc)
    scanner.tick(now)
    state.desk_action("observe", {"symbol":"AAPL","price":"199.5","effectiveAt":datetime.now(timezone.utc).isoformat()})
    scanner.tick(now+timedelta(minutes=15))
    assert len(state.snapshot()["research"]["runs"]) == 2
    state.save_agents({"version":0,"agents":{a:"manual" for a in state.agent_choices()["agents"]}})
    scanner.tick(now+timedelta(minutes=30))
    assert scanner.snapshot()["latest"]["status"] == "paused"
    assert len(state.snapshot()["research"]["runs"]) == 2
    assert not state.snapshot()["desk"]["proposals"]


def test_revoked_enabler_authority_and_corrupt_scanner_fail_closed(tmp_path):
    state = ready(tmp_path)
    owner = state.actor
    state.members.grant(owner,state.workspace,"editor",WorkspaceRole.EDITOR)
    state.actor = ActorContext("editor")
    state.save_scanner(settings())
    state.actor = owner
    state.members.grant(owner,state.workspace,"editor",WorkspaceRole.VIEWER)
    assert LocalScanner(state).tick()
    assert LocalScanner(state).snapshot()["latest"]["status"] == "blocked"
    assert not state.snapshot()["research"]["runs"]
    with sqlite3.connect(state.events.path) as connection:
        connection.execute("UPDATE events SET payload_json='{}' WHERE stream_id=?",(f"research-scanner:{state.workspace}",))
    with pytest.raises(DeskBlocked,match="audit"):
        LocalScanner(state).tick()
    assert not state.events.load(f"research:{state.workspace}:runs")


def test_scanner_validation_and_atomic_failure(tmp_path):
    state = ready(tmp_path)
    for bad in (settings(enabled="yes"),settings(intervalMinutes=True),settings(intervalMinutes=14),
                settings(intervalMinutes=1441),settings(quantity="NaN"),settings(stopPercent="21")):
        with pytest.raises(ValueError):
            state.save_scanner(bad)
    assert LocalScanner(state).settings()["version"] == 0
    with patch.object(state,"snapshot",side_effect=OSError("fixture failure")),pytest.raises(OSError):
        state.save_scanner(settings())
    assert LocalScanner(state).settings()["version"] == 0
    state.save_agents({"version":0,"agents":{a:"manual" for a in state.agent_choices()["agents"]}})
    with pytest.raises(DeskBlocked,match="Python"):
        state.save_scanner(settings())


def test_worker_stops_cleanly_with_default_disabled(tmp_path):
    state = ready(tmp_path)
    stop,thread = start_scanner(state)
    stop.set();thread.join(timeout=2)
    assert not thread.is_alive() and not state.snapshot()["research"]["runs"]
