from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import json
import sqlite3
import threading
from unittest.mock import patch

import pytest

from gekko2.access_control import ActorContext, AuthorizationError, WorkspaceRole
from gekko2.event_store import StreamVersionConflict
from gekko2.local_api import PaperWorkspace, make_server
from gekko2.local_history import LocalHistory
from gekko2.local_history_sync import LocalHistorySync
from gekko2.local_scanner import start_scanner
from gekko2.paper_desk import DeskBlocked
from gekko2.paper_research import PaperResearch
from tests.test_gekko2_local_history import setup, bars, Transport, body


def clock():
    return datetime.now(timezone.utc).replace(hour=12, minute=0, second=0, microsecond=0)


def ready(tmp_path, monkeypatch):
    state = setup(tmp_path, monkeypatch)
    LocalHistory(state).fetch(body(), Transport())
    LocalHistorySync(state).configure({"version": 0, "enabled": True})
    state.members.grant(state.actor, state.workspace, "test-recovery-owner", WorkspaceRole.OWNER)
    return state


def test_default_and_enable_prerequisites_permissions_and_stale_writes(tmp_path, monkeypatch):
    state = setup(tmp_path, monkeypatch)
    sync = LocalHistorySync(state)
    assert not state.snapshot()["historySync"]["enabled"]
    transport = Transport()
    assert sync.tick(clock(), transport) is False and not transport.calls
    for request in ({"version": 0, "enabled": 1}, {"version": True, "enabled": False},
                    {"version": 0, "enabled": False, "symbol": "AAPL"}):
        with pytest.raises(ValueError):
            sync.configure(request)
    with pytest.raises(DeskBlocked, match="Fetch at least"):
        sync.configure({"version": 0, "enabled": True})
    LocalHistory(state).fetch(body(), Transport())
    monkeypatch.delenv("GEKKO2_ALPACA_DATA_FREE_PLAN")
    with pytest.raises(DeskBlocked):
        sync.configure({"version": 0, "enabled": True})
    monkeypatch.setenv("GEKKO2_ALPACA_DATA_FREE_PLAN", "1")
    sync.configure({"version": 0, "enabled": True})
    with pytest.raises(StreamVersionConflict):
        sync.configure({"version": 0, "enabled": False})
    state.members.grant(state.actor, state.workspace, "viewer", WorkspaceRole.VIEWER)
    state.actor = ActorContext("viewer")
    with pytest.raises(AuthorizationError):
        sync.configure({"version": 1, "enabled": False})


def test_unchanged_history_and_daily_claim_survive_restart_without_ai_or_orders(tmp_path, monkeypatch):
    state = ready(tmp_path, monkeypatch)
    before = PaperResearch(state).versions()
    transport = Transport()
    assert LocalHistorySync(state).tick(clock().replace(hour=0, minute=29), transport) is False
    assert LocalHistorySync(state).tick(clock().replace(hour=0, minute=30), transport) is True
    assert PaperResearch(state).versions() == before
    restored = PaperWorkspace(tmp_path / "history.db")
    sync = LocalHistorySync(restored)
    assert sync.tick(clock(), transport) is False
    sync.configure({"version": 1, "enabled": False})
    sync.configure({"version": 2, "enabled": True})
    assert sync.tick(clock(), transport) is False, "Toggle must not reset daily claims"
    assert sync.tick(clock() + timedelta(days=1), transport) is True
    assert len(transport.calls) == 2
    snapshot = restored.snapshot()
    result = snapshot["historySync"]["latest"][0]
    assert result["status"] == "unchanged" and result["lastSuccessAt"]
    assert "actor" not in snapshot["historySync"] and "fake-data" not in json.dumps(snapshot)
    assert snapshot["research"]["runs"] == snapshot["desk"]["proposals"] == snapshot["llm"]["items"] == []
    assert snapshot["journal"] == []


def test_updated_provider_history_reloads_shared_chart_and_preserves_manual_csv(tmp_path, monkeypatch):
    state = ready(tmp_path, monkeypatch)
    rows = "timestamp,close,volume\n" + "\n".join(
        f"{item['t']},100,1000" for item in bars()["bars"])
    state.research_action("import_history", {"version": 1, "symbol": "MSFT", "source": "My CSV", "csv": rows, "completed": True})
    original_csv = PaperResearch(state).windows()["MSFT"]
    state.save_library({"version": 0, "selected": ["trend"], "timeframe": "weekly"})
    payload = bars()
    payload["bars"][-1].update(c=200, h=201)
    transport = Transport(payload=payload)
    assert LocalHistorySync(state).tick(clock(), transport)
    assert state.snapshot()["research"]["version"] == 3
    assert state.snapshot()["historySync"]["eligibleSymbols"] == ["AAPL"]
    assert PaperResearch(state).windows()["MSFT"] == original_csv
    assert state.market_history("AAPL")["timeframe"] == "weekly"
    assert LocalHistorySync(state).snapshot()["latest"][0]["status"] == "updated"


def test_two_workers_reserve_only_one_request_across_connections(tmp_path, monkeypatch):
    state = ready(tmp_path, monkeypatch)
    started, finish = threading.Event(), threading.Event()
    def wait():
        started.set()
        assert finish.wait(5)
    transport = Transport(action=wait)
    other = PaperWorkspace(tmp_path / "history.db")
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(LocalHistorySync(state).tick, clock(), transport)
        assert started.wait(5)
        assert LocalHistorySync(other).tick(clock(), transport) is False
        finish.set()
        assert first.result(timeout=5) is True
    assert len(transport.calls) == 1
    assert LocalHistorySync(other).tick(clock(), transport) is False


