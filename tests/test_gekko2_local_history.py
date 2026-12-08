from datetime import datetime, timedelta, timezone
from unittest.mock import patch
import json
import sqlite3

import pytest

from gekko2.access_control import ActorContext, AuthorizationError, WorkspaceRole
from gekko2.event_store import StreamVersionConflict
from gekko2.integrations.base import IntegrationError, TransportResponse
from gekko2.local_api import PaperWorkspace
from gekko2.local_history import AlpacaHistoryTransport, LocalHistory, completed_rows
from gekko2.paper_desk import DeskBlocked


def bars():
    end = datetime.now(timezone.utc).replace(hour=4, minute=0, second=0, microsecond=0)-timedelta(days=1)
    dates = []
    while len(dates) < 200:
        if end.weekday() < 5:
            dates.append(end)
        end -= timedelta(days=1)
    return {"symbol":"AAPL", "next_page_token":None, "bars":[{"t":d.isoformat(), "o":100+i/2, "h":101+i/2, "l":99+i/2, "c":100+i/2, "v":1000} for i,d in enumerate(reversed(dates))]}


class Transport:
    def __init__(self, status=200, payload=None, action=None):
        self.calls, self.status, self.payload, self.action = [], status, payload, action
    def request(self, *args, **kwargs):
        self.calls.append((args,kwargs))
        if self.action:
            self.action()
        return TransportResponse(self.status, self.payload if self.payload is not None else bars())


def setup(tmp_path, monkeypatch):
    monkeypatch.setenv("GEKKO2_ALPACA_DATA_KEY", "fake-data-key")
    monkeypatch.setenv("GEKKO2_ALPACA_DATA_SECRET", "fake-data-secret")
    monkeypatch.setenv("GEKKO2_ALPACA_DATA_FREE_PLAN", "1")
    return PaperWorkspace(tmp_path / "history.db")


def body(version=0):
    return {"version":version,"symbol":"AAPL","confirmed":True}


def test_free_history_request_provenance_restart_and_no_orders(tmp_path, monkeypatch):
    state = setup(tmp_path,monkeypatch)
    transport = Transport()
    LocalHistory(state).fetch(body(),transport)
    snapshot = PaperWorkspace(tmp_path / "history.db").snapshot()
    window = snapshot["research"]["windows"][0]
    assert window["count"] == 200 and window["provenance"] == "alpaca:iex"
    assert window["completedAttested"] is False
    assert "rows" not in window and "fake-data" not in str(snapshot)
    assert not snapshot["desk"]["proposals"]
    args,kwargs = transport.calls[0]
    assert args == ("GET","https://data.alpaca.markets/v2/stocks/AAPL/bars")
    assert kwargs["params"]["feed"] == "iex" and kwargs["params"]["adjustment"] == "split"
    assert snapshot["historySource"]["requestsToday"] == 1
    state.desk_action("configure", {"version":0,"capital":"10000","tradeRisk":"1","portfolioRisk":"5","exposure":"100","feeBps":"10"})
    state.save_library({"version":0,"selected":["trend"]})
    state.desk_action("observe", {"symbol":"AAPL","price":"199.5","effectiveAt":datetime.now(timezone.utc).isoformat()})
    from gekko2.paper_research import PaperResearch
    research = state.research_action("run", {"id":"provider-proof","quantity":"1","stopPercent":"2","versions":PaperResearch(state).versions()})["research"]["runs"][0]
    assert research["candidates"][0]["status"] == "ready"
    draft = state.research_action("promote", {"runId":research["id"],"candidateId":research["candidates"][0]["id"]})["desk"]["proposals"][0]
    assert "IEX single-exchange" in draft["summary"] and "user-imported CSV" not in draft["summary"]
    assert draft["orderStatus"] is None and state.reviews()["items"][0]["status"] == "pending"


def test_missing_setup_authority_confirmation_and_versions_make_no_request(tmp_path,monkeypatch):
    state = setup(tmp_path,monkeypatch)
    transport = Transport()
    monkeypatch.delenv("GEKKO2_ALPACA_DATA_FREE_PLAN")
    with pytest.raises(DeskBlocked,match="Configure"):
        LocalHistory(state).fetch(body(),transport)
    monkeypatch.setenv("GEKKO2_ALPACA_DATA_FREE_PLAN","1")
    with pytest.raises(DeskBlocked,match="Confirm"):
        LocalHistory(state).fetch({**body(),"confirmed":False},transport)
    with pytest.raises(StreamVersionConflict):
        LocalHistory(state).fetch(body(1),transport)
    owner = state.actor
    state.members.grant(owner,state.workspace,"viewer",WorkspaceRole.VIEWER)
    state.actor = ActorContext("viewer")
    with pytest.raises(AuthorizationError):
        LocalHistory(state).fetch(body(),transport)
    assert not transport.calls


