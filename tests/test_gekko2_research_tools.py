from datetime import datetime, timedelta, timezone
import json
import sqlite3
import subprocess
from unittest.mock import patch

import pytest


def test_nasdaq_alias_is_canonicalized_without_enabling_general_redirects():
    from gekko2.openbb_worker import canonical_url
    original="https://api.nasdaq.com/api/news/topic/articlebysymbol?q=AAPL%7Cstocks"
    assert canonical_url("GET",original)=="https://www.nasdaq.com/api/news/topic/articlebysymbol?q=AAPL%7Cstocks"
    for url in ("https://www.nasdaq.com/redirect?url=https://evil.example", "http://api.nasdaq.com/api/news/test",
                "https://api.nasdaq.com.evil.example/api/news/test", "https://key@api.nasdaq.com/api/news/test"):
        with pytest.raises(ValueError):
            canonical_url("GET",url)

from gekko2.integrations.base import IntegrationError, TransportResponse
from gekko2.local_api import PaperWorkspace
from gekko2.paper_desk import DeskBlocked
from gekko2.openbb_worker import allowed_url
from gekko2.research_tools import (ALPACA_NEWS, FINNHUB_NEWS, OpenBBTransport, ResearchTools,
                                   ResearchTransport, normalize_articles)


def article(**changes):
    return {"title": "Company updates outlook", "url": "https://news.example/company?tracking=1#top",
            "publishedAt": datetime.now(timezone.utc).isoformat(), "summary": "<p>A public research excerpt.</p>", **changes}


class OpenBBMock:
    def __init__(self, callback=None, payload=None):
        self.calls = []
        self.callback = callback
        self.payload = payload if payload is not None else {"articles": [article()]}

    def fetch(self, symbol):
        self.calls.append(symbol)
        if self.callback:
            self.callback()
        return self.payload


class HttpMock:
    def __init__(self, status=200, payload=None, callback=None):
        self.calls = []
        self.status, self.payload, self.callback = status, payload, callback

    def request(self, *args, **kwargs):
        self.calls.append((args, kwargs))
        if self.callback:
            self.callback()
        return TransportResponse(self.status, self.payload or {"articles": [{"headline": "Company updates outlook", "url": "https://news.example/company",
                                                                            "datetime": int(datetime.now(timezone.utc).timestamp()), "summary": "An actual news excerpt"}]})


def request(number=1):
    return {"id": f"request-{number:08}", "symbol": "AAPL", "consent": True}


def connected(state, provider="finnhub"):
    tools = ResearchTools(state)
    tools.connect({"provider": provider, "key": "disposable-key", "secret": "disposable-secret" if provider == "alpaca" else "", "confirmed": True})
    tools.select({"provider": provider})
    return tools


def test_keyless_openbb_is_default_and_records_real_source_shape(tmp_path, monkeypatch):
    monkeypatch.setattr("gekko2.research_tools.openbb_available", lambda: True)
    tools = ResearchTools(PaperWorkspace(tmp_path / "research.db"))
    assert tools.snapshot()["ready"] and tools.snapshot()["selected"] == "openbb"
    assert tools.snapshot()["connections"]["openbb"]["keyRequired"] is False
    item = tools.fetch(request(), OpenBBMock())
    assert item["source"] == "openbb:nasdaq" and item["symbol"] == "AAPL"
    assert item["articles"][0]["url"] == "https://news.example/company"
    assert item["articles"][0]["summary"] == "A public research excerpt."
    assert tools.context("owl")["items"][0]["requestId"] == request()["id"]
    assert tools.snapshot()["requestsToday"] == 1


def test_missing_sdk_or_credentials_blocks_before_network(tmp_path, monkeypatch):
    monkeypatch.setattr("gekko2.research_tools.openbb_available", lambda: False)
    tools = ResearchTools(PaperWorkspace(tmp_path / "research.db"))
    mock = OpenBBMock()
    assert not tools.snapshot()["ready"]
    assert tools.snapshot()["connections"]["openbb"]["status"] == "not_installed"
    with pytest.raises(DeskBlocked, match="Owl needs"):
        tools.fetch(request(), mock)
    with pytest.raises(DeskBlocked, match="Connect"):
        tools.select({"provider": "finnhub"})
    assert not mock.calls and tools.snapshot()["requestsToday"] == 0


def test_multiple_connections_keys_are_session_only_and_never_logged(tmp_path, monkeypatch):
    monkeypatch.setattr("gekko2.research_tools.openbb_available", lambda: True)
    path = tmp_path / "research.db"
    state = PaperWorkspace(path)
    tools = connected(state)
    tools.connect({"provider": "alpaca", "key": "alpaca-key", "secret": "alpaca-secret", "confirmed": True})
    status = tools.snapshot()
    assert all(connection["configured"] for connection in status["connections"].values())
    with sqlite3.connect(path) as db:
        saved = str(db.execute("SELECT payload_json FROM events").fetchall())
    assert "disposable-key" not in saved and "alpaca-secret" not in saved
    assert "disposable-key" not in str(status) and "alpaca-secret" not in str(status)
    restored = ResearchTools(PaperWorkspace(path)).snapshot()
    assert not restored["ready"] and not restored["connections"]["finnhub"]["configured"]
    assert not restored["connections"]["alpaca"]["configured"]


