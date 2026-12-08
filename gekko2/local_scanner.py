"""Opt-in local research scheduling; never fetches data or creates orders."""
from copy import copy
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import hashlib
import json
import secrets
import sqlite3
import threading

from .access_control import ActorContext, AuthorizationError, WorkspacePermission
from .paper_desk import DeskBlocked, PaperDesk, number
from .paper_research import PaperResearch
from .local_history_sync import LocalHistorySync


class LocalScanner:
    def __init__(self, workspace):
        self.owner, self.store = workspace, workspace.events
        self.stream = f"research-scanner:{workspace.workspace}"
        self.attempts = f"research-scanner-runs:{workspace.workspace}"

    def settings(self):
        events = self.owner.audited_events(self.stream)
        if events:
            return {**events[-1].payload, "version": events[-1].stream_version}
        return {"version": 0, "enabled": False, "intervalMinutes": 15, "quantity": "1", "stopPercent": "2", "actor": None}

    def snapshot(self):
        settings = self.settings()
        attempts = self.owner.audited_events(self.attempts)
        return {k:v for k,v in settings.items() if k != "actor"} | {"latest": attempts[-1].payload if attempts else None}

    def configure(self, body):
        with self.store.transaction():
            self.owner.require(WorkspacePermission.CONFIGURE)
            if not isinstance(body, dict) or set(body) != {"version", "enabled", "intervalMinutes", "quantity", "stopPercent"}:
                raise ValueError("Expected complete scanner settings")
            PaperDesk.version(body["version"])
            if type(body["enabled"]) is not bool or type(body["intervalMinutes"]) is not int or not 15 <= body["intervalMinutes"] <= 1440:
                raise ValueError("Scanner interval must be 15 to 1440 minutes")
            quantity = number(body["quantity"], "scanner shares")
            stop = number(body["stopPercent"], "scanner stop", maximum=Decimal(20))
            if body["enabled"]:
                self.owner.require(WorkspacePermission.PROPOSE)
                if not PaperDesk(self.owner).settings()["version"] or not PaperResearch(self.owner).windows() or not self.owner.library()["selected"]:
                    raise DeskBlocked("Configure paper limits, import history and select a strategy before enabling the scanner.")
                if any(mode != "python" for mode in self.owner.agent_choices()["agents"].values()):
                    raise DeskBlocked("Automatic research requires all five stages to use Python.")
            self.store.append(self.stream, "SCANNER_SETTINGS_SAVED",
                              {"enabled":body["enabled"], "intervalMinutes":body["intervalMinutes"], "quantity":str(quantity),
                               "stopPercent":str(stop), "actor":self.owner.actor.user_id},
                              secrets.token_hex(16), expected_version=body["version"])

    def tick(self, now=None):
        now = now or datetime.now(timezone.utc)
        with self.store.transaction():
            settings = self.settings()
            if not settings["enabled"]:
                return False
            attempts = self.owner.audited_events(self.attempts)
            last = attempts[-1].payload if attempts else None
            if last and last["settingsVersion"] == settings["version"] and now < datetime.fromisoformat(last["at"]) + timedelta(minutes=settings["intervalMinutes"]):
                return False
            # The enabler's current authority is checked without changing shared UI authority.
            actor_workspace = copy(self.owner)
            actor_workspace.actor = ActorContext(settings["actor"])
            result = {"at":now.isoformat(), "settingsVersion":settings["version"], "status":"blocked", "reason":"", "runId":None}
            try:
                actor_workspace.require(WorkspacePermission.PROPOSE)
                research = PaperResearch(actor_workspace)
                versions = research.versions()
                desk = PaperDesk(actor_workspace).snapshot()
                evidence = {"versions":versions, "quotes":desk["quotes"], "account":desk["account"]}
                fingerprint = hashlib.sha256(json.dumps(evidence, sort_keys=True).encode()).hexdigest()
                result["fingerprint"] = fingerprint
                if any(mode != "python" for mode in actor_workspace.agent_choices()["agents"].values()):
                    result.update(status="paused", reason="A stage uses Manual. Automatic research is paused.")
                elif last and last["settingsVersion"] == settings["version"] and last.get("fingerprint") == fingerprint and last["status"] in ("completed", "unchanged"):
                    result.update(status="unchanged", reason="No new input evidence. No duplicate research run created.")
                else:
                    run_id = f"scanner-{settings['version']}-{int(now.timestamp())}"
                    research.run({"id":run_id, "quantity":settings["quantity"], "stopPercent":settings["stopPercent"], "versions":versions})
                    result.update(status="completed", reason="Research recorded. Proposal, approval and simulation remain separate.", runId=run_id)
            except AuthorizationError:
                result["reason"] = "Scanner authority was revoked. No research ran."
            except DeskBlocked as exc:
                result["reason"] = str(exc)
            self.store.append(self.attempts, "SCANNER_CHECK_RECORDED", result, secrets.token_hex(16), occurred_at=now)
            return True


def start_scanner(workspace):
    """Run only with the local CLI; persisted settings are disabled by default."""
    stop = threading.Event()
    def work():
        while not stop.is_set():
            for operation in (lambda: LocalHistorySync(workspace).tick(stop=stop), lambda: LocalScanner(workspace).tick()):
                if stop.is_set():
                    break
                try:
                    operation()
                except (AuthorizationError, DeskBlocked, ValueError, KeyError, sqlite3.Error, OSError):
                    # Corrupt/unavailable ledgers fail closed; no fallback or raw exception logging.
                    pass
            stop.wait(10)
    thread = threading.Thread(target=work, name="gekko2-paper-research", daemon=True)
    thread.start()
    return stop, thread
