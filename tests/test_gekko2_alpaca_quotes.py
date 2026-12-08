"""Latest IEX trades use real source time, shared budgets and no order authority."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from contextlib import nullcontext
import json
import sqlite3
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

from gekko2.access_control import ActorContext, AuthorizationError, WorkspaceRole
from gekko2.alpaca_quotes import AlpacaQuoteTransport, ENDPOINT, latest_observation
from gekko2.integrations.base import IntegrationError, TransportResponse
from gekko2.local_api import PaperWorkspace
from gekko2.local_history import LocalHistory
from gekko2.paper_desk import DeskBlocked, PaperDesk
from tests.test_gekko2_local_history import bars


def payload(now, **trade):
    return {"symbol": "NVDA", "trade": {"p": "185.1234", "t": now.isoformat(), "x": "V", **trade}}


class Transport:
    def __init__(self, result, *, status=200, action=None):
        self.result, self.status, self.action, self.calls = result, status, action, []

    def request(self, *args, **kwargs):
        self.calls.append((args, kwargs))
        if self.action:
            self.action()
        return TransportResponse(self.status, self.result)


def setup(tmp_path):
    state = PaperWorkspace(tmp_path / "latest-trades.db")
    LocalHistory(state).connect({"key": "fake-alpaca-key", "secret": "fake-alpaca-secret", "freeConfirmed": True})
    return state


def test_latest_trade_keeps_price_actual_timestamp_and_provenance(tmp_path):
    state = setup(tmp_path)
    now = datetime.now(timezone.utc)
    at = now - timedelta(seconds=19, microseconds=23456)
    transport = Transport(payload(at))
    saved = []

    def record(observation):
        # Callback shares the same transaction as connection revalidation.
        assert state.events._transaction.get() is not None
        saved.append(observation)

    observation = LocalHistory(state).fetch_quote({"symbol": "NVDA"}, transport, now=now, on_observation=record)
    assert saved == [observation]
    assert observation.price == Decimal("185.1234")
    assert observation.effective_at == at and observation.observed_at == now
    assert observation.provider_id == "alpaca:iex" and not observation.delayed
    assert latest_observation(payload(at), "NVDA", now).observation_id == observation.observation_id
    args, kwargs = transport.calls[0]
    assert args == ("GET", ENDPOINT.format(symbol="NVDA"))
    assert kwargs["params"] == {"feed": "iex", "currency": "USD"}
    assert kwargs["headers"] == {"APCA-API-KEY-ID": "fake-alpaca-key", "APCA-API-SECRET-KEY": "fake-alpaca-secret"}
    assert LocalHistory(state).snapshot(now)["requestsToday"] == 1
    assert not PaperDesk(state).proposals() and not PaperDesk(state).quotes()
    with sqlite3.connect(state.events.path) as connection:
        assert "fake-alpaca" not in repr(connection.execute("SELECT payload_json FROM events").fetchall())


@pytest.mark.parametrize("trade", [
    {"p": None}, {"p": True}, {"p": "NaN"}, {"p": "Infinity"}, {"p": "-1"}, {"p": 0},
    {"t": None}, {"t": "not-a-date"}, {"t": "2026-10-17T12:00:00"}, {"x": "Q"},
])
def test_invalid_latest_trade_never_becomes_evidence(tmp_path, trade):
    state = setup(tmp_path)
    now = datetime.now(timezone.utc)
    saved = []
    transport = Transport(payload(now, **trade))
    with pytest.raises(DeskBlocked):
        LocalHistory(state).fetch_quote({"symbol": "NVDA"}, transport, now=now, on_observation=saved.append)
    assert not saved and not PaperDesk(state).quotes()
    assert len(transport.calls) == 1 and LocalHistory(state).snapshot(now)["requestsToday"] == 1
    assert not state.events.load("local-alpaca-history-circuit")


@pytest.mark.parametrize("age", [-1, 300.000001, 86400])
def test_future_stale_and_previous_close_are_not_retimed(tmp_path, age):
    state = setup(tmp_path)
    now = datetime.now(timezone.utc)
    saved = []
    with pytest.raises(DeskBlocked, match="source timestamp was not changed"):
        LocalHistory(state).fetch_quote({"symbol": "NVDA"}, Transport(payload(now - timedelta(seconds=age))),
                                      now=now, on_observation=saved.append)
    assert not saved


def test_symbol_mismatch_and_missing_trade_are_rejected():
    now = datetime.now(timezone.utc)
    for value in ({"symbol": "AAPL", "trade": payload(now)["trade"]}, {"symbol": "NVDA"},
                  {"symbol": "NVDA", "trade": []}):
        with pytest.raises(DeskBlocked, match="matching IEX trade"):
            latest_observation(value, "NVDA", now)
    assert latest_observation(payload(now-timedelta(minutes=5)), "NVDA", now).age_at(now) == 300


def test_closed_market_price_does_not_cool_down_another_stocks_daily_history(tmp_path):
    state = setup(tmp_path)
    now = datetime.now(timezone.utc)
    latest = Transport(payload(now-timedelta(days=1)))
    with pytest.raises(DeskBlocked, match="market may be closed"):
        LocalHistory(state).fetch_quote({"symbol": "NVDA"}, latest, now=now)
    assert not state.events.load("local-alpaca-history-circuit")
    history = Transport(bars())
    result = LocalHistory(state).fetch({"version": 0, "symbol": "AAPL", "confirmed": True}, history, now=now)
    assert result["status"] == "updated" and len(history.calls) == 1
    assert history.calls[0][0] == ("GET", "https://data.alpaca.markets/v2/stocks/AAPL/bars")
    assert len(latest.calls) == 1 and LocalHistory(state).snapshot(now)["requestsToday"] == 2


def test_missing_connection_consent_authority_or_invalid_input_prevents_network(tmp_path):
    state = setup(tmp_path)
    transport = Transport({})
    for body in ({"symbol": "../NVDA"}, {"symbol": "nvda"}, {"symbol": "NVDA", "key": "ignored"}, {"symbol": True}):
        with pytest.raises(ValueError):
            LocalHistory(state).fetch_quote(body, transport)
    state.history_connection["confirmed"] = False
    with pytest.raises(DeskBlocked, match="Configure"):
        LocalHistory(state).fetch_quote({"symbol": "NVDA"}, transport)
    state.history_connection["confirmed"] = True
    state.members.grant(state.actor, state.workspace, "viewer", WorkspaceRole.VIEWER)
    state.actor = ActorContext("viewer")
    with pytest.raises(AuthorizationError):
        LocalHistory(state).fetch_quote({"symbol": "NVDA"}, transport)
    assert not transport.calls and not state.events.load("local-alpaca-history-attempts")


@pytest.mark.parametrize("change", ["revoke", "replace", "authority", "stop"])
def test_in_flight_revocation_change_or_stop_discards_response(tmp_path, change):
    state = setup(tmp_path)
    now = datetime.now(timezone.utc)
    saved = []
    stopped = []

    def action():
        if change == "revoke":
            LocalHistory(state).connect({"key": "", "secret": "", "freeConfirmed": False})
        elif change == "replace":
            LocalHistory(state).connect({"key": "new-fake-key", "secret": "new-fake-secret", "freeConfirmed": True})
        elif change == "authority":
            state.members.grant(state.actor, state.workspace, "viewer", WorkspaceRole.VIEWER)
            state.actor = ActorContext("viewer")
        else:
            stopped.append(True)

    def guard():
        if stopped:
            raise DeskBlocked("Stopped")

    transport = Transport(payload(now), action=action)
    with pytest.raises((DeskBlocked, AuthorizationError)):
        LocalHistory(state).fetch_quote({"symbol": "NVDA"}, transport, now=now, guard=guard, on_observation=saved.append)
    assert not saved and len(state.events.load("local-alpaca-history-attempts")) == 1


def test_clock_is_checked_after_network_and_again_before_recording(tmp_path):
    state = setup(tmp_path)
    started = datetime.now(timezone.utc)
    saved = []

    class Clock(datetime):
        current = started

        @classmethod
        def now(cls, tz=None):
            return cls.current

    def network_delay():
        Clock.current += timedelta(seconds=2)

    with patch("gekko2.local_history.datetime", Clock), pytest.raises(DeskBlocked, match="five minutes"):
        LocalHistory(state).fetch_quote({"symbol": "NVDA"},
            Transport(payload(started-timedelta(seconds=299)), action=network_delay), on_observation=saved.append)
    assert not saved
    # Final serialization/revalidation can itself use the remaining freshness window.
    Clock.current = started + timedelta(minutes=2)
    calls = []

    def guard():
        calls.append(True)
        if len(calls) == 2:
            Clock.current += timedelta(seconds=2)

    with patch("gekko2.local_history.datetime", Clock), pytest.raises(DeskBlocked, match="became stale"):
        LocalHistory(state).fetch_quote({"symbol": "NVDA"},
            Transport(payload(Clock.current-timedelta(seconds=299))), guard=guard, on_observation=saved.append)
    assert not saved


@pytest.mark.parametrize("status,code", [(401, "authentication"), (403, "authentication"), (429, "rate_limit"), (500, "provider_unavailable")])
def test_failures_reserve_shared_budget_and_cool_down_without_retry(tmp_path, status, code):
    state = setup(tmp_path)
    now = datetime.now(timezone.utc)
    transport = Transport({}, status=status)
    with pytest.raises(DeskBlocked, match=code):
        LocalHistory(state).fetch_quote({"symbol": "NVDA"}, transport, now=now)
    restored = PaperWorkspace(Path(state.events.path))
    LocalHistory(restored).connect({"key": "fake-alpaca-key", "secret": "fake-alpaca-secret", "freeConfirmed": True})
    with pytest.raises(DeskBlocked, match="cooling down"):
        LocalHistory(restored).fetch_quote({"symbol": "NVDA"}, transport, now=now)
    with pytest.raises(DeskBlocked, match="cooling down"):
        LocalHistory(restored).fetch({"version": 0, "symbol": "NVDA", "confirmed": True}, transport, now=now)
    assert LocalHistory(restored).snapshot(now)["requestsToday"] == 1 and len(transport.calls) == 1


@pytest.mark.parametrize("count,minutes", [(12, 0), (40, 2)])
def test_history_and_quotes_share_limits_across_workspaces_and_audit(tmp_path, count, minutes):
    state = setup(tmp_path)
    now = datetime(2026, 10, 17, 16, tzinfo=timezone.utc)
    # History reservations from another local workspace count toward latest-trade reads.
    for i in range(count):
        state.events.append("local-alpaca-history-attempts", "HISTORY_REQUEST_RESERVED", {"requestId": str(i)}, str(i),
                            occurred_at=now-timedelta(minutes=minutes))
    other = PaperWorkspace(Path(state.events.path), workspace="other")
    LocalHistory(other).connect({"key": "fake-other-key", "secret": "fake-other-secret", "freeConfirmed": True})
    transport = Transport(payload(now))
    with pytest.raises(DeskBlocked, match="budget"):
        LocalHistory(other).fetch_quote({"symbol": "NVDA"}, transport, now=now)
    with sqlite3.connect(state.events.path) as connection:
        connection.execute("UPDATE events SET payload_json=? WHERE stream_id=? AND stream_version=1",
                           (json.dumps({"changed": True}), "local-alpaca-history-attempts"))
    with pytest.raises(DeskBlocked, match="audit"):
        LocalHistory(other).fetch_quote({"symbol": "NVDA"}, transport, now=now)
    assert not transport.calls


def test_newer_manual_quote_is_not_replaced_and_callback_failure_rolls_back(tmp_path):
    state = setup(tmp_path)
    now = datetime.now(timezone.utc)
    state.desk_action("observe", {"symbol": "NVDA", "price": "190", "effectiveAt": (now-timedelta(seconds=1)).isoformat()})
    saved = []
    with pytest.raises(DeskBlocked, match="newer observation"):
        LocalHistory(state).fetch_quote({"symbol": "NVDA"}, Transport(payload(now-timedelta(seconds=5))),
                                      now=now, on_observation=saved.append)
    assert not saved and PaperDesk(state).quotes()["NVDA"]["price"] == "190"

    def failed_record(observation):
        state.events.append("quote-test", "TEST", {"symbol": observation.symbol}, "never-committed")
        raise ValueError("record failed")

    with pytest.raises(ValueError, match="record failed"):
        LocalHistory(state).fetch_quote({"symbol": "NVDA"}, Transport(payload(now)), now=now, on_observation=failed_record)
    assert not state.events.load("quote-test")
    assert LocalHistory(state).snapshot(now)["requestsToday"] == 2


@pytest.mark.parametrize("method,url,params", [
    ("POST", "https://paper-api.alpaca.markets/v2/orders", {"feed": "iex", "currency": "USD"}),
    ("GET", "https://example.test/v2/stocks/NVDA/trades/latest", {"feed": "iex", "currency": "USD"}),
    ("GET", ENDPOINT.format(symbol="NVDA"), {"feed": "sip", "currency": "USD"}),
    ("GET", ENDPOINT.format(symbol="NVDA"), {"feed": "iex", "currency": "USD", "url": "other"}),
])
def test_transport_rejects_other_hosts_endpoints_feeds_and_extra_parameters(method, url, params):
    with patch("gekko2.alpaca_quotes.build_opener") as opener, pytest.raises(IntegrationError):
        AlpacaQuoteTransport().request(method, url, headers={}, params=params)
    opener.assert_not_called()


def test_transport_keeps_wire_decimal_disables_proxies_and_bounds_the_response():
    raw = b'{"symbol":"NVDA","trade":{"p":185.123456789123456789,"t":"2026-10-17T16:00:00.123456789Z","x":"V"}}'
    response = SimpleNamespace(status=200, read=Mock(return_value=raw))
    opener = Mock()
    opener.open.return_value = nullcontext(response)
    with patch("gekko2.alpaca_quotes.build_opener", return_value=opener) as factory:
        result = AlpacaQuoteTransport().request("GET", ENDPOINT.format(symbol="NVDA"),
            headers={"APCA-API-KEY-ID": "fake-key", "APCA-API-SECRET-KEY": "fake-secret"},
            params={"feed": "iex", "currency": "USD"})
    assert result.payload["trade"]["p"] == Decimal("185.123456789123456789")
    assert factory.call_args.args[0].proxies == {}
    assert factory.call_args.args[1].redirect_request(None, None, None, None, None, None) is None
    request = opener.open.call_args.args[0]
    assert request.full_url == ENDPOINT.format(symbol="NVDA") + "?feed=iex&currency=USD"
    assert "fake" not in request.full_url and opener.open.call_args.kwargs["timeout"] == 5
    response.read.assert_called_once_with(65537)
    response.read.return_value = b"x" * 65537
    opener.open.return_value = nullcontext(response)
    with patch("gekko2.alpaca_quotes.build_opener", return_value=opener), pytest.raises(IntegrationError, match="too large"):
        AlpacaQuoteTransport().request("GET", ENDPOINT.format(symbol="NVDA"), headers={},
                                      params={"feed": "iex", "currency": "USD"})
