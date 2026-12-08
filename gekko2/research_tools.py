"""Explicit research sources, session-only credentials, and timestamped evidence."""
from datetime import datetime, timedelta, timezone
from importlib.metadata import PackageNotFoundError, version
import hashlib
import html
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import tempfile
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit, urlunsplit
from urllib.request import build_opener, HTTPSHandler, Request

from .access_control import WorkspacePermission
from .integrations.base import IntegrationError, TransportResponse, require_success
from .local_quotes import NoRedirect
from .paper_desk import DeskBlocked


PROVIDERS = ("openbb", "finnhub", "alpaca")
FINNHUB_NEWS = "https://finnhub.io/api/v1/company-news"
ALPACA_NEWS = "https://data.alpaca.markets/v1beta1/news"
DAILY_LIMIT = 40
MINUTE_LIMIT = 12


def openbb_available():
    """Do not import the SDK in the server or load the user's global settings."""
    try:
        return all(version(package).split(".")[0] == "2" for package in
                   ("openbb-core", "openbb-news", "openbb-nasdaq"))
    except PackageNotFoundError:
        return False


class ResearchTransport:
    def request(self, method, url, *, headers, params=None, json_body=None, timeout_seconds=8):
        if method != "GET" or url not in (FINNHUB_NEWS, ALPACA_NEWS) or json_body is not None:
            raise IntegrationError("request_rejected", "Only configured company-news endpoints are allowed")
        request = Request(url + "?" + urlencode(params or {}), headers=headers, method="GET")
        try:
            with build_opener(NoRedirect(), HTTPSHandler()).open(request, timeout=min(timeout_seconds, 8)) as response:
                content = response.read(1024 * 1024 + 1)
                if len(content) > 1024 * 1024:
                    raise IntegrationError("invalid_response", "Research response is too large")
                payload = json.loads(content)
                return TransportResponse(response.status, {"articles": payload} if url == FINNHUB_NEWS else payload)
        except HTTPError as exc:
            return TransportResponse(exc.code, {})
        except (URLError, TimeoutError, OSError):
            raise IntegrationError("provider_unavailable", "Research provider could not be reached") from None
        except (UnicodeError, ValueError):
            raise IntegrationError("invalid_response", "Research provider returned an invalid response") from None


