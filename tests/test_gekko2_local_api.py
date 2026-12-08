import http.client
import json
import threading
from datetime import datetime, timedelta, timezone
from dataclasses import replace

import pytest

from gekko2.access_control import ActorContext, AuthorizationError, WorkspaceRole
from gekko2.event_store import StreamVersionConflict
from gekko2.journal import ExecutionJournal
from gekko2.local_api import PaperWorkspace, make_server
from gekko2.models import JournalEvent, RuntimeMode


def choices(version=0):
    return {"version": version, "agents": {a: "manual" for a in ("gekko", "hawk", "owl", "beaver", "octopus")}}


def test_choices_survive_restart_and_reject_stale_writes(tmp_path):
    path = tmp_path / "paper.db"
    state = PaperWorkspace(path)
    assert state.save_agents(choices())["choices"]["version"] == 1
    reopened = PaperWorkspace(path)
    assert reopened.snapshot()["choices"]["agents"]["owl"] == "manual"
    with pytest.raises(StreamVersionConflict):
        reopened.save_agents(choices())
    bad = choices(1)
    bad["agents"]["owl"] = "llm"
    with pytest.raises(ValueError):
        reopened.save_agents(bad)


def test_membership_checked_for_every_operation(tmp_path):
    state = PaperWorkspace(tmp_path / "paper.db")
    owner = state.actor
    state.members.grant(owner, state.workspace, "reader", WorkspaceRole.VIEWER)
    state.actor = ActorContext("reader")
    assert state.snapshot()["workspace"] == "personal"
    with pytest.raises(AuthorizationError):
        state.save_agents(choices())
    state.actor = ActorContext("stranger")
    with pytest.raises(AuthorizationError):
        state.snapshot()


def test_journal_is_workspace_and_mode_scoped(tmp_path):
    state = PaperWorkspace(tmp_path / "paper.db")
    journal = ExecutionJournal(state.events)
    for workspace in ("personal", "other"):
        journal.record(JournalEvent(event_id=workspace, workspace_id=workspace,
                       kind="research", source="manual:owl", config_version=1,
                       references=(), payload={"summary": "Private research"}), workspace)
    records = state.snapshot()["journal"]
    assert len(records) == 1
    assert "payload" not in records[0]
    config = state.configs.latest("personal")
    state.configs.save(replace(config, version=2, mode=RuntimeMode.LIVE))
    with pytest.raises(AuthorizationError):
        state.snapshot()