def test_provider_and_request_consent_required(tmp_path, monkeypatch):
    monkeypatch.setattr("gekko2.research_tools.openbb_available", lambda: True)
    tools = ResearchTools(PaperWorkspace(tmp_path / "research.db"))
    with pytest.raises(DeskBlocked, match="charges"):
        tools.connect({"provider": "finnhub", "key": "disposable-key", "confirmed": False})
    with pytest.raises(ValueError, match="both"):
        tools.connect({"provider": "alpaca", "key": "disposable-key", "confirmed": True})
    with pytest.raises(ValueError):
        tools.connect({"provider": "openbb", "key": "unexpected", "confirmed": True})
    with pytest.raises(DeskBlocked, match="Consent"):
        tools.fetch({**request(), "consent": False}, OpenBBMock())
    assert tools.snapshot()["requestsToday"] == 0


def test_news_is_not_a_quote_and_endpoints_use_headers_not_query_keys(tmp_path):
    state = PaperWorkspace(tmp_path / "research.db")
    tools = connected(state)
    transport = HttpMock()
    tools.fetch(request(), transport)
    args, kwargs = transport.calls[0]
    assert args == ("GET", FINNHUB_NEWS)
    assert kwargs["headers"] == {"X-Finnhub-Token": "disposable-key"}
    assert "disposable-key" not in str(kwargs["params"])
    assert state.snapshot()["desk"]["quotes"] == []
    tools = connected(state, "alpaca")
    alpaca = HttpMock(payload={"news": [{"headline": "A new earnings update", "url": "https://news.example/earnings",
                                        "created_at": datetime.now(timezone.utc).isoformat(), "summary": "An earnings excerpt"}]})
    tools.fetch(request(2), alpaca)
    args, kwargs = alpaca.calls[0]
    assert args == ("GET", ALPACA_NEWS)
    assert kwargs["params"]["include_content"] == "false"
    assert kwargs["headers"]["APCA-API-SECRET-KEY"] == "disposable-secret"


def test_revoked_connection_discards_inflight_evidence(tmp_path):
    tools = connected(PaperWorkspace(tmp_path / "research.db"))
    transport = HttpMock(callback=lambda: tools.connect({"provider": "finnhub", "key": "", "confirmed": False}))
    with pytest.raises(DeskBlocked, match="changed"):
        tools.fetch(request(), transport)
    assert tools.snapshot()["requestsToday"] == 1 and tools.snapshot()["items"] == []


def test_failure_and_duplicate_attempts_cannot_retry_or_fallback(tmp_path):
    path = tmp_path / "research.db"
    tools = connected(PaperWorkspace(path))
    transport = HttpMock(status=429)
    with pytest.raises(DeskBlocked, match="rate_limit"):
        tools.fetch(request(), transport)
    restored = connected(PaperWorkspace(path))
    with pytest.raises(DeskBlocked, match="Owl needs"):
        restored.fetch(request(2), transport)
    assert len(transport.calls) == 1 and restored.snapshot()["requestsToday"] == 1
    assert restored.snapshot()["items"] == []


def test_request_budget_and_idempotency_reserve_durably(tmp_path, monkeypatch):
    monkeypatch.setattr("gekko2.research_tools.openbb_available", lambda: True)
    tools = ResearchTools(PaperWorkspace(tmp_path / "research.db"))
    transport = OpenBBMock()
    tools.fetch(request(), transport)
    with pytest.raises(DeskBlocked, match="already reserved"):
        tools.fetch(request(), transport)
    for number in range(2, 13):
        tools.fetch(request(number), transport)
    with pytest.raises(DeskBlocked, match="budget"):
        tools.fetch(request(13), transport)
    assert len(transport.calls) == 12 and tools.snapshot()["requestsToday"] == 12


@pytest.mark.parametrize("changes", [{"publishedAt": "2020-01-01T00:00:00+00:00"}, {"publishedAt": "2099-01-01T00:00:00+00:00"},
                                    {"publishedAt": "2026-10-07"}, {"url": "javascript:alert(1)"}, {"url": "https://localhost/private"},
                                    {"url": "https://127.0.0.1/private"}, {"url": "https://user:secret@news.example/story"},
                                    {"url": "https://news.example:bad/story"}, {"title": ""}])
def test_invalid_news_is_not_recorded(changes):
    with pytest.raises(IntegrationError):
        normalize_articles("openbb", {"articles": [article(**changes)]}, datetime.now(timezone.utc))


def test_context_expires_and_source_change_hides_old_news(tmp_path, monkeypatch):
    monkeypatch.setattr("gekko2.research_tools.openbb_available", lambda: True)
    state = PaperWorkspace(tmp_path / "research.db")
    tools = ResearchTools(state)
    tools.fetch(request(), OpenBBMock())
    tools.connect({"provider": "finnhub", "key": "disposable-key", "confirmed": True})
    tools.select({"provider": "finnhub"})
    assert tools.context("owl")["items"] == []
    tools.select({"provider": "openbb"})
    future = datetime.now(timezone.utc) + timedelta(hours=7)
    with patch("gekko2.research_tools.datetime") as clock:
        clock.now.return_value = future
        clock.fromisoformat.side_effect = datetime.fromisoformat
        assert tools.context("owl")["items"] == []