def test_rate_limit_failure_is_durable_and_does_not_retry(tmp_path,monkeypatch):
    state = setup(tmp_path,monkeypatch)
    transport = Transport(429)
    with pytest.raises(DeskBlocked,match="rate_limit"):
        LocalHistory(state).fetch(body(),transport)
    restored = PaperWorkspace(tmp_path / "history.db")
    with pytest.raises(DeskBlocked,match="cooling down"):
        LocalHistory(restored).fetch(body(),transport)
    assert restored.snapshot()["historySource"]["requestsToday"] == 1
    assert not restored.snapshot()["research"]["windows"] and len(transport.calls) == 1


@pytest.mark.parametrize("change",["symbol","page","current","unordered","nan","volume","missing","timezone"])
def test_invalid_provider_history_is_not_imported(tmp_path,monkeypatch,change):
    state = setup(tmp_path,monkeypatch)
    payload = bars()
    if change == "symbol": payload["symbol"] = "MSFT"
    if change == "page": payload["next_page_token"] = "more"
    if change == "current": payload["bars"][-1]["t"] = datetime.now(timezone.utc).isoformat()
    if change == "unordered": payload["bars"].reverse()
    if change == "nan": payload["bars"][-1]["c"] = "NaN"
    if change == "volume": payload["bars"][-1]["v"] = -1
    if change == "missing": del payload["bars"][-1]["v"]
    if change == "timezone": payload["bars"][-1]["t"] = "2020-01-01"
    with pytest.raises(DeskBlocked):
        LocalHistory(state).fetch(body(),Transport(payload=payload))
    assert not state.snapshot()["research"]["windows"]
    assert state.snapshot()["historySource"]["requestsToday"] == 1


def test_inputs_changed_in_flight_block_import_without_refunding(tmp_path,monkeypatch):
    state = setup(tmp_path,monkeypatch)
    transport = Transport(action=lambda:state.save_library({"version":0,"selected":["trend"]}))
    with pytest.raises(StreamVersionConflict):
        LocalHistory(state).fetch(body(),transport)
    assert not state.snapshot()["research"]["windows"]
    assert state.snapshot()["historySource"]["requestsToday"] == 1


def test_budget_is_global_across_workspaces_and_corruption_blocks_fetch(tmp_path,monkeypatch):
    state = setup(tmp_path,monkeypatch)
    for i in range(12):
        LocalHistory(state).fetch(body(state.snapshot()["research"]["version"]),Transport())
    other = PaperWorkspace(tmp_path / "history.db",workspace="other")
    transport = Transport()
    with pytest.raises(DeskBlocked,match="budget"):
        LocalHistory(other).fetch(body(),transport)
    with sqlite3.connect(state.events.path) as connection:
        row = connection.execute("SELECT sequence,payload_json FROM events WHERE stream_id=? LIMIT 1",("local-alpaca-history-attempts",)).fetchone()
        payload = json.loads(row[1]);payload["changed"] = True
        connection.execute("UPDATE events SET payload_json=? WHERE sequence=?",(json.dumps(payload),row[0]))
    with pytest.raises(DeskBlocked,match="audit"):
        LocalHistory(other).fetch(body(),transport)
    assert not transport.calls


def test_transport_cannot_reach_broker_other_host_or_paid_feed():
    transport = AlpacaHistoryTransport()
    with pytest.raises(IntegrationError):
        transport.request("POST","https://paper-api.alpaca.markets/v2/orders",headers={},params={})
    with pytest.raises(IntegrationError):
        transport.request("GET","https://data.alpaca.markets/v2/stocks/AAPL/bars",headers={},params={"feed":"sip"})


def test_later_failure_does_not_shorten_existing_rate_limit_cooldown(tmp_path,monkeypatch):
    state = setup(tmp_path,monkeypatch)
    until = datetime.now(timezone.utc)+timedelta(minutes=5)
    def overlapping_failure():
        state.events.append("local-alpaca-history-circuit", "HISTORY_PROVIDER_BLOCKED",
                            {"until":until.isoformat(),"code":"rate_limit"},"overlapping-rate-limit")
    with pytest.raises(DeskBlocked,match="provider_unavailable"):
        LocalHistory(state).fetch(body(),Transport(500,action=overlapping_failure))
    assert datetime.fromisoformat(state.events.load("local-alpaca-history-circuit")[-1].payload["until"]) >= until


def test_complete_candles_survive_restart_and_invalid_bounds_block_import(tmp_path, monkeypatch):
    from gekko2.paper_research import PaperResearch
    state = setup(tmp_path, monkeypatch)
    LocalHistory(state).fetch(body(), Transport())
    restored = PaperWorkspace(tmp_path / "history.db")
    candle = PaperResearch(restored).windows()["AAPL"]["rows"][-1]
    assert {k: candle[k] for k in ("open", "high", "low", "close")} == {
        "open": "199.5", "high": "200.5", "low": "198.5", "close": "199.5"}
    for field, value in (("h", 1), ("l", 1000), ("o", "NaN")):
        payload = bars()
        payload["bars"][-1][field] = value
        with pytest.raises((DeskBlocked, ValueError)):
            completed_rows(payload, "AAPL", datetime.now(timezone.utc))
    payload = bars()
    del payload["bars"][-1]["o"]
    with pytest.raises(DeskBlocked, match="missing"):
        completed_rows(payload, "AAPL", datetime.now(timezone.utc))