def test_http_auth_origin_paths_and_persistence(tmp_path, monkeypatch):
    state = PaperWorkspace(tmp_path / "paper.db")
    key = "x" * 40
    server = make_server(state, key, port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    def call(path="/workspace", method="GET", body=None, **overrides):
        connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
        headers = {"Origin": "http://127.0.0.1:3002", "Authorization": f"Bearer {key}", "Content-Type": "application/json"}
        headers.update(overrides)
        connection.request(method, path, body=json.dumps(body) if body is not None else None, headers=headers)
        response = connection.getresponse()
        status, data = response.status, json.loads(response.read())
        connection.close()
        return status, data
    try:
        assert call(Authorization="Bearer wrong")[0] == 401
        assert call(Origin="https://hostile.example")[0] == 403
        assert call(Host="attacker.example")[0] == 403
        assert call("/workspace?workspace=other")[0] == 404
        assert call()[0] == 200
        assert call("/agents", "PUT", choices())[0] == 200
        assert call("/agents", "PUT", choices())[0] == 409
        assert call("/agents", "PUT", {"version": True})[0] == 400
        assert call("/orders", "PUT", {})[0] == 404
        assert call("/strategies", "PUT", {"version": 0, "selected": ["trend"]})[0] == 200
        assert call("/strategies", "PUT", {"version": 0, "selected": []})[0] == 409
        assert call("/reviews", "PUT", {"version": 0, "id": "unknown", "decision": "approved"})[0] == 409
        # The history endpoint permits a bounded CSV body larger than ordinary actions.
        end = datetime.now(timezone.utc) - timedelta(days=1)
        csv_data = "timestamp,close,volume\n" + "".join(
            f"{(end - timedelta(days=199-i)).isoformat()},100,1000\n" for i in range(200))
        history = {"version": 0, "symbol": "AAPL", "source": "HTTP test fixture",
                   "csv": csv_data, "completed": True}
        assert len(json.dumps(history)) > 4096
        assert call("/research/history", "PUT", history, Authorization="Bearer wrong")[0] == 401
        status, snapshot = call("/research/history", "PUT", history)
        assert status == 200 and snapshot["research"]["windows"][0]["count"] == 200
        assert "rows" not in snapshot["research"]["windows"][0]
        assert call("/research/history", "PUT", history)[0] == 409
        versions = {"historyVersion": snapshot["research"]["version"],
                    "agentVersion": snapshot["choices"]["version"],
                    "settingsVersion": snapshot["desk"]["settings"]["version"],
                    "libraryVersion": snapshot["library"]["version"],
                    "configVersion": snapshot["configVersion"]}
        run = {"id": "http-proof", "quantity": "1", "stopPercent": "2", "versions": versions}
        status, result = call("/research/run", "PUT", run)
        assert status == 200 and not result["research"]["runs"][0]["candidates"]
        assert "request" not in result["research"]["runs"][0]
        assert call("/research/run", "PUT", run)[0] == 200
        assert call("/research/run", "PUT", {**run, "id": "x" * 5000})[0] == 400
        assert call("/research/proposal", "PUT", {"runId": "missing", "candidateId": "missing"})[0] == 422
        removal = {"version": 1, "symbol": "AAPL"}
        assert call("/research/history/remove", "PUT", removal, Authorization="Bearer wrong")[0] == 401
        status, removed = call("/research/history/remove", "PUT", removal)
        assert status == 200 and not removed["research"]["windows"]
        assert removed["research"]["version"] == 2
        assert call("/research/history/remove", "PUT", removal)[0] == 409
        from unittest.mock import patch
        from gekko2.integrations.base import TransportResponse
        monkeypatch.setenv("GEKKO2_ALPACA_DATA_KEY", "fake-data-key")
        monkeypatch.setenv("GEKKO2_ALPACA_DATA_SECRET", "fake-data-secret")
        monkeypatch.setenv("GEKKO2_ALPACA_DATA_FREE_PLAN", "1")
        with patch("gekko2.local_history.AlpacaHistoryTransport.request", return_value=TransportResponse(429, {})) as request:
            fetch = {"version":2,"symbol":"AAPL","confirmed":True}
            assert call("/research/fetch", "PUT", fetch)[0] == 422
            assert call()[1]["historySource"]["requestsToday"] == 1
            assert call("/research/fetch", "PUT", fetch)[0] == 422
            assert request.call_count == 1


    finally:
        server.shutdown()
        server.server_close()
        thread.join()


def test_incomplete_http_headers_expire_before_authentication(tmp_path, monkeypatch):
    import socket
    monkeypatch.setattr("gekko2.local_api.LOCAL_HTTP_TIMEOUT_SECONDS", 0.1)
    state = PaperWorkspace(tmp_path / "paper.db")
    server = make_server(state, "x" * 40, port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    connection = socket.create_connection(("127.0.0.1", server.server_port), timeout=2)
    try:
        connection.sendall(b"GET /workspace HTTP/1.1\r\nHost:")
        assert connection.recv(1) == b""
        assert state.agent_choices()["version"] == 0
    finally:
        connection.close()
        server.shutdown()
        server.server_close()
        thread.join()


def test_local_http_worker_limit_closes_excess_connections(tmp_path, monkeypatch):
    import socket
    monkeypatch.setattr("gekko2.local_api.MAX_LOCAL_CONNECTIONS", 1)
    state = PaperWorkspace(tmp_path / "paper.db")
    server = make_server(state, "x" * 40, port=0)
    reserved = server.slots.acquire(blocking=False)
    assert reserved
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    connection = socket.create_connection(("127.0.0.1", server.server_port), timeout=2)
    try:
        assert connection.recv(1) == b""
    finally:
        connection.close()
        server.slots.release()
        server.shutdown()
        server.server_close()
        thread.join()


def test_capabilities_distinguish_catalog_from_operational_authority(tmp_path):
    snapshot = PaperWorkspace(tmp_path / "paper.db").snapshot()
    capabilities = snapshot["capabilities"]
    assert capabilities["researchStrategies"] == ["breakout", "mean_reversion", "rotation", "trend"]
    assert not any(capabilities[name] for name in ("liveOrders", "automaticOrders", "customRuleBuilder", "financialPlanning"))
    assert capabilities["news"] == snapshot["researchTools"]["ready"]
    assert capabilities["llmConnections"] == 5
    catalog = {item["id"]:item["researchSupported"] for item in snapshot["library"]["catalog"]}
    assert catalog["trend"] and not catalog["pairs"] and not catalog["momentum"]