def test_openbb_disable_persists_without_credentials(tmp_path, monkeypatch):
    monkeypatch.setattr("gekko2.research_tools.openbb_available", lambda: True)
    path = tmp_path / "research.db"
    tools = ResearchTools(PaperWorkspace(path))
    tools.connect({"provider": "openbb", "key": "", "confirmed": False})
    assert not ResearchTools(PaperWorkspace(path)).snapshot()["connections"]["openbb"]["configured"]


def test_transport_has_no_arbitrary_host_method_or_redirect_support():
    transport = ResearchTransport()
    for method, url in [("POST", FINNHUB_NEWS), ("GET", "https://attacker.example/news"), ("GET", "http://finnhub.io/api/v1/company-news")]:
        with pytest.raises(IntegrationError):
            transport.request(method, url, headers={})


@pytest.mark.parametrize("method,url", [("GET", "https://attacker.example/news"), ("GET", "https://api.nasdaq.com/other"),
                                       ("POST", "https://api.nasdaq.com/api/news/items"),
                                       ("GET", "http://api.nasdaq.com/api/news/items"),
                                       ("GET", "https://secret@api.nasdaq.com/api/news/items"),
                                       ("GET", "https://api.nasdaq.com:999/api/news/items")])
def test_sdk_egress_is_limited_to_keyless_nasdaq_research_urls(method, url):
    with pytest.raises(ValueError, match="rejected"):
        allowed_url(method, url)


def test_sdk_egress_accepts_only_news_lookup_and_directory_sources():
    for url in ("https://api.nasdaq.com/api/news/topic/articlebysymbol?q=AAPL", "https://api.nasdaq.com/api/quote/AAPL/info?assetclass=stocks",
                "https://www.nasdaqtrader.com/dynamic/SymDir/nasdaqtraded.txt"):
        allowed_url("GET", url)


def test_openbb_subprocess_isolated_bounded_and_has_no_parent_keys(monkeypatch):
    monkeypatch.setattr("gekko2.research_tools.openbb_available", lambda: True)
    monkeypatch.setenv("GEKKO2_LLM_KEY", "disposable-parent-secret")
    monkeypatch.setenv("FRED_API_KEY", "disposable-other-secret")
    with patch("gekko2.research_tools.subprocess.run", return_value=subprocess.CompletedProcess([], 0, b'{"articles": []}')) as run:
        OpenBBTransport().fetch("AAPL")
        args, kwargs = run.call_args
        assert args[0][1] == "-I" and args[0][-1] == "AAPL"
        assert kwargs["timeout"] == 45
        assert "disposable-parent-secret" not in str(kwargs) and "disposable-other-secret" not in str(kwargs)
        assert kwargs["env"]["USERPROFILE"] == kwargs["cwd"]
        assert kwargs["env"]["HOME"] == kwargs["cwd"]


@pytest.mark.parametrize("result", [subprocess.CompletedProcess([], 1, b'{"error":"provider_unavailable"}'),
                                    subprocess.CompletedProcess([], 0, b'not valid JSON'),
                                    subprocess.CompletedProcess([], 0, b'x' * (1024 * 1024 + 1))])
def test_invalid_worker_output_does_not_become_research(result, monkeypatch):
    monkeypatch.setattr("gekko2.research_tools.openbb_available", lambda: True)
    with patch("gekko2.research_tools.subprocess.run", return_value=result), pytest.raises(IntegrationError):
        OpenBBTransport().fetch("AAPL")


def test_worker_timeout_has_no_retry(monkeypatch):
    monkeypatch.setattr("gekko2.research_tools.openbb_available", lambda: True)
    with patch("gekko2.research_tools.subprocess.run", side_effect=subprocess.TimeoutExpired([], 45)) as run:
        with pytest.raises(IntegrationError, match="timeout"):
            OpenBBTransport().fetch("AAPL")
        assert run.call_count == 1


def test_corrupt_research_budget_blocks_before_network(tmp_path, monkeypatch):
    monkeypatch.setattr("gekko2.research_tools.openbb_available", lambda: True)
    path = tmp_path / "research.db"
    tools = ResearchTools(PaperWorkspace(path))
    tools.fetch(request(), OpenBBMock())
    with sqlite3.connect(path) as db:
        row = db.execute("SELECT sequence,payload_json FROM events WHERE stream_id='local-research-tool-attempts'").fetchone()
        payload = json.loads(row[1]); payload["tampered"] = True
        db.execute("UPDATE events SET payload_json=? WHERE sequence=?", (json.dumps(payload), row[0]))
    transport = OpenBBMock()
    with pytest.raises(DeskBlocked, match="audit failed"):
        tools.fetch(request(2), transport)
    assert transport.calls == []
