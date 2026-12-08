"""Loopback-only paper workspace bridge. Run with python -m gekko2.local_api."""
from __future__ import annotations

import argparse
from contextlib import ExitStack
import hmac
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import re
import secrets
import sqlite3
import threading
from datetime import datetime, timezone
from urllib.parse import parse_qs, urlsplit

from .access_control import ActorContext, AuthorizationError, SQLiteMembershipStore, WorkspacePermission
from .config_store import SQLiteConfigStore
from .customization import AgentId, AgentEngineConfig, AgentEngineMode
from .agent_rules import empty_rules, validate_rules
from .event_store import SQLiteEventStore, StreamVersionConflict
from .journal import ExecutionJournal
from .models import RuntimeMode, WorkspaceConfig, SecretReference
from .presets import INDICATOR_PRESETS, STRATEGY_PRESETS, RESEARCH_PARAMETER_LIMITS, research_parameters
from .paper_desk import PaperDesk, DeskBlocked
from .local_quotes import LocalQuotes
from .paper_research import PaperResearch
from .local_history import LocalHistory
from .local_credentials import CredentialVault, VaultError
from .local_journey import StockResearch
from .local_pairing import BrowserSessions, LauncherPairing
from .local_launcher import launcher_identity, reuse_existing
from .local_history_sync import LocalHistorySync
from .local_scanner import LocalScanner, start_scanner
from .local_llm import LocalLLM
from .local_adaptation import LocalAdaptation
from .local_chat import LocalChat
from .paper_analytics import PaperAnalytics
from .agent_memory import AgentMemory
from .research_tools import ResearchTools
from .timeframes import TIMEFRAMES, validate_timeframe
from .indicator_evidence import chart_overlays


LOCAL_HTTP_TIMEOUT_SECONDS = 5
MAX_LOCAL_CONNECTIONS = 16


