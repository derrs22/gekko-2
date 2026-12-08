from datetime import datetime, timedelta, timezone
import json
import sqlite3
from unittest.mock import patch

import pytest

from gekko2.integrations.base import TransportResponse
from gekko2.local_api import PaperWorkspace
from gekko2.local_quotes import FinnhubTransport, LocalQuotes
from gekko2.paper_desk import DeskBlocked


class Transport:
    def __init__(self, status=200, timestamp=None):
        self.status = status
        self.timestamp = timestamp or int(datetime.now(timezone.utc).timestamp())
        self.calls = []
    def request(self, *args, **kwargs):
        self.calls.append((args, kwargs))
        return TransportResponse(self.status, {"c": 100, "t": self.timestamp})


def configured(tmp_path, monkeypatch):
    monkeypatch.setenv("GEKKO2_FINNHUB_API_KEY", "disposable-not-a-real-key")
    monkeypatch.setenv("GEKKO2_FINNHUB_FREE_PLAN", "1")
    state = PaperWorkspace(tmp_path / "quotes.db")
    state.save_provider({"version": 0, "provider": "finnhub"})
    return state


def test_explicit_free_source_and_timestamped_provenance(tmp_path, monkeypatch):
    state = configured(tmp_path, monkeypatch)
    transport = Transport()
    LocalQuotes(state).fetch({"symbol": "AAPL"}, transport)
    data = state.snapshot()
    quote = data["desk"]["quotes"][0]
    assert quote["provider"] == "finnhub" and quote["price"] == "100"
    assert data["quoteSource"]["requestsToday"] == 1
    assert "disposable-not-a-real-key" not in str(data)
    assert transport.calls[0][1]["headers"] == {"X-Finnhub-Token": "disposable-not-a-real-key"}


def test_credentials_and_free_attestation_are_required(tmp_path, monkeypatch):
    monkeypatch.delenv("GEKKO2_FINNHUB_API_KEY", raising=False)
    monkeypatch.delenv("GEKKO2_FINNHUB_FREE_PLAN", raising=False)
    state = PaperWorkspace(tmp_path / "quotes.db")
    with pytest.raises(DeskBlocked):
        state.save_provider({"version": 0, "provider": "finnhub"})
    transport = Transport()
    with pytest.raises(DeskBlocked):
        LocalQuotes(state).fetch({"symbol": "AAPL"}, transport)
    assert not transport.calls


def test_rate_limit_consumes_attempt_and_persists_cooldown(tmp_path, monkeypatch):
    state = configured(tmp_path, monkeypatch)
    transport = Transport(429)
    with pytest.raises(DeskBlocked, match="rate_limit"):
        LocalQuotes(state).fetch({"symbol": "AAPL"}, transport)
    restored = PaperWorkspace(tmp_path / "quotes.db")
    assert restored.snapshot()["quoteSource"]["requestsToday"] == 1
    with pytest.raises(DeskBlocked, match="cooling down"):
        LocalQuotes(restored).fetch({"symbol": "AAPL"}, transport)
    assert len(transport.calls) == 1
    assert restored.snapshot()["desk"]["quotes"] == []


def test_budget_and_stale_quotes_do_not_fallback(tmp_path, monkeypatch):
    state = configured(tmp_path, monkeypatch)
    old = int((datetime.now(timezone.utc) - timedelta(minutes=6)).timestamp())
    with pytest.raises(DeskBlocked, match="stale"):
        LocalQuotes(state).fetch({"symbol": "AAPL"}, Transport(timestamp=old))
    for _ in range(11):
        LocalQuotes(state).fetch({"symbol": "AAPL"}, Transport())
    transport = Transport()
    with pytest.raises(DeskBlocked, match="budget"):
        LocalQuotes(state).fetch({"symbol": "AAPL"}, transport)
    assert not transport.calls
    assert len(state.events.load("local-finnhub-attempts")) == 12


def test_transport_rejects_other_hosts_methods_and_redirects():
    from gekko2.integrations.base import IntegrationError
    from gekko2.local_quotes import NoRedirect
    for url in ("http://finnhub.io/api/v1/quote", "https://attacker.example/quote", "https://finnhub.io/api/v1/quote/../other"):
        with pytest.raises(IntegrationError):
            FinnhubTransport().request("GET", url, headers={})
    with pytest.raises(IntegrationError):
        FinnhubTransport().request("POST", "https://finnhub.io/api/v1/quote", headers={})
    assert NoRedirect().redirect_request(None) is None


@pytest.mark.parametrize("stream", ["local-finnhub-attempts", "local-finnhub-circuit"])
def test_corrupt_provider_budget_blocks_without_network(tmp_path, monkeypatch, stream):
    state = configured(tmp_path, monkeypatch)
    with pytest.raises(DeskBlocked, match="rate_limit"):
        LocalQuotes(state).fetch({"symbol": "AAPL"}, Transport(429))
    with sqlite3.connect(tmp_path / "quotes.db") as db:
        sequence, payload = db.execute("SELECT sequence, payload_json FROM events WHERE stream_id = ? LIMIT 1", (stream,)).fetchone()
        modified = json.loads(payload)
        modified["audit_fixture"] = True
        db.execute("UPDATE events SET payload_json = ? WHERE sequence = ?", (json.dumps(modified), sequence))
    transport = Transport()
    with pytest.raises(DeskBlocked, match="audit failed"):
        LocalQuotes(state).fetch({"symbol": "AAPL"}, transport)
    assert not transport.calls