class OpenBBTransport:
    def fetch(self, symbol):
        if not openbb_available():
            raise IntegrationError("not_installed", "Install the optional Gekko 2 research dependencies")
        # The child receives no API keys, user settings, proxies, or .env files.
        # Its temporary home is isolated from both Gekko projects and is removed.
        with tempfile.TemporaryDirectory(prefix="gekko2-openbb-") as directory:
            allowed = {"SYSTEMROOT", "WINDIR", "PATH", "PATHEXT", "COMSPEC", "TEMP", "TMP"}
            environment = {key: value for key, value in os.environ.items() if key.upper() in allowed}
            environment.update({"USERPROFILE": directory, "HOME": directory, "PYTHONUTF8": "1",
                                "OPENBB_ALLOW_ON_COMMAND_OUTPUT": "false", "OPENBB_ALLOW_MUTABLE_EXTENSIONS": "false"})
            worker = Path(__file__).with_name("openbb_worker.py")
            try:
                result = subprocess.run([sys.executable, "-I", str(worker), symbol], cwd=directory,
                                        env=environment, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                        stderr=subprocess.DEVNULL, timeout=45, check=False,
                                        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
            except (subprocess.TimeoutExpired, OSError):
                raise IntegrationError("provider_unavailable", "OpenBB did not finish within its research timeout") from None
            if len(result.stdout) > 1024 * 1024:
                raise IntegrationError("invalid_response", "OpenBB response is too large")
            try:
                payload = json.loads(result.stdout)
            except (ValueError, UnicodeError):
                raise IntegrationError("invalid_response", "OpenBB returned an invalid response") from None
            if result.returncode or not isinstance(payload, dict) or payload.get("error"):
                stage = payload.get("stage", "unknown") if isinstance(payload, dict) else "unknown"
                reason = payload.get("reason", "unknown") if isinstance(payload, dict) else "unknown"
                diagnostic = f"{stage}:{reason}" if re.fullmatch(r"[A-Za-z_]{1,40}", str(stage)) and re.fullmatch(r"[A-Za-z_]{1,80}", str(reason)) else "unknown"
                raise IntegrationError("provider_unavailable", "OpenBB Nasdaq company news is unavailable (" + diagnostic + ")")
            return payload


def _text(value, limit, *, required=False):
    if not isinstance(value, str):
        if required:
            raise IntegrationError("invalid_response", "Research article title is missing")
        return ""
    value = html.unescape(re.sub(r"<[^>]*>", " ", value))
    value = " ".join(value.split())[:limit]
    if required and not value:
        raise IntegrationError("invalid_response", "Research article title is missing")
    return value


def normalize_articles(provider, payload, now):
    rows = payload.get("articles" if provider != "alpaca" else "news")
    if not isinstance(rows, list) or len(rows) > 500:
        raise IntegrationError("invalid_response", "Research provider returned an invalid article list")
    articles, seen = [], set()
    for row in rows[:20]:
        if not isinstance(row, dict):
            raise IntegrationError("invalid_response", "Research article is invalid")
        stamp = row.get("publishedAt", row.get("datetime", row.get("created_at")))
        try:
            if provider == "finnhub" and isinstance(stamp, int) and not isinstance(stamp, bool):
                published = datetime.fromtimestamp(stamp, timezone.utc)
            else:
                published = datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
            if published.tzinfo is None or not timedelta(days=-14) <= published - now <= timedelta(minutes=5):
                raise ValueError
        except (ValueError, OverflowError, OSError):
            raise IntegrationError("invalid_response", "Research article timestamp is missing, stale, or in the future") from None
        url = row.get("url")
        if not isinstance(url, str) or len(url) > 2000:
            raise IntegrationError("invalid_response", "Research article URL is invalid")
        try:
            parsed = urlsplit(url)
            host = parsed.hostname or ""
            safe_port = parsed.port in (None, 443)
            try:
                private = not ipaddress.ip_address(host).is_global
            except ValueError:
                private = host == "localhost" or host.endswith((".localhost", ".local"))
        except ValueError:
            raise IntegrationError("invalid_response", "Research article URL is invalid") from None
        if parsed.scheme != "https" or not host or private or not safe_port or parsed.username or parsed.password or any(ord(char) < 33 for char in url):
            raise IntegrationError("invalid_response", "Research article URL must be a public HTTPS link")
        # Links are display-only. Never fetch article URLs or retain tracking queries.
        url = urlunsplit((parsed.scheme, parsed.netloc, parsed.path, "", ""))
        if url in seen:
            continue
        seen.add(url)
        articles.append({"title": _text(row.get("title", row.get("headline")), 250, required=True),
                         "url": url, "publishedAt": published.astimezone(timezone.utc).isoformat(),
                         "summary": _text(row.get("summary", row.get("excerpt")), 1000)})
    if not articles:
        raise IntegrationError("no_data", "No recent company-news articles were returned")
    return articles[:10]


class ResearchTools:
    def __init__(self, owner):
        self.owner = owner
        self.store = owner.events
        self.stream = f"research-tools:{owner.workspace}"
        if not hasattr(owner, "research_connections"):
            owner.research_connections = {}
        if not hasattr(owner, "research_session_nonce"):
            owner.research_session_nonce = secrets.token_hex(16)

    def snapshot(self):
        events = self.owner.audited_events(self.stream)
        selected = next((event.payload["provider"] for event in reversed(events)
                         if event.event_type == "RESEARCH_SOURCE_SELECTED"), "openbb")
        installed = openbb_available()
        connections = {}
        for provider in PROVIDERS:
            saved = self.owner.research_connections.get(provider, {})
            previous_openbb = next((event.payload["configured"] for event in reversed(events)
                                    if event.event_type == "RESEARCH_CONNECTION_CHANGED" and event.payload["provider"] == "openbb"), True)
            configured = (installed and saved.get("enabled", previous_openbb)) if provider == "openbb" else bool(saved.get("key") and saved.get("confirmed") and (provider != "alpaca" or saved.get("secret")))
            connections[provider] = {"configured": configured, "keyRequired": provider != "openbb",
                                     "status": "ready" if configured else ("not_installed" if provider == "openbb" and not installed else "disconnected")}
        now = datetime.now(timezone.utc)
        circuits = self.owner.audited_events(f"{self.stream}:circuit:{selected}")
        cooling = bool(circuits and datetime.fromisoformat(circuits[-1].payload["until"]) > now)
        if cooling:
            connections[selected]["status"] = "cooling_down"
        attempts = self.owner.audited_events("local-research-tool-attempts")
        evidence_events = self.owner.audited_events(f"{self.stream}:evidence")
        revision = hashlib.sha256((self.owner.research_session_nonce + ":" + str(events[-1].stream_version if events else 0)
                                   + ":" + str(evidence_events[-1].stream_version if evidence_events else 0)).encode()).hexdigest()[:24]
        items = [event.payload for event in reversed(evidence_events)][:20]
        return {"selected": selected, "ready": connections[selected]["configured"] and not cooling,
                "revision": revision, "connections": connections, "items": items,
                "dailyLimit": DAILY_LIMIT, "minuteLimit": MINUTE_LIMIT,
                "requestsToday": sum(event.occurred_at.date() == now.date() for event in attempts)}

    def connect(self, body):
        self.owner.require(WorkspacePermission.MANAGE_CONNECTIONS)
        if not isinstance(body, dict) or set(body) not in ({"provider", "key", "confirmed"}, {"provider", "key", "secret", "confirmed"}):
            raise ValueError("Expected research provider, credentials, and plan confirmation")
        provider = body["provider"]
        key, secret = body["key"], body.get("secret", "")
        if provider not in PROVIDERS or not isinstance(body["confirmed"], bool) or any(not isinstance(value, str) or len(value) > 512 or (value and not re.fullmatch(r"[A-Za-z0-9_./+=\-]+", value)) for value in (key, secret)):
            raise ValueError("Research connection is invalid")
        if provider == "openbb" and (key or secret):
            raise ValueError("OpenBB Nasdaq does not need an API key")
        enabled = body["confirmed"] if provider == "openbb" else bool(key)
        if enabled and body["confirmed"] is not True:
            raise DeskBlocked("Confirm this research provider's plan and any charges before connecting")
        if provider == "alpaca" and bool(key) != bool(secret):
            raise ValueError("Alpaca needs both a data key and its secret")
        with self.store.transaction():
            self.store.append(self.stream, "RESEARCH_CONNECTION_CHANGED", {"provider": provider, "configured": enabled}, secrets.token_hex(16))
            self.owner.research_connections[provider] = {"key": key, "secret": secret, "confirmed": body["confirmed"], "enabled": enabled}

    def select(self, body):
        self.owner.require(WorkspacePermission.MANAGE_CONNECTIONS)
        if not isinstance(body, dict) or set(body) != {"provider"} or body["provider"] not in PROVIDERS:
            raise ValueError("Choose a supported research platform")
        with self.store.transaction():
            if not self.snapshot()["connections"][body["provider"]]["configured"]:
                raise DeskBlocked("Connect this research platform first; OpenBB requires the optional research installation")
            self.store.append(self.stream, "RESEARCH_SOURCE_SELECTED", {"provider": body["provider"]}, secrets.token_hex(16))

    def require_ready(self):
        status = self.snapshot()
        if not status["ready"]:
            raise DeskBlocked("Owl needs a ready research platform. Use keyless OpenBB or connect Finnhub or Alpaca in Connections")
        return status

    def fetch(self, body, transport=None):
        self.owner.require(WorkspacePermission.PROPOSE)
        if not isinstance(body, dict) or set(body) != {"id", "symbol", "consent"} or not isinstance(body["id"], str) or not re.fullmatch(r"[A-Za-z0-9_\-]{8,80}", body["id"]) or not isinstance(body["symbol"], str) or not re.fullmatch(r"[A-Z][A-Z0-9.\-]{0,14}", body["symbol"]):
            raise ValueError("Expected a research request id and a US stock symbol")
        if body["consent"] is not True:
            raise DeskBlocked("Consent is required before sending this symbol to the research provider")
        now = datetime.now(timezone.utc)
        request_id = f"research-tool:{self.owner.workspace}:{body['id']}"
        with self.store.transaction():
            status = self.require_ready()
            attempts = self.owner.audited_events("local-research-tool-attempts")
            if any(event.idempotency_key == request_id for event in attempts):
                raise DeskBlocked("This research request was already reserved. Refresh; it will not be retried automatically")
            if status["requestsToday"] >= DAILY_LIMIT or sum(now - event.occurred_at <= timedelta(minutes=1) for event in attempts) >= MINUTE_LIMIT:
                raise DeskBlocked("The local research request budget is exhausted; wait for its reset")
            provider, revision = status["selected"], status["revision"]
            credentials = dict(self.owner.research_connections.get(provider, {}))
            self.store.append("local-research-tool-attempts", "RESEARCH_REQUEST_RESERVED", {"provider": provider, "requestId": body["id"]}, request_id, occurred_at=now)
        try:
            if provider == "openbb":
                payload = (transport or OpenBBTransport()).fetch(body["symbol"])
            else:
                headers = ({"X-Finnhub-Token": credentials["key"]} if provider == "finnhub" else
                           {"APCA-API-KEY-ID": credentials["key"], "APCA-API-SECRET-KEY": credentials["secret"]})
                start = (now - timedelta(days=14)).date().isoformat()
                params = ({"symbol": body["symbol"], "from": start, "to": now.date().isoformat()} if provider == "finnhub" else
                          {"symbols": body["symbol"], "start": start, "end": now.isoformat(), "limit": "20", "include_content": "false", "sort": "desc"})
                response = (transport or ResearchTransport()).request("GET", FINNHUB_NEWS if provider == "finnhub" else ALPACA_NEWS,
                                                                       headers=headers, params=params, timeout_seconds=8)
                payload = require_success(response, provider)
            if not isinstance(payload, dict):
                raise IntegrationError("invalid_response", "Research response is invalid")
            articles = normalize_articles(provider, payload, now)
        except IntegrationError as exc:
            with self.store.transaction():
                until = datetime.now(timezone.utc) + timedelta(seconds=300 if exc.code == "rate_limit" else 60)
                circuit = self.owner.audited_events(f"{self.stream}:circuit:{provider}")
                if circuit:
                    until = max(until, datetime.fromisoformat(circuit[-1].payload["until"]))
                self.store.append(f"{self.stream}:circuit:{provider}", "RESEARCH_PROVIDER_BLOCKED",
                                  {"code": exc.code, "until": until.isoformat()}, f"circuit:{request_id}")
            raise DeskBlocked(f"{provider.title()} research blocked: {exc.code}. No automatic retry or fallback") from None
        with self.store.transaction():
            self.owner.require(WorkspacePermission.PROPOSE)
            if self.snapshot()["revision"] != revision:
                raise DeskBlocked("Research connections changed during the request. Evidence discarded")
            item = {"symbol": body["symbol"], "provider": provider, "source": "openbb:nasdaq" if provider == "openbb" else provider,
                    "fetchedAt": datetime.now(timezone.utc).isoformat(), "articles": articles, "requestId": body["id"]}
            self.store.append(f"{self.stream}:evidence", "RESEARCH_EVIDENCE_RECORDED", item, f"evidence:{request_id}")
        return item

    def context(self, agent):
        now = datetime.now(timezone.utc)
        status = self.snapshot()
        items = [item for item in status["items"] if status["ready"] and item["provider"] == status["selected"] and
                 timedelta(0) <= now - datetime.fromisoformat(item["fetchedAt"]) <= timedelta(hours=6)]
        return {"agent": agent, "selected": status["selected"], "ready": status["ready"],
                "revision": status["revision"], "untrustedSources": True,
                "items": [{**item, "articles": item["articles"][:4]} for item in items[:3]],
                "scope": "Recent company-news titles and excerpts; no article-body browsing or price/filing verification"}
