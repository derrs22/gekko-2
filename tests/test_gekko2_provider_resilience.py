"""Provider failures remain bounded, durable, and cannot shorten a cooldown."""
from datetime import datetime, timezone

import pytest

from gekko2.integrations.base import TransportResponse
from gekko2.local_api import PaperWorkspace
from gekko2.local_quotes import LocalQuotes
from gekko2.paper_desk import DeskBlocked
from gekko2.research_tools import ResearchTools


class Transport:
    def __init__(self, status=200, payload=None, action=None):
        self.status, self.payload, self.action = status, payload or {}, action
        self.calls = 0

    def request(self, *args, **kwargs):
        self.calls += 1
        if self.action:
            self.action()
        return TransportResponse(self.status, self.payload)


def quote_source(tmp_path, monkeypatch):
    monkeypatch.setenv("GEKKO2_FINNHUB_API_KEY", "synthetic-review-key")
    monkeypatch.setenv("GEKKO2_FINNHUB_FREE_PLAN", "1")
    state = PaperWorkspace(tmp_path / "quotes.db")
    quotes = LocalQuotes(state)
    quotes.select({"version": 0, "provider": "finnhub"})
    return state, quotes


def test_overlapping_quote_failure_preserves_rate_limit_cooldown(tmp_path, monkeypatch):
    state, quotes = quote_source(tmp_path, monkeypatch)

    def finish_other_request():
        with pytest.raises(DeskBlocked, match="rate_limit"):
            quotes.fetch({"symbol": "MSFT"}, Transport(429))

    transport = Transport(500, action=finish_other_request)
    with pytest.raises(DeskBlocked, match="provider_unavailable"):
        quotes.fetch({"symbol": "AAPL"}, transport)
    circuits = state.events.load("local-finnhub-circuit")
    assert len(circuits) == 2
    assert datetime.fromisoformat(circuits[-1].payload["until"]) >= datetime.fromisoformat(circuits[0].payload["until"])
    assert len(state.events.load("local-finnhub-attempts")) == 2
    restored = LocalQuotes(PaperWorkspace(tmp_path / "quotes.db"))
    with pytest.raises(DeskBlocked, match="cooling down"):
        restored.fetch({"symbol": "AAPL"}, transport)
    assert transport.calls == 1 and not state.events.load("desk:personal:quotes")


def test_overlapping_news_failure_preserves_rate_limit_cooldown(tmp_path):
    state = PaperWorkspace(tmp_path / "news.db")
    tools = ResearchTools(state)
    tools.connect({"provider": "finnhub", "key": "synthetic-review-key", "confirmed": True})
    tools.select({"provider": "finnhub"})

    def finish_other_request():
        with pytest.raises(DeskBlocked, match="rate_limit"):
            tools.fetch({"id": "review-second", "symbol": "MSFT", "consent": True}, Transport(429))

    transport = Transport(500, action=finish_other_request)
    with pytest.raises(DeskBlocked, match="provider_unavailable"):
        tools.fetch({"id": "review-first", "symbol": "AAPL", "consent": True}, transport)
    circuits = state.events.load("research-tools:personal:circuit:finnhub")
    assert len(circuits) == 2
    assert datetime.fromisoformat(circuits[-1].payload["until"]) >= datetime.fromisoformat(circuits[0].payload["until"])
    assert len(state.events.load("local-research-tool-attempts")) == 2
    restored = ResearchTools(PaperWorkspace(tmp_path / "news.db"))
    restored.connect({"provider": "finnhub", "key": "synthetic-review-key", "confirmed": True})
    with pytest.raises(DeskBlocked, match="Owl needs"):
        restored.fetch({"id": "review-third", "symbol": "AAPL", "consent": True}, transport)
    assert transport.calls == 1 and not state.events.load("research-tools:personal:evidence")


@pytest.mark.parametrize("price,timestamp", [
    ("NaN", None), ("sNaN", None), ("Infinity", None), (100, 10 ** 100),
    (100, float("inf")),
])
def test_malformed_quote_is_normalized_counted_and_never_recorded(tmp_path, monkeypatch, price, timestamp):
    state, quotes = quote_source(tmp_path, monkeypatch)
    transport = Transport(payload={"c": price, "t": timestamp or int(datetime.now(timezone.utc).timestamp())})
    with pytest.raises(DeskBlocked, match="invalid_response"):
        quotes.fetch({"symbol": "AAPL"}, transport)
    assert len(state.events.load("local-finnhub-attempts")) == 1
    assert state.events.load("local-finnhub-circuit")[-1].payload["code"] == "invalid_response"
    assert not state.events.load("desk:personal:quotes")
    with pytest.raises(DeskBlocked, match="cooling down"):
        quotes.fetch({"symbol": "AAPL"}, transport)
    assert transport.calls == 1
