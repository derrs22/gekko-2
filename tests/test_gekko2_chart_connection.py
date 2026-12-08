"""User-owned chart credentials, revocation and restart without provider traffic."""
from copy import copy
from datetime import datetime, timezone
import json
from unittest.mock import patch

import pytest

from gekko2.access_control import ActorContext, AuthorizationError, WorkspaceRole
from gekko2.local_api import PaperWorkspace
from gekko2.local_history import LocalHistory
from gekko2.local_history_sync import LocalHistorySync
from gekko2.paper_desk import DeskBlocked
from tests.test_gekko2_http_acceptance import bridge
from tests.test_gekko2_local_history import Transport, body

CREDENTIALS = {"key": "fictional-chart-key", "secret": "fictional-chart-secret", "freeConfirmed": True}
REMOVED = {"key": "", "secret": "", "freeConfirmed": False}


def test_chart_connection_is_session_only_private_and_makes_no_request(tmp_path, monkeypatch):
    for name in ("GEKKO2_ALPACA_DATA_KEY", "GEKKO2_ALPACA_DATA_SECRET", "GEKKO2_ALPACA_DATA_FREE_PLAN"):
        monkeypatch.delenv(name, raising=False)
    database = tmp_path / "charts.db"
    state = PaperWorkspace(database)
    with patch("gekko2.local_history.AlpacaHistoryTransport.request", side_effect=AssertionError("Connecting must not fetch")):
        snapshot = state.connect_history(CREDENTIALS)
    assert snapshot["historySource"]["configured"] and snapshot["historySource"]["connectionMode"] == "session"
    assert snapshot["historySource"]["requestsToday"] == 0
    assert not snapshot["research"]["windows"] and not snapshot["desk"]["proposals"]
    assert all(value not in json.dumps(snapshot) for value in (CREDENTIALS["key"], CREDENTIALS["secret"]))
    assert all(value.encode() not in database.read_bytes() for value in (CREDENTIALS["key"], CREDENTIALS["secret"]))
    assert not PaperWorkspace(database).snapshot()["historySource"]["configured"]


@pytest.mark.parametrize("change", [{"key": ""}, {"secret": ""}, {"freeConfirmed": False},
                                  {"freeConfirmed": 1}, {"key": "invalid key"}, {"secret": "x" * 513}])
def test_invalid_chart_connection_preserves_previous_credentials(tmp_path, change):
    state = PaperWorkspace(tmp_path / "charts.db")
    state.connect_history(CREDENTIALS)
    before = LocalHistory(state).connection()
    with pytest.raises(ValueError):
        state.connect_history({**CREDENTIALS, **change})
    assert LocalHistory(state).connection() == before


def test_chart_connection_requires_owner_and_authenticated_http(tmp_path):
    state = PaperWorkspace(tmp_path / "charts.db")
    with bridge(state) as call:
        assert call("/research/history-connection", CREDENTIALS, authorization="Bearer wrong")[0] == 401
        assert call("/research/history-connection", CREDENTIALS)[0] == 200
        state.members.grant(state.actor, state.workspace, "editor", WorkspaceRole.EDITOR)
        state.actor = ActorContext("editor")
        assert call("/research/history-connection", REMOVED)[0] == 403
    with pytest.raises(AuthorizationError):
        state.connect_history(REMOVED)


def test_explicit_removal_does_not_fall_back_to_environment_or_news_keys(tmp_path, monkeypatch):
    monkeypatch.setenv("GEKKO2_ALPACA_DATA_KEY", "fictional-env-key")
    monkeypatch.setenv("GEKKO2_ALPACA_DATA_SECRET", "fictional-env-secret")
    monkeypatch.setenv("GEKKO2_ALPACA_DATA_FREE_PLAN", "1")
    state = PaperWorkspace(tmp_path / "charts.db")
    state.tool_action("connect", {"provider": "alpaca", "key": "fictional-news-key", "secret": "fictional-news-secret", "confirmed": True})
    state.connect_history(CREDENTIALS)
    transport = Transport()
    LocalHistory(state).fetch(body(), transport)
    assert transport.calls[0][1]["headers"]["APCA-API-KEY-ID"] == CREDENTIALS["key"]
    actor_copy = copy(state)
    state.connect_history(REMOVED)
    assert not LocalHistory(actor_copy).snapshot()["configured"]
    with pytest.raises(DeskBlocked, match="Connections"):
        LocalHistory(actor_copy).fetch(body(1), transport)
    assert len(transport.calls) == 1 and state.snapshot()["researchTools"]["connections"]["alpaca"]["configured"]
    assert len(state.snapshot()["research"]["windows"]) == 1


@pytest.mark.parametrize("reconnect", [False, True])
def test_connection_rotation_discards_inflight_history_even_after_reconnecting(tmp_path, reconnect):
    state = PaperWorkspace(tmp_path / "charts.db")
    state.connect_history(CREDENTIALS)
    def revoke():
        state.connect_history(REMOVED)
        if reconnect:
            state.connect_history(CREDENTIALS)
    with pytest.raises(DeskBlocked, match="configuration changed"):
        LocalHistory(state).fetch(body(), Transport(action=revoke))
    assert not state.snapshot()["research"]["windows"]
    assert state.snapshot()["historySource"]["requestsToday"] == 1


def test_daily_sync_waits_for_reconnection_without_claiming_the_day(tmp_path, monkeypatch):
    for name in ("GEKKO2_ALPACA_DATA_KEY", "GEKKO2_ALPACA_DATA_SECRET", "GEKKO2_ALPACA_DATA_FREE_PLAN"):
        monkeypatch.delenv(name, raising=False)
    database = tmp_path / "charts.db"
    state = PaperWorkspace(database)
    state.connect_history(CREDENTIALS)
    LocalHistory(state).fetch(body(), Transport())
    state.save_history_sync({"version": 0, "enabled": True})
    restored = PaperWorkspace(database)
    sync = LocalHistorySync(restored)
    now = datetime.now(timezone.utc).replace(hour=12, minute=0)
    transport = Transport()
    assert sync.tick(now, transport) is False
    assert not transport.calls and not sync.snapshot()["latest"]
    restored.connect_history(CREDENTIALS)
    assert sync.tick(now, transport) is True and len(transport.calls) == 1
    assert sync.snapshot()["latest"][0]["status"] == "unchanged"
    assert not restored.snapshot()["desk"]["proposals"]
