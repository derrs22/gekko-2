"""Explicit free IEX daily history: one symbol, one request, no broker access."""
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
import re
import secrets
from decimal import Decimal
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import build_opener, HTTPSHandler, ProxyHandler, Request

from .access_control import WorkspacePermission
from .alpaca_quotes import AlpacaQuoteTransport, ENDPOINT as QUOTE_ENDPOINT, latest_observation
from .event_store import StreamVersionConflict
from .integrations.base import IntegrationError, TransportResponse, require_success
from .local_quotes import NoRedirect
from .paper_desk import DeskBlocked, PaperDesk, number
from .paper_research import PaperResearch, parse_daily_csv

ENDPOINT = "https://data.alpaca.markets/v2/stocks/{symbol}/bars"


class AlpacaHistoryTransport:
    def request(self, method, url, *, headers, params):
        if method != "GET" or not re.fullmatch(r"https://data\.alpaca\.markets/v2/stocks/[A-Z][A-Z0-9.\-]{0,14}/bars", url):
            raise IntegrationError("request_rejected", "Only Alpaca stock bars are allowed")
        if params.get("feed") != "iex" or params.get("timeframe") != "1Day" or params.get("adjustment") != "split":
            raise IntegrationError("request_rejected", "Only split-adjusted daily IEX data is allowed")
        try:
            request = Request(url + "?" + urlencode(params), headers=headers, method=method)
            with build_opener(ProxyHandler({}), NoRedirect(), HTTPSHandler()).open(request, timeout=5) as response:
                content = response.read(1024 * 1024 + 1)
                if len(content) > 1024 * 1024:
                    raise IntegrationError("invalid_response", "History response is too large")
                return TransportResponse(response.status, json.loads(content))
        except HTTPError as exc:
            return TransportResponse(exc.code, {})
        except (URLError, TimeoutError, OSError):
            raise IntegrationError("provider_unavailable", "Alpaca history could not be reached") from None
        except (UnicodeError, ValueError):
            raise IntegrationError("invalid_response", "Alpaca returned invalid history") from None


def completed_rows(payload, symbol, now):
    if payload.get("symbol") != symbol or payload.get("next_page_token"):
        raise DeskBlocked("History symbol mismatch or incomplete page. No extra request is made.")
    bars = payload.get("bars")
    if not isinstance(bars, list) or not 20 <= len(bars) <= 400:
        raise DeskBlocked("Alpaca must return 20 to 400 daily bars in one complete page.")
    cutoff = now.replace(hour=0, minute=0, second=0, microsecond=0)
    lines = ["timestamp,open,high,low,close,volume"]
    previous = None
    for bar in bars:
        if not isinstance(bar, dict) or not all(k in bar for k in ("t", "o", "h", "l", "c", "v")):
            raise DeskBlocked("Alpaca daily bar fields are missing.")
        try:
            at = datetime.fromisoformat(bar["t"].replace("Z", "+00:00"))
        except (TypeError, ValueError, AttributeError):
            raise DeskBlocked("Alpaca daily bar timestamp is invalid.") from None
        if at.tzinfo is None or at.utcoffset() is None:
            raise DeskBlocked("Alpaca daily bars require timezone-aware timestamps.")
        at = at.astimezone(timezone.utc)
        if at >= cutoff:
            raise DeskBlocked("Current-day or future bars cannot become completed evidence.")
        if previous and at <= previous:
            raise DeskBlocked("Alpaca daily bars must be ordered and unique.")
        # Daily provider timestamps mark session start; store a conservative UTC
        # end-of-date timestamp only after that entire date has elapsed.
        completed_at = at.replace(hour=23, minute=59, second=59, microsecond=0)
        close = number(bar["c"], "daily close")
        volume = number(bar["v"], "daily volume", minimum=Decimal("-1"), maximum=Decimal("1000000000000"))
        if volume < 0:
            raise DeskBlocked("Daily volume cannot be negative.")
        prices = [number(bar[key], f"daily {key}") for key in ("o", "h", "l")]
        lines.append(",".join([completed_at.isoformat(), *map(str, prices), str(close), str(volume)]))
        previous = at
    return parse_daily_csv("\n".join(lines), now)