@pytest.mark.parametrize("change", ["disabled", "source", "removed", "settings", "revoked", "stop"])
def test_changes_during_request_discard_response(tmp_path, monkeypatch, change):
    state = ready(tmp_path, monkeypatch)
    before = PaperResearch(state).windows()["AAPL"]
    stop = threading.Event()
    def action():
        if change == "disabled":
            LocalHistorySync(state).configure({"version": 1, "enabled": False})
        elif change == "source":
            PaperResearch(state).save_window({"version": 1, "symbol": "AAPL", "source": "My replacement"}, before["rows"], provenance="manual_csv")
        elif change == "removed":
            state.research_action("remove_history", {"version": 1, "symbol": "AAPL"})
        elif change == "settings":
            state.save_library({"version": 0, "selected": ["trend"]})
        elif change == "revoked":
            state.members.grant(state.actor, state.workspace, state.actor.user_id, WorkspaceRole.VIEWER)
        else:
            stop.set()
    payload = bars();payload["bars"][-1].update(c=200,h=201)
    assert LocalHistorySync(state).tick(clock(), Transport(payload=payload, action=action), stop)
    result = state.events.load("daily-history-sync-runs:personal")[-1].payload
    assert result["status"] == "blocked"
    window = PaperResearch(state).windows().get("AAPL")
    if change == "source":
        assert window["provenance"] == "manual_csv"
    elif change == "removed":
        assert window is None
    else:
        assert window == before


@pytest.mark.parametrize("status", [401, 429, 500])
def test_failed_daily_requests_preserve_history_and_never_retry_today(tmp_path, monkeypatch, status):
    state = ready(tmp_path, monkeypatch)
    before = PaperResearch(state).windows()
    transport = Transport(status)
    sync = LocalHistorySync(state)
    assert sync.tick(clock(), transport)
    assert sync.snapshot()["latest"][0]["status"] == "blocked"
    assert sync.tick(clock() + timedelta(hours=2), transport) is False
    assert len(transport.calls) == 1 and PaperResearch(state).windows() == before
    assert len(state.events.load("local-alpaca-history-attempts")) == 2


def test_revocation_before_tick_and_corrupt_ledger_make_no_request(tmp_path, monkeypatch):
    state = ready(tmp_path, monkeypatch)
    transport = Transport()
    state.members.grant(state.actor, state.workspace, state.actor.user_id, WorkspaceRole.VIEWER)
    assert LocalHistorySync(state).tick(clock(), transport)
    assert not transport.calls
    assert LocalHistorySync(state).snapshot()["latest"][0]["status"] == "blocked"
    with sqlite3.connect(state.events.path) as db:
        db.execute("UPDATE events SET payload_json='{}' WHERE stream_id=?", ("daily-history-sync:personal",))
    with pytest.raises(DeskBlocked, match="audit"):
        LocalHistorySync(state).tick(clock() + timedelta(days=1), transport)
    assert not transport.calls


def test_interrupted_claim_is_not_replayed_and_worker_is_opt_in(tmp_path, monkeypatch):
    state = ready(tmp_path, monkeypatch)
    at = clock() - timedelta(minutes=2)
    state.events.append("daily-history-sync-runs:personal", "DAILY_HISTORY_SYNC_RESERVED",
                        {"symbol": "AAPL", "at": at.isoformat(), "status": "reserved", "reason": "Started"}, "interrupted", occurred_at=at)
    restored = PaperWorkspace(tmp_path / "history.db")
    sync = LocalHistorySync(restored)
    assert sync.snapshot(clock())["latest"][0]["status"] == "incomplete"
    assert sync.tick(clock(), Transport()) is False
    with patch("gekko2.local_scanner.LocalHistorySync.tick", return_value=False) as history_tick, patch("gekko2.local_scanner.LocalScanner.tick", return_value=False) as research_tick:
        stop, thread = start_scanner(restored)
        try:
            # Worker invokes both independent jobs; it never starts an AI job.
            for _ in range(100):
                if research_tick.called:
                    break
                threading.Event().wait(0.01)
            assert history_tick.called and research_tick.called
        finally:
            stop.set();thread.join(timeout=2)
        assert not thread.is_alive()


def test_old_provider_response_never_replaces_newer_saved_evidence(tmp_path, monkeypatch):
    state = ready(tmp_path, monkeypatch)
    payload = bars();payload["bars"].pop()
    before = PaperResearch(state).windows()
    assert LocalHistorySync(state).tick(clock(), Transport(payload=payload))
    assert LocalHistorySync(state).snapshot()["latest"][0]["status"] == "blocked"
    assert PaperResearch(state).windows() == before


def test_daily_sync_http_requires_pairing_and_returns_audited_version(tmp_path, monkeypatch):
    import http.client
    state = ready(tmp_path, monkeypatch)
    server = make_server(state, "fixture-pairing-key-for-isolated-tests", port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True);thread.start()
    def call(key, version=1):
        connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
        connection.request("PUT", "/research/history-sync", json.dumps({"version": version, "enabled": False}),
                           {"Authorization": f"Bearer {key}", "Origin": "http://127.0.0.1:3002", "Content-Type": "application/json"})
        response = connection.getresponse(); data = json.loads(response.read());connection.close()
        return response.status, data
    try:
        assert call("wrong")[0] == 401
        status, snapshot = call("fixture-pairing-key-for-isolated-tests")
        assert status == 200 and not snapshot["historySync"]["enabled"] and snapshot["historySync"]["version"] == 2
        assert call("fixture-pairing-key-for-isolated-tests")[0] == 409
    finally:
        server.shutdown();server.server_close();thread.join(timeout=2)
