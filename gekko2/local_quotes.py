"""Explicit, bounded local Finnhub quote requests. No redirects or fallback."""
from datetime import datetime, timedelta, timezone
import json
import os
import re
import secrets
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import build_opener, HTTPRedirectHandler, HTTPSHandler, Request

from .access_control import WorkspacePermission
from .integrations.base import IntegrationError, TransportResponse
from .integrations.finnhub import FinnhubQuoteAdapter
from .models import SecretReference
from .secrets import EnvironmentSecretResolver
from .paper_desk import DeskBlocked, PaperDesk


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *_args, **_kwargs):
        return None


class FinnhubTransport:
    def request(self, method, url, *, headers, params=None, json_body=None, timeout_seconds=5):
        if method != "GET" or url != "https://finnhub.io/api/v1/quote" or json_body is not None:
            raise IntegrationError("request_rejected", "Only the Finnhub quote endpoint is allowed")
        request = Request(url + "?" + urlencode(params or {}), headers=headers, method="GET")
        try:
            with build_opener(NoRedirect(), HTTPSHandler()).open(request, timeout=min(timeout_seconds, 5)) as response:
                content = response.read(1024 * 1024 + 1)
                if len(content) > 1024 * 1024:
                    raise IntegrationError("invalid_response", "Provider response is too large")
                return TransportResponse(response.status, json.loads(content))
        except HTTPError as exc:
            return TransportResponse(exc.code, {})
        except (URLError, TimeoutError, OSError):
            raise IntegrationError("provider_unavailable", "Finnhub could not be reached") from None
        except (UnicodeError, ValueError):
            raise IntegrationError("invalid_response", "Finnhub returned an invalid response") from None


class LocalQuotes:
    def __init__(self, workspace):
        self.owner = workspace
        self.store = workspace.events
        self.stream = f"quotes-provider:{workspace.workspace}"

    def snapshot(self):
        events = self.owner.audited_events(self.stream)
        latest = events[-1] if events else None
        now = datetime.now(timezone.utc)
        attempts = self.owner.audited_events("local-finnhub-attempts")  # One key/quota across local workspaces.
        return {"version": latest.stream_version if latest else 0,
                "selected": latest.payload["provider"] if latest else "manual",
                "finnhubConfigured": bool(os.environ.get("GEKKO2_FINNHUB_API_KEY")),
                "freePlanConfirmed": os.environ.get("GEKKO2_FINNHUB_FREE_PLAN") == "1",
                "requestsToday": sum(e.occurred_at.date() == now.date() for e in attempts),
                "dailyLimit": 40, "minuteLimit": 12}

    def select(self, body):
        if not isinstance(body, dict) or set(body) != {"version", "provider"}:
            raise ValueError("Expected provider choice")
        PaperDesk.version(body["version"])
        if body["provider"] not in ("manual", "finnhub"):
            raise ValueError("Unsupported local quote source")
        status = self.snapshot()
        if body["provider"] == "finnhub" and not (status["finnhubConfigured"] and status["freePlanConfirmed"]):
            raise DeskBlocked("Set the Gekko 2 Finnhub key and explicitly confirm a free plan in the server environment.")
        self.store.append(self.stream, "QUOTE_PROVIDER_SELECTED", {"provider": body["provider"]},
                          secrets.token_hex(16), expected_version=body["version"])

    def reserve(self, body):
        if not isinstance(body, dict) or set(body) != {"symbol"} or not isinstance(body["symbol"], str) or not re.fullmatch(r"[A-Z][A-Z0-9.\-]{0,14}", body["symbol"]):
            raise ValueError("Expected a US quote symbol")
        status = self.snapshot()
        if status["selected"] != "finnhub" or not status["finnhubConfigured"] or not status["freePlanConfirmed"]:
            raise DeskBlocked("Select and configure the free Finnhub source first.")
        now = datetime.now(timezone.utc)
        attempts = self.owner.audited_events("local-finnhub-attempts")
        recent = [e for e in attempts if now - e.occurred_at <= timedelta(minutes=1)]
        cooldown = self.owner.audited_events("local-finnhub-circuit")
        if cooldown and datetime.fromisoformat(cooldown[-1].payload["until"]) > now:
            raise DeskBlocked("Finnhub is cooling down after a provider failure. No fallback is used.")
        if status["requestsToday"] >= 40 or len(recent) >= 12:
            raise DeskBlocked("The local free quote budget is exhausted. Wait for its reset.")
        request_id = secrets.token_hex(16)
        self.store.append("local-finnhub-attempts", "QUOTE_REQUEST_RESERVED", {"provider": "finnhub", "requestId": request_id}, request_id, occurred_at=now)
        return request_id

    def fetch(self, body, transport=None):
        # Failed requests still consume the durable budget. Do not wrap network IO
        # in an outer transaction that could roll the reservation back on failure.
        with self.store.transaction():
            request_id = self.reserve(body)
        try:
            key = EnvironmentSecretResolver().resolve(SecretReference("finnhub", "GEKKO2_FINNHUB_API_KEY"))
            now = datetime.now(timezone.utc)
            observation = FinnhubQuoteAdapter(transport or FinnhubTransport(), key).quote(body["symbol"], observed_at=now)
            if not 0 <= observation.age_at(now) <= 300:
                raise DeskBlocked("Finnhub's observation is stale. No replacement or fallback is used.")
        except IntegrationError as exc:
            delay = 300 if exc.code == "rate_limit" else 60
            with self.store.transaction():
                until = datetime.now(timezone.utc) + timedelta(seconds=delay)
                circuit = self.owner.audited_events("local-finnhub-circuit")
                if circuit:
                    until = max(until, datetime.fromisoformat(circuit[-1].payload["until"]))
                self.store.append("local-finnhub-circuit", "QUOTE_PROVIDER_BLOCKED",
                                  {"until": until.isoformat(), "code": exc.code}, f"circuit:{request_id}")
            raise DeskBlocked(f"Finnhub request blocked: {exc.code}. No automatic retry or fallback.") from None
        except DeskBlocked:
            raise
        except (KeyError, ValueError):
            raise DeskBlocked("Finnhub's key or response was not accepted. No fallback is used.") from None
        with self.store.transaction():
            # Source choice or mode may have changed while the request was in flight.
            self.owner.require(WorkspacePermission.PROPOSE)
            if self.snapshot()["selected"] != "finnhub":
                raise DeskBlocked("Quote source changed during the request. Refresh first.")
            current = PaperDesk(self.owner).quotes().get(observation.symbol)
            if current and datetime.fromisoformat(current["effectiveAt"]) > observation.effective_at:
                raise DeskBlocked("A newer observation is already recorded.")
            self.store.append(f"desk:{self.owner.workspace}:quotes", "PROVIDER_OBSERVATION_RECORDED",
                              {"id": observation.observation_id, "symbol": observation.symbol, "price": str(observation.price),
                               "provider": "finnhub", "effectiveAt": observation.effective_at.isoformat(), "observedAt": observation.observed_at.isoformat()}, f"provider-observation:{self.owner.workspace}:{request_id}")