class LocalHistory:
    def __init__(self, workspace):
        self.owner, self.store = workspace, workspace.events

    def connection(self):
        if self.owner.history_connection:
            return dict(self.owner.history_connection)
        key = os.environ.get("GEKKO2_ALPACA_DATA_KEY", "")
        secret = os.environ.get("GEKKO2_ALPACA_DATA_SECRET", "")
        confirmed = os.environ.get("GEKKO2_ALPACA_DATA_FREE_PLAN") == "1"
        return {"key": key, "secret": secret, "confirmed": confirmed, "source": "environment",
                "revision": hashlib.sha256(json.dumps([key, secret, confirmed]).encode()).hexdigest()}

    def connect(self, body):
        with self.store.transaction():
            self.owner.require(WorkspacePermission.MANAGE_CONNECTIONS)
            if not isinstance(body, dict) or set(body) != {"key", "secret", "freeConfirmed"}:
                raise ValueError("Expected chart key, secret and free-plan confirmation")
            key, secret, confirmed = body["key"], body["secret"], body["freeConfirmed"]
            if type(confirmed) is not bool or any(not isinstance(value, str) or len(value) > 512
                    or value and not re.fullmatch(r"[A-Za-z0-9_./+=\-]{8,512}", value) for value in (key, secret)):
                raise ValueError("Enter valid chart credentials; credentials must not contain spaces")
            if (bool(key) != bool(secret)) or bool(key) != confirmed:
                raise ValueError("Provide both chart credentials and confirm a free IEX plan, or remove both")
            self.owner.audited_events(f"history-connection:{self.owner.workspace}")
            self.store.append(f"history-connection:{self.owner.workspace}", "HISTORY_CONNECTION_CHANGED",
                              {"configured": bool(key)}, secrets.token_hex(16))
            # Mutate the shared container so a scanner's actor copy sees revocation.
            self.owner.history_connection.clear()
            self.owner.history_connection.update(key=key, secret=secret, confirmed=confirmed,
                                                source="session", revision=secrets.token_hex(16))

    def snapshot(self, now=None):
        now = now or datetime.now(timezone.utc)
        attempts = self.owner.audited_events("local-alpaca-history-attempts")
        self.owner.audited_events("local-alpaca-history-circuit")
        self.owner.audited_events(f"history-connection:{self.owner.workspace}")
        connection = self.connection()
        return {"configured": bool(connection["key"] and connection["secret"]),
                "freePlanConfirmed": connection["confirmed"], "connectionMode": connection["source"],
                "requestsToday": sum(e.occurred_at.date() == now.date() for e in attempts),
                "dailyLimit": 40, "minuteLimit": 12, "feed": "iex"}

    def _reserve_request(self, now):
        """History and latest trades share one durable local Alpaca budget."""
        status = self.snapshot(now)
        if not status["configured"] or not status["freePlanConfirmed"]:
            raise DeskBlocked("Configure your own Alpaca chart account in Connections and confirm a free IEX plan.")
        attempts = self.owner.audited_events("local-alpaca-history-attempts")
        circuit = self.owner.audited_events("local-alpaca-history-circuit")
        if circuit and datetime.fromisoformat(circuit[-1].payload["until"]) > now:
            raise DeskBlocked("Alpaca IEX data is cooling down. No fallback is used.")
        if status["requestsToday"] >= 40 or sum(now-e.occurred_at <= timedelta(minutes=1) for e in attempts) >= 12:
            raise DeskBlocked("The local free Alpaca data budget is exhausted.")
        ident = secrets.token_hex(16)
        self.store.append("local-alpaca-history-attempts", "HISTORY_REQUEST_RESERVED", {"requestId": ident}, ident, occurred_at=now)
        return ident, self.connection()

    def _provider_failure(self, ident, code):
        with self.store.transaction():
            until = datetime.now(timezone.utc)+timedelta(seconds=300 if code == "rate_limit" else 60)
            circuit = self.owner.audited_events("local-alpaca-history-circuit")
            if circuit:
                until = max(until, datetime.fromisoformat(circuit[-1].payload["until"]))
            self.store.append("local-alpaca-history-circuit", "HISTORY_PROVIDER_BLOCKED",
                              {"until": until.isoformat(), "code": code}, f"history-circuit:{ident}")

    def fetch_quote(self, body, transport=None, *, now=None, guard=None, on_observation=None):
        if (not isinstance(body, dict) or set(body) != {"symbol"} or not isinstance(body["symbol"], str)
                or not re.fullmatch(r"[A-Z][A-Z0-9.\-]{0,14}", body["symbol"])):
            raise ValueError("Expected one US equity symbol")
        started_at = now or datetime.now(timezone.utc)
        with self.store.transaction():
            self.owner.require(WorkspacePermission.PROPOSE)
            if guard:
                guard()
            ident, connection = self._reserve_request(started_at)
            headers = {"APCA-API-KEY-ID": connection["key"], "APCA-API-SECRET-KEY": connection["secret"]}
        try:
            response = (transport or AlpacaQuoteTransport()).request(
                "GET", QUOTE_ENDPOINT.format(symbol=body["symbol"]), headers=headers,
                params={"feed": "iex", "currency": "USD"})
            payload = require_success(response, "alpaca")
            # A request can consume the remaining freshness window. Recheck after I/O.
            observation = latest_observation(payload, body["symbol"], now or datetime.now(timezone.utc))
        except DeskBlocked:
            # No current trade is normal outside IEX sessions. Keep its charged
            # reservation without preventing another symbol's historical read.
            raise
        except (IntegrationError, ValueError, KeyError, TypeError) as exc:
            code = exc.code if isinstance(exc, IntegrationError) else "invalid_quote"
            self._provider_failure(ident, code)
            raise DeskBlocked(f"Alpaca latest trade blocked: {code}. No retry or fallback.") from None
        with self.store.transaction():
            self.owner.require(WorkspacePermission.PROPOSE)
            if guard:
                guard()
            current = self.connection()
            if (not current["key"] or not current["secret"] or not current["confirmed"]
                    or current["revision"] != connection["revision"]):
                raise DeskBlocked("Alpaca configuration changed during the request.")
            finished_at = now or datetime.now(timezone.utc)
            if not 0 <= observation.age_at(finished_at) <= 300:
                raise DeskBlocked("The IEX trade became stale before it could be saved. Fetch again when the market is active.")
            self.owner.audited_events(f"desk:{self.owner.workspace}:quotes")
            current_quote = PaperDesk(self.owner).quotes().get(observation.symbol)
            if current_quote and datetime.fromisoformat(current_quote["effectiveAt"]) > observation.effective_at:
                raise DeskBlocked("A newer observation is already recorded.")
            if on_observation:
                on_observation(observation)
            return observation

    def fetch(self, body, transport=None, *, now=None, guard=None):
        if not isinstance(body, dict) or set(body) != {"version", "symbol", "confirmed"}:
            raise ValueError("Expected history version, symbol and feed confirmation")
        PaperDesk.version(body["version"])
        if not isinstance(body["symbol"], str) or not re.fullmatch(r"[A-Z][A-Z0-9.\-]{0,14}", body["symbol"]):
            raise ValueError("Expected one US equity symbol")
        if body["confirmed"] is not True:
            raise DeskBlocked("Confirm the IEX-only history limitations first.")
        now = now or datetime.now(timezone.utc)
        with self.store.transaction():
            self.owner.require(WorkspacePermission.PROPOSE)
            if guard:
                guard()
            status = self.snapshot(now)
            if not status["configured"] or not status["freePlanConfirmed"]:
                raise DeskBlocked("Configure your own Alpaca chart account in Connections and confirm a free IEX plan.")
            versions = PaperResearch(self.owner).versions()
            if versions["historyVersion"] != body["version"]:
                raise StreamVersionConflict("History changed. Refresh before fetching.")
            windows = PaperResearch(self.owner).windows()
            if body["symbol"] not in windows and len(windows) >= 10:
                raise DeskBlocked("Remove a symbol before adding another to the ten-symbol watchlist.")
            ident, connection = self._reserve_request(now)
            headers = {"APCA-API-KEY-ID": connection["key"], "APCA-API-SECRET-KEY": connection["secret"]}
        cutoff = now.replace(hour=0, minute=0, second=0, microsecond=0)
        params = {"feed": "iex", "timeframe": "1Day", "adjustment": "split", "sort": "asc", "limit": "400",
                  "start": (cutoff-timedelta(days=480)).isoformat(), "end": (cutoff-timedelta(seconds=1)).isoformat()}
        try:
            response = (transport or AlpacaHistoryTransport()).request("GET", ENDPOINT.format(symbol=body["symbol"]), headers=headers, params=params)
            rows = completed_rows(require_success(response, "alpaca"), body["symbol"], now)
        except (IntegrationError, DeskBlocked, ValueError, KeyError, TypeError) as exc:
            code = exc.code if isinstance(exc, IntegrationError) else "invalid_history"
            self._provider_failure(ident, code)
            raise DeskBlocked(f"Alpaca history blocked: {code}. No retry or fallback.") from None
        with self.store.transaction():
            self.owner.require(WorkspacePermission.PROPOSE)
            if guard:
                guard()
            if PaperResearch(self.owner).versions() != versions:
                raise StreamVersionConflict("Research inputs changed while fetching. Refresh first.")
            status = self.snapshot()
            if not status["configured"] or not status["freePlanConfirmed"] or self.connection()["revision"] != connection["revision"]:
                raise DeskBlocked("Alpaca history configuration changed during the request.")
            previous = PaperResearch(self.owner).windows().get(body["symbol"])
            if previous and previous["provenance"] == "alpaca:iex":
                if rows[-1]["at"] < previous["lastAt"]:
                    raise DeskBlocked("Alpaca returned older history. Saved evidence was preserved.")
                if previous["rows"] == rows:
                    return {"status": "unchanged", "lastAt": previous["lastAt"]}
            PaperResearch(self.owner).save_window({"version": body["version"], "symbol": body["symbol"],
                                                   "source": "Alpaca IEX daily / split-adjusted request"}, rows, provenance="alpaca:iex")

            return {"status": "updated", "lastAt": rows[-1]["at"]}