class PaperWorkspace:
    def __init__(self, path: Path, workspace: str = "personal", user: str = "local-owner"):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.llm_environment_nonce = secrets.token_bytes(32)
        self.llm_connections = {}
        self.research_connections = {}
        self.history_connection = {}
        self.workspace = workspace
        self.actor = ActorContext(user)
        self.members = SQLiteMembershipStore(path)
        self.members.create_workspace(workspace, self.actor)
        self.configs = SQLiteConfigStore(path)
        self.events = SQLiteEventStore(path)
        self.credential_lock = threading.RLock()
        self.credential_error = ""
        self.credential_vault = None
        try:
            self.configs.latest(workspace)
        except KeyError:
            self.configs.save(WorkspaceConfig(workspace_id=workspace, version=1))
        try:
            self.credential_vault = CredentialVault(path, namespace=json.dumps([workspace, user], separators=(",", ":")))
        except VaultError as exc:
            self.credential_error = str(exc)
        self.restore_connections()

    def credential_status(self):
        status = self.credential_vault.status() if self.credential_vault else {"available": False, "rememberedSlots": [], "error": ""}
        preferences = self.connection_preferences()
        return {**status, "rememberedSlots": [slot for slot in status["rememberedSlots"] if preferences.get(slot, {}).get("remembered")],
                "restoreError": self.credential_error}

    def restore_connections(self):
        vault = self.credential_vault
        preferences = self.connection_preferences()
        for slot, preference in preferences.items():
            if slot != "research:openbb":
                self.restore_connection(slot, self.empty_connection(slot))
        if not vault or not vault.available:
            return
        for slot in vault.status()["rememberedSlots"]:
            if not preferences.get(slot, {}).get("remembered"):
                continue
            try:
                body = vault.load(slot)
                self.restore_connection(slot, body)
            except (VaultError, ValueError, DeskBlocked):
                self.credential_error = "A remembered connection could not be restored. Reconnect or forget saved connections."

    def connection_preferences(self):
        return {e.payload["slot"]: e.payload for e in self.audited_events(f"connection-preferences:{self.workspace}")}

    def connection_preference(self, slot, remembered, disabled):
        self.events.append(f"connection-preferences:{self.workspace}", "CONNECTION_PREFERENCE_SAVED",
                           {"slot": slot, "remembered": remembered, "disabled": disabled}, secrets.token_hex(16))

    @staticmethod
    def empty_connection(slot):
        if slot.startswith("ai:"):
            return {"agent": slot.split(":", 1)[1], "key": "", "model": "", "freeConfirmed": False}
        if slot == "alpaca-history":
            return {"key": "", "secret": "", "freeConfirmed": False}
        return {"provider": slot.split(":", 1)[1], "key": "", "secret": "", "confirmed": False}

    def restore_connection(self, slot, body):
        if not isinstance(body, dict):
            raise VaultError("A remembered connection is invalid.")
        if slot.startswith("ai:"):
            if body.get("agent") != slot.split(":", 1)[1]:
                raise VaultError("Remembered agent identity does not match its connection.")
            LocalLLM(self).connect(body)
        elif slot == "alpaca-history":
            LocalHistory(self).connect(body)
        elif slot.startswith("research:"):
            if body.get("provider") != slot.split(":", 1)[1]:
                raise VaultError("Remembered research identity does not match its connection.")
            ResearchTools(self).connect(body)

    def connect_remembered(self, slot, body, connect):
        self.require(WorkspacePermission.MANAGE_CONNECTIONS)
        if not isinstance(body, dict) or type(body.get("remember", False)) is not bool:
            raise ValueError("Choose whether to remember this connection")
        clean = {k: v for k, v in body.items() if k != "remember"}
        remember = body.get("remember", False)
        if slot == "research:openbb":
            connect(clean)  # Keyless enablement already persists in the audited research ledger.
            return self.snapshot()
        vault = self.credential_vault
        if remember and (not vault or not vault.available):
            raise DeskBlocked("Encrypted connection storage is unavailable on this computer. Use a session-only connection.")
        with self.credential_lock:
            connect(clean)
            saved = False
            try:
                if remember and clean.get("key"):
                    vault.save(slot, clean)
                    saved = True
                elif vault and vault.available:
                    vault.remove(slot)
                self.credential_error = ""
            except VaultError:
                self.credential_error = "Connection works for this session, but encrypted saving or removal failed. Old saved keys are disabled; reconnect before restarting."
            with self.events.transaction():
                self.connection_preference(slot, saved, not bool(clean.get("key")))
        return self.snapshot()

    def forget_connections(self, body):
        self.require(WorkspacePermission.MANAGE_CONNECTIONS)
        if not isinstance(body, dict) or set(body) != {"confirm"} or body["confirm"] is not True:
            raise ValueError("Confirm forgetting saved connections")
        with self.credential_lock:
            slots = ["ai:" + a.value for a in AgentId] + ["alpaca-history", "research:finnhub", "research:alpaca"]
            with self.events.transaction():
                for slot in slots:
                    self.connection_preference(slot, False, True)
                    self.restore_connection(slot, self.empty_connection(slot))
            try:
                if self.credential_vault:
                    self.credential_vault.clear()
                self.credential_error = ""
            except VaultError:
                self.credential_error = "Saved connections are disabled, but the encrypted file could not be removed. Check your folder permissions."
        return self.snapshot()

    def remember_connection(self, body):
        self.require(WorkspacePermission.MANAGE_CONNECTIONS)
        allowed = {"ai:" + a.value for a in AgentId} | {"alpaca-history", "research:finnhub", "research:alpaca"}
        if not isinstance(body, dict) or set(body) != {"slot"} or not isinstance(body["slot"], str) or body["slot"] not in allowed:
            raise ValueError("Choose one connected account to remember")
        slot, vault = body["slot"], self.credential_vault
        if not vault or not vault.available:
            raise DeskBlocked("Encrypted connection storage is unavailable on this computer.")
        with self.credential_lock:
            if slot.startswith("ai:"):
                from .local_llm import configuration, connection_ready, credentials
                agent = slot.split(":", 1)[1]
                if not connection_ready(configuration(self, agent)):
                    raise DeskBlocked("Connect this agent and confirm its model plan first.")
                current = credentials(self, agent)
                clean = {"agent": agent, **{k: current[k] for k in ("key", "model", "freeConfirmed", "billingMode", "paidConfirmed")}}
            elif slot == "alpaca-history":
                current = LocalHistory(self).connection()
                if not current["key"] or not current["secret"] or not current["confirmed"]:
                    raise DeskBlocked("Connect your Alpaca chart account first.")
                clean = {"key": current["key"], "secret": current["secret"], "freeConfirmed": True}
            else:
                provider = slot.split(":", 1)[1]
                current = self.research_connections.get(provider, {})
                if not ResearchTools(self).snapshot()["connections"][provider]["configured"]:
                    raise DeskBlocked("Connect this research account first.")
                clean = {"provider": provider, **{k: current.get(k, "") for k in ("key", "secret")}, "confirmed": True}
            try:
                vault.save(slot, clean)
            except VaultError:
                raise DeskBlocked("Encrypted saving failed. Your current session is still connected.") from None
            with self.events.transaction():
                self.connection_preference(slot, True, False)
            self.credential_error = ""
        return self.snapshot()

    def require(self, permission: WorkspacePermission):
        self.members.require(self.actor, self.workspace, permission)
        config = self.configs.latest(self.workspace)
        if config.mode not in (RuntimeMode.LOCAL_PAPER, RuntimeMode.TEST):
            raise AuthorizationError("Only a local paper workspace may use this bridge")
        return config

    def desk_action(self, operation, body):
        permission = (WorkspacePermission.CONFIGURE if operation == "configure" else
                      WorkspacePermission.APPROVE_PAPER if operation == "execute" else WorkspacePermission.PROPOSE)
        with self.events.transaction():
            self.require(permission)
            getattr(PaperDesk(self), operation)(body)
            return self.snapshot()

    def save_provider(self, body):
        with self.events.transaction():
            self.require(WorkspacePermission.MANAGE_CONNECTIONS)
            LocalQuotes(self).select(body)
            return self.snapshot()

    def fetch_quote(self, body):
        self.require(WorkspacePermission.PROPOSE)
        LocalQuotes(self).fetch(body)
        return self.snapshot()

    def fetch_history(self, body):
        LocalHistory(self).fetch(body)
        return self.snapshot()

    def connect_history(self, body):
        return self.connect_remembered("alpaca-history", body, LocalHistory(self).connect)

    def fetch_current_price(self, body, *, guard=None, snapshot=True):
        def record(observation):
            self.events.append(f"desk:{self.workspace}:quotes", "PROVIDER_OBSERVATION_RECORDED", {
                "id": observation.observation_id, "symbol": observation.symbol, "price": str(observation.price),
                "provider": observation.provider_id, "effectiveAt": observation.effective_at.isoformat(),
                "observedAt": observation.observed_at.isoformat()}, "provider-observation:" + secrets.token_hex(16))
        result = LocalHistory(self).fetch_quote(body, guard=guard, on_observation=record)
        return self.snapshot() if snapshot else result

    def research_stock(self, body):
        StockResearch(self).run(body)
        return self.snapshot()

    def research_action(self, operation, body):
        with self.events.transaction():
            self.require(WorkspacePermission.PROPOSE)
            getattr(PaperResearch(self), operation)(body)
            return self.snapshot()

    def adaptation_action(self, operation, body):
        with self.events.transaction():
            getattr(LocalAdaptation(self), operation)(body)
            return self.snapshot()

    def connect_llm(self, body):
        agent = body.get("agent", "") if isinstance(body, dict) else ""
        if not isinstance(agent, str):
            raise ValueError("Choose an agent")
        return self.connect_remembered("ai:" + agent, body, LocalLLM(self).connect)

    def configure_ai_limits(self, body):
        with self.events.transaction():
            LocalLLM(self).configure_limits(body)
            return self.snapshot()

    def memory_action(self, body):
        with self.events.transaction():
            AgentMemory(self).action(body)
            return self.snapshot()

    def tool_action(self, operation, body):
        if operation == "connect":
            provider = body.get("provider", "") if isinstance(body, dict) else ""
            if not isinstance(provider, str):
                raise ValueError("Choose a research platform")
            return self.connect_remembered("research:" + provider, body, ResearchTools(self).connect)
        getattr(ResearchTools(self), operation)(body)
        return self.snapshot()

    def explain_research(self, body):
        LocalLLM(self).explain(body)
        return self.snapshot()

    def save_history_sync(self, body):
        with self.events.transaction():
            LocalHistorySync(self).configure(body)
            return self.snapshot()

    def save_scanner(self, body):
        with self.events.transaction():
            LocalScanner(self).configure(body)
            return self.snapshot()

    def audited_events(self, stream):
        if not self.events.verify_stream(stream):
            raise DeskBlocked("Workspace ledger audit failed. Restore a verified backup before continuing.")
        return self.events.load(stream)

    def ask_chat(self, body):
        LocalChat(self).ask(body)
        return self.snapshot()

    def market_history(self, symbol):
        self.require(WorkspacePermission.VIEW)
        import re
        if not isinstance(symbol, str) or not re.fullmatch(r"[A-Z][A-Z0-9.\-]{0,14}", symbol):
            raise ValueError("Choose a symbol from your imported watchlist")
        library = self.library()
        window = PaperResearch(self).analysis_windows(timeframe=library["timeframe"]).get(symbol)
        if not window:
            raise DeskBlocked("This symbol has no saved daily history. Import it in My team first.")
        return {key: window[key] for key in ("symbol", "source", "provenance", "rows", "timeframe", "count", "dailyCount", "lastBarAt")} | {
            "libraryVersion": library["version"], "overlays": chart_overlays(window["rows"], library["indicators"])}

    def agent_choices(self):
        events = self.audited_events(f"agent-choices:{self.workspace}")
        if events:
            return {"version": events[-1].stream_version, "agents": events[-1].payload["agents"],
                    "rules": validate_rules(events[-1].payload["rules"]) if "rules" in events[-1].payload else empty_rules()}
        return {"version": 0, "agents": {agent.value: "python" for agent in AgentId}, "rules": empty_rules()}

    def snapshot(self):
        config = self.require(WorkspacePermission.VIEW)
        # Display only metadata. Arbitrary journal payloads can contain private research.
        entries = self.audited_events(f"journal:{self.workspace}")
        visible = []
        for event in reversed(entries):
            payload = event.payload
            try:
                mode = self.configs.get(self.workspace, payload["config_version"]).mode
            except (KeyError, TypeError, ValueError):
                continue  # Unbound records must not masquerade as paper records.
            if mode not in (RuntimeMode.LOCAL_PAPER, RuntimeMode.TEST):
                continue
            facts = payload.get("payload", {})
            detail = ", ".join(f"{name.replace('_', ' ')}: {facts[name]}" for name in
                               ("symbol", "side", "quantity", "reference_price", "approved_quantity", "planned_loss",
                                "fill_quantity", "fill_price", "cumulative_quantity", "status", "fee", "reason")
                               if name in facts and isinstance(facts[name], (str, int, float, bool)))
            visible.append({"id": event.sequence, "at": event.occurred_at.isoformat(),
                            "kind": payload["kind"], "source": payload["source"],
                            "configVersion": payload["config_version"], "detail": detail})
            if len(visible) == 100:
                break
        analytics_blocker = ""
        try:
            analytics = PaperAnalytics(self).snapshot()
        except DeskBlocked as exc:
            analytics = None
            analytics_blocker = str(exc)
        return {"workspace": self.workspace, "mode": config.mode.value,
                "credentialStorage": self.credential_status(),
                "stockResearch": StockResearch(self).snapshot(),
                "configVersion": config.version, "approvalRequired": config.human_approval_required,
                "capabilities": {"market": "US", "currency": "USD", "timeframe": self.library()["timeframe"],
                    "sourceTimeframe": "daily", "researchTimeframes": list(TIMEFRAMES),
                    "execution": "local_simulator", "liveOrders": False, "automaticOrders": False,
                    "news": ResearchTools(self).snapshot()["ready"], "customRuleBuilder": False, "agentResearchFilters": True, "financialPlanning": False,
                    "researchStrategies": sorted(RESEARCH_PARAMETER_LIMITS), "indicatorsAreEvidence": True,
                    "llmConnections": 5, "workspaceChat": True, "savedHistoryChart": True},
                "analytics": analytics, "analyticsBlocker": analytics_blocker, "chat": LocalChat(self).snapshot(),
                "choices": self.agent_choices(), "library": self.library(),
                "agentMemory": AgentMemory(self).snapshot(), "researchTools": ResearchTools(self).snapshot(),
                "reviews": self.reviews(), "journal": visible, "desk": PaperDesk(self).snapshot(), "quoteSource": LocalQuotes(self).snapshot(), "research": PaperResearch(self).snapshot(), "historySource": LocalHistory(self).snapshot(), "historySync": LocalHistorySync(self).snapshot(), "adaptation": LocalAdaptation(self).snapshot(), "llm": LocalLLM(self).snapshot(), "scanner": LocalScanner(self).snapshot()}

    def library(self):
        events = self.audited_events(f"strategy-library:{self.workspace}")
        latest = events[-1] if events else None
        return {"version": latest.stream_version if latest else 0,
                "selected": latest.payload["selected"] if latest else [],
                "parameters": research_parameters(latest.payload.get("parameters") if latest else None),
                "parameterLimits": RESEARCH_PARAMETER_LIMITS,
                "indicators": latest.payload.get("indicators", []) if latest else [],
                "timeframe": validate_timeframe(latest.payload.get("timeframe", "daily") if latest else "daily"),
                "supportedTimeframes": list(TIMEFRAMES),
                "catalog": [{"id": p.strategy_id, "name": p.name,
                             "parameters": p.default_parameters, "researchSupported": p.strategy_id in RESEARCH_PARAMETER_LIMITS} for p in STRATEGY_PRESETS]}

    def save_library(self, body):
        with self.events.transaction():
            self.require(WorkspacePermission.CONFIGURE)
            if not isinstance(body, dict) or set(body) - {"parameters", "indicators", "timeframe"} != {"version", "selected"}:
                raise ValueError("Expected version and selected strategies")
            selected = body["selected"]
            if "parameters" in body and not isinstance(body["parameters"], dict):
                raise ValueError("Expected strategy parameter settings")
            if type(body["version"]) is not int or body["version"] < 0:
                raise ValueError("Invalid version")
            known = {p.strategy_id for p in STRATEGY_PRESETS}
            if (not isinstance(selected, list) or len(selected) > len(known)
                    or any(not isinstance(p, str) or p not in known for p in selected)
                    or len(set(selected)) != len(selected)):
                raise ValueError("Unknown or duplicated strategy")
            indicators = body.get("indicators", self.library()["indicators"])
            timeframe = validate_timeframe(body.get("timeframe", self.library()["timeframe"]))
            known_indicators = {p.indicator_id for p in INDICATOR_PRESETS}
            if (not isinstance(indicators, list) or len(indicators)>len(known_indicators)
                    or any(not isinstance(i,str) or i not in known_indicators for i in indicators)
                    or len(set(indicators)) != len(indicators)):
                raise ValueError("Unknown or duplicated indicator")
            self.events.append(stream_id=f"strategy-library:{self.workspace}",
                               event_type="STRATEGIES_SELECTED", payload={"selected": sorted(selected), "indicators": sorted(indicators), "timeframe": timeframe, "parameters": research_parameters(body["parameters"]) if "parameters" in body else self.library()["parameters"], "actor": self.actor.user_id},
                               idempotency_key=secrets.token_hex(16), expected_version=body["version"])
            return self.snapshot()

    def reviews(self):
        # One append-only stream makes decisions atomic and recoverable after restart.
        records = {}
        events = self.audited_events(f"paper-reviews:{self.workspace}")
        for event in events:
            if event.event_type == "PAPER_REVIEW_REQUESTED":
                records[event.payload["id"]] = {**event.payload, "status": "pending"}
            elif event.payload["id"] in records:
                records[event.payload["id"]].update(status=event.payload["decision"], actor=event.payload["actor"])
        return {"version": events[-1].stream_version if events else 0, "items": list(reversed(list(records.values())))[0:100]}

    def request_review(self, proposal_id, strategy_id, summary, expires_at):
        """Trusted local producer hook used by the paper desk and research runner.

        This approves research for a future paper submission, never an order.
        Execution must still obtain fresh evidence and call the shared risk service.
        """
        config = self.require(WorkspacePermission.PROPOSE)
        library = self.library()
        if (not isinstance(proposal_id, str) or not 1 <= len(proposal_id) <= 100
                or not isinstance(summary, str) or not 1 <= len(summary.strip()) <= 2000
                or strategy_id not in library["selected"]):
            raise ValueError("A selected strategy and review summary are required")
        if expires_at.tzinfo is None or expires_at <= datetime.now(timezone.utc):
            raise ValueError("Review expiry must be in the future with a timezone")
        self.events.append(stream_id=f"paper-reviews:{self.workspace}", event_type="PAPER_REVIEW_REQUESTED",
                           payload={"id": proposal_id, "strategyId": strategy_id, "summary": summary,
                                    "expiresAt": expires_at.isoformat(), "configVersion": config.version,
                                    "libraryVersion": library["version"]},
                           idempotency_key=f"review:{self.workspace}:{proposal_id}")

    def decide_review(self, body):
        config = self.require(WorkspacePermission.APPROVE_PAPER)
        if (not isinstance(body, dict) or set(body) != {"id", "version", "decision"}
                or not isinstance(body["id"], str) or type(body["version"]) is not int
                or body["decision"] not in ("approved", "rejected")):
            raise ValueError("Invalid review decision")
        reviews = self.reviews()
        item = next((p for p in reviews["items"] if p["id"] == body["id"]), None)
        if body["version"] != reviews["version"] or not item or item["status"] != "pending":
            raise StreamVersionConflict("Refresh the review queue")
        if body["decision"] == "approved" and (
                datetime.fromisoformat(item["expiresAt"]) <= datetime.now(timezone.utc)
                or item["configVersion"] != config.version
                or item["libraryVersion"] != self.library()["version"]):
            raise ValueError("Review expired or configuration changed; request new research")
        self.events.append(stream_id=f"paper-reviews:{self.workspace}", event_type="PAPER_REVIEW_DECIDED",
                           payload={"id": body["id"], "decision": body["decision"], "actor": self.actor.user_id},
                           idempotency_key=secrets.token_hex(16), expected_version=body["version"])
        return self.snapshot()

    def save_agents(self, body):
        self.require(WorkspacePermission.CONFIGURE)
        if not isinstance(body, dict) or set(body) != {"version", "agents"}:
            raise ValueError("Provide agent choices and their current version")
        if type(body["version"]) is not int or body["version"] < 0:
            raise ValueError("Invalid version")
        agents = body["agents"]
        if not isinstance(agents, dict) or set(agents) != {a.value for a in AgentId}:
            raise ValueError("Configure all five agents")
        previous = self.agent_choices()
        previous_agents = previous["agents"]
        for agent, mode in agents.items():
            if mode not in ("manual", "python", "llm"):
                raise ValueError("Unsupported agent engine")
            if mode == "llm":
                from .local_llm import configuration, connection_ready
                connection = configuration(self, agent)
                if connection_ready(connection):
                    AgentEngineConfig(AgentId(agent), AgentEngineMode.LLM, "openrouter", connection["model"], SecretReference("openrouter", f"local-session-{agent}"))
                elif previous_agents[agent] != "llm":
                    raise ValueError("Open this agent, choose AI, and connect its own model first")
                # Existing unavailable LLM stages remain blocked, but must not prevent
                # changing other agents back to Python/Manual one at a time.
            else:
                AgentEngineConfig(AgentId(agent), AgentEngineMode(mode))
        self.events.append(stream_id=f"agent-choices:{self.workspace}",
                           event_type="AGENT_CHOICES_SAVED",
                           payload={"agents": agents, "rules": previous["rules"], "actor": self.actor.user_id},
                           idempotency_key=secrets.token_hex(16), expected_version=body["version"])
        return self.snapshot()

    def save_rules(self, body):
        with self.events.transaction():
            self.require(WorkspacePermission.CONFIGURE)
            if not isinstance(body, dict) or set(body) != {"version", "rules"}:
                raise ValueError("Provide research rules and their current agent version")
            PaperDesk.version(body["version"])
            current = self.agent_choices()
            if body["version"] != current["version"]:
                raise StreamVersionConflict("Agent choices changed. Refresh before saving rules.")
            rules = validate_rules(body["rules"])
            if rules == current["rules"]:
                raise ValueError("Change at least one research condition or personal note")
            self.events.append(stream_id=f"agent-choices:{self.workspace}", event_type="AGENT_RULES_SAVED",
                               payload={"agents": current["agents"], "rules": rules, "actor": self.actor.user_id},
                               idempotency_key=secrets.token_hex(16), expected_version=body["version"])
            return self.snapshot()


def make_server(state: PaperWorkspace, key: str, port: int = 8766,
                origin: str = "http://127.0.0.1:3002"):
    if len(key) < 32 or not key.isascii():
        raise ValueError("A strong local access key is required")

    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(LOCAL_HTTP_TIMEOUT_SECONDS)

        def log_message(self, *_):
            pass  # Do not log authentication material or request bodies.

        def reply(self, code, body, cookie=None):
            encoded = b"" if code == 204 else json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(encoded)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            if cookie:
                self.send_header("Set-Cookie", cookie)
            if self.headers.get("Origin") == origin:
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Access-Control-Allow-Credentials", "true")
                self.send_header("Vary", "Origin")
                self.send_header("Access-Control-Allow-Methods", "GET, PUT, OPTIONS")
                self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
            self.end_headers()
            self.wfile.write(encoded)

        def trusted(self):
            expected_host = f"127.0.0.1:{self.server.server_port}"
            if self.headers.get("Host") != expected_host or self.headers.get("Origin") != origin:
                self.reply(403, {"error": "Untrusted browser origin"})
                return False
            return True

        def do_OPTIONS(self):
            if self.trusted():
                self.reply(200, {})

        def do_GET(self):
            self.handle_api(False)

        def do_PUT(self):
            self.handle_api(True)

        def handle_api(self, write):
            if not self.trusted():
                return
            if not write and self.path == "/session/status":
                identity = getattr(self.server, "dashboard_identity", None)
                self.reply(200 if identity else 404, identity or {"error": "No managed dashboard"})
                return
            if write and self.path == "/session/pair":
                try:
                    size = int(self.headers.get("Content-Length", "0"))
                    if self.headers.get("Content-Type") != "application/json" or not 0 < size <= 256:
                        raise ValueError("Invalid pairing handoff")
                    pairing = getattr(self.server, "launcher_pairing", None)
                    if not pairing:
                        raise ValueError("Use the temporary key from your terminal")
                    body = json.loads(self.rfile.read(size))
                    with self.server.session_lock:
                        if not isinstance(body, dict) or set(body) not in ({"ticket"}, {"ticket", "browserProof"}):
                            raise ValueError("Invalid pairing handoff")
                        proof = body.get("browserProof")
                        if proof is not None and (not isinstance(proof, str) or not re.fullmatch(r"[A-Za-z0-9_-]{43}", proof)):
                            raise ValueError("Invalid browser proof")
                        result = pairing.exchange({"ticket": body["ticket"]})
                        cookie = self.server.browser_sessions.issue(self.server.browser_sessions.epoch, proof) if proof else None
                        self.reply(200, result, cookie)
                except (ValueError, TypeError, UnicodeError):
                    self.reply(401, {"error": "Automatic pairing expired or already used. Paste your terminal key in Connections."})
                return
            supplied = self.headers.get("Authorization", "").encode()
            if write and self.path in ("/session/connect", "/session/resume", "/session/end"):
                try:
                    size = int(self.headers.get("Content-Length", "0"))
                    if self.headers.get("Content-Type") != "application/json" or not 0 < size <= 128:
                        raise ValueError("Invalid browser session request")
                    body = json.loads(self.rfile.read(size))
                    sessions = self.server.browser_sessions
                    with self.server.session_lock:
                        if self.path == "/session/connect":
                            if not hmac.compare_digest(supplied, f"Bearer {key}".encode()):
                                self.reply(401, {"error": "Access key was not accepted"})
                            elif not isinstance(body, dict) or set(body) != {"epoch", "browserProof"}:
                                raise ValueError("Invalid browser session request")
                            else:
                                try:
                                    cookie = sessions.issue(body["epoch"], body["browserProof"])
                                except ValueError:
                                    self.reply(409, {"error": "Browser pairing changed. Connect again."})
                                else:
                                    self.reply(204, None, cookie)
                        elif self.path == "/session/resume":
                            if not isinstance(body, dict) or set(body) != {"browserProof"}:
                                raise ValueError("Invalid browser session request")
                            result = sessions.resume(self.headers.get("Cookie", ""), body["browserProof"])
                            self.reply(200 if result else 204, result, None if result else sessions.clear_cookie())
                        elif body != {}:
                            raise ValueError("Invalid browser session request")
                        else:
                            sessions.end()
                            pairing = getattr(self.server, "launcher_pairing", None)
                            if pairing:
                                pairing.invalidate()
                            self.reply(204, None, sessions.clear_cookie())
                except (ValueError, TypeError, UnicodeError):
                    self.reply(400, {"error": "Invalid browser session request"})
                return
            if not hmac.compare_digest(supplied, f"Bearer {key}".encode()):
                self.reply(401, {"error": "Access key was not accepted"})
                return
            routes = {"/agents": state.save_agents, "/agent-rules": state.save_rules, "/chat": state.ask_chat,
                      "/strategies": state.save_library, "/reviews": state.decide_review,
                      "/research/history": lambda body: state.research_action("import_history", body),
                      "/research/history/remove": lambda body: state.research_action("remove_history", body),
                      "/research/fetch": state.fetch_history,
                      "/research/history-connection": state.connect_history,
                      "/research/stock": state.research_stock,
                      "/paper/current-price": state.fetch_current_price,
                      "/connections/forget": state.forget_connections,
                      "/connections/remember": state.remember_connection,
                      "/research/run": lambda body: state.research_action("run", body),
                      "/research/proposal": lambda body: state.research_action("promote", body),
                      "/research/scanner": state.save_scanner,
                      "/research/history-sync": state.save_history_sync,
                      "/research/explain": state.explain_research,
                      "/llm/connection": state.connect_llm,
                      "/llm/limits": state.configure_ai_limits,
                      "/agent-memory": state.memory_action,
                      "/tools/connection": lambda body: state.tool_action("connect", body),
                      "/tools/selection": lambda body: state.tool_action("select", body),
                      "/tools/research": lambda body: state.tool_action("fetch", body),
                      "/adaptation/policy": lambda body: state.adaptation_action("configure", body),
                      "/adaptation/propose": lambda body: state.adaptation_action("propose", body),
                      "/adaptation/decide": lambda body: state.adaptation_action("decide", body),
                      "/providers": state.save_provider, "/paper/quote": state.fetch_quote,
                      "/paper/settings": lambda body: state.desk_action("configure", body),
                      "/paper/observations": lambda body: state.desk_action("observe", body),
                      "/paper/proposals": lambda body: state.desk_action("prepare", body),
                      "/paper/execute": lambda body: state.desk_action("execute", body)}
            try:
                url = urlsplit(self.path)
            except ValueError:
                self.reply(400, {"error": "Invalid request"})
                return
            history_read = not write and url.path == "/market/history"
            if (write and self.path not in routes) or (not write and self.path != "/workspace" and not history_read):
                self.reply(404, {"error": "Unknown endpoint"})
                return
            try:
                if write:
                    size = int(self.headers.get("Content-Length", "0"))
                    maximum = 68000 if self.path == "/research/history" else 64000 if self.path == "/agent-rules" else 4096
                    if self.headers.get("Content-Type") != "application/json" or not 0 < size <= maximum:
                        raise ValueError("Expected a small JSON request")
                    self.connection.settimeout(5)
                    body = json.loads(self.rfile.read(size))
                    if self.path in ("/paper/quote", "/paper/current-price", "/research/stock", "/research/fetch", "/research/explain", "/chat", "/tools/research"):
                        result = routes[self.path](body)
                    else:
                        with state.events.transaction():
                            result = routes[self.path](body)
                else:
                    with state.events.transaction():
                        if history_read:
                            query = parse_qs(url.query, strict_parsing=True, keep_blank_values=True, max_num_fields=2)
                            if set(query) != {"symbol"} or len(query["symbol"]) != 1:
                                raise ValueError("Choose exactly one imported history symbol")
                            result = state.market_history(query["symbol"][0])
                        else:
                            result = state.snapshot()
                if not history_read:
                    with self.server.session_lock:
                        result = {**result, "browserSessionEpoch": self.server.browser_sessions.epoch}
                self.reply(200, result)
            except AuthorizationError:
                self.reply(403, {"error": "Workspace permission denied"})
            except StreamVersionConflict:
                self.reply(409, {"error": "Choices changed elsewhere. Refresh before saving again."})
            except DeskBlocked as exc:
                self.reply(422, {"error": str(exc)})
            except (ValueError, TypeError, UnicodeError, KeyError):
                self.reply(400, {"error": "Invalid request"})
            except (sqlite3.Error, OSError):
                self.reply(503, {"error": "Workspace unavailable. Try again."})

    class LocalPaperServer(ThreadingHTTPServer):
        def __init__(self):
            self.slots = threading.BoundedSemaphore(MAX_LOCAL_CONNECTIONS)
            self.session_lock = threading.RLock()
            self.browser_sessions = BrowserSessions(key)
            super().__init__(("127.0.0.1", port), Handler)

        def process_request(self, request, client_address):
            if not self.slots.acquire(blocking=False):
                self.shutdown_request(request)
                return
            try:
                super().process_request(request, client_address)
            except BaseException:
                self.slots.release()
                raise

        def process_request_thread(self, request, client_address):
            try:
                super().process_request_thread(request, client_address)
            finally:
                self.slots.release()

    return LocalPaperServer()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=Path.cwd() / "workspace-data" / "paper.sqlite3")
    parser.add_argument("--dashboard", type=Path, help="Also serve this built dashboard export at 127.0.0.1:3002")
    parser.add_argument("--open-browser", action="store_true", help="Open Markets, reusing this workspace when it is already running")
    args = parser.parse_args(argv)
    if args.open_browser and not args.dashboard:
        parser.error("--open-browser requires --dashboard")
    key = secrets.token_urlsafe(32)
    try:
        if args.dashboard and args.open_browser and reuse_existing(args.database, args.dashboard):
            import webbrowser
            try:
                opened = webbrowser.open("http://127.0.0.1:3002/#markets")
            except (OSError, webbrowser.Error):
                opened = False
            print("Gekko is already running; reopened your workspace. Keep its original terminal open." if opened else
                  "Gekko is already running. Open http://127.0.0.1:3002/#markets in the paired browser.", flush=True)
            return
        with ExitStack() as resources:
            dashboard = None
            if args.dashboard:
                from .local_dashboard import make_dashboard_server
                dashboard = make_dashboard_server(args.dashboard)
                resources.callback(dashboard.server_close)
            state = PaperWorkspace(args.database)
            server = make_server(state, key)
            server.dashboard_identity = launcher_identity(args.database, args.dashboard) if args.dashboard else None
            server.launcher_pairing = LauncherPairing(key) if args.open_browser else None
            resources.callback(server.server_close)
            scanner_stop, scanner_thread = start_scanner(state)
            dashboard_thread = None
            try:
                if dashboard:
                    dashboard_thread = threading.Thread(target=dashboard.serve_forever, daemon=True)
                    dashboard_thread.start()
                    print("Dashboard: http://127.0.0.1:3002/#universe", flush=True)
                print("Local paper bridge: http://127.0.0.1:8766", flush=True)
                print("Open Connections at http://127.0.0.1:3002 and enter this temporary key:", flush=True)
                print(key, flush=True)
                print("Keep this terminal open. Ctrl+C stops the local workspace.", flush=True)
                if args.open_browser:
                    import webbrowser
                    try:
                        opened = webbrowser.open("http://127.0.0.1:3002/#markets?pair=" + server.launcher_pairing.ticket)
                    except (OSError, webbrowser.Error):
                        opened = False
                    if not opened:
                        print("Open http://127.0.0.1:3002/#connections in your browser manually.", flush=True)
                server.serve_forever()
            except KeyboardInterrupt:
                pass
            finally:
                scanner_stop.set()
                scanner_thread.join(timeout=6)
                if dashboard_thread and dashboard_thread.is_alive():
                    dashboard.shutdown()
                    dashboard_thread.join(timeout=6)
    except (sqlite3.Error, OSError, ValueError) as exc:
        parser.exit(1, f"Could not start the local workspace: {exc}\nClose any existing local servers and check the dashboard export/database path.\n")


if __name__ == "__main__":
    main()
