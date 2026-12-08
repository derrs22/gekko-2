"""Opt-in daily saved-history updates. One bounded request per symbol per UTC day."""
from copy import copy
from datetime import datetime, timedelta, timezone
import secrets

from .access_control import ActorContext, AuthorizationError, WorkspacePermission
from .event_store import StreamVersionConflict
from .local_history import LocalHistory
from .paper_desk import DeskBlocked, PaperDesk
from .paper_research import PaperResearch


class LocalHistorySync:
    def __init__(self, workspace):
        self.owner, self.store = workspace, workspace.events
        self.stream = f"daily-history-sync:{workspace.workspace}"
        self.runs = f"daily-history-sync-runs:{workspace.workspace}"

    def settings(self):
        events = self.owner.audited_events(self.stream)
        return ({**events[-1].payload, "version": events[-1].stream_version} if events else
                {"version": 0, "enabled": False, "actor": None})

    def eligible(self):
        return sorted(symbol for symbol, window in PaperResearch(self.owner).windows().items()
                      if window["provenance"] == "alpaca:iex")

    def snapshot(self, now=None):
        now = now or datetime.now(timezone.utc)
        settings = self.settings()
        settings.pop("actor", None)
        eligible = self.eligible()
        latest = {}
        completed = {}
        for event in self.owner.audited_events(self.runs):
            payload = event.payload
            latest[payload["symbol"]] = dict(payload)
            if payload["status"] in ("updated", "unchanged"):
                completed[payload["symbol"]] = payload["at"]
        for symbol, record in latest.items():
            record["lastSuccessAt"] = completed.get(symbol)
            if record["status"] == "reserved" and now - datetime.fromisoformat(record["at"]) > timedelta(minutes=1):
                record.update(status="incomplete", reason="An attempt did not finish. No automatic retry today; fetch manually to recover.")
        return {**settings, "schedule": "Daily after 00:30 UTC", "eligibleSymbols": eligible,
                "latest": [latest[symbol] for symbol in eligible if symbol in latest]}

    def configure(self, body):
        with self.store.transaction():
            self.owner.require(WorkspacePermission.CONFIGURE)
            if not isinstance(body, dict) or set(body) != {"version", "enabled"} or type(body["enabled"]) is not bool:
                raise ValueError("Expected daily sync version and enabled flag")
            PaperDesk.version(body["version"])
            if body["enabled"]:
                self.owner.require(WorkspacePermission.PROPOSE)
                source = LocalHistory(self.owner).snapshot()
                if not source["configured"] or not source["freePlanConfirmed"] or not self.eligible():
                    raise DeskBlocked("Fetch at least one symbol with your free Alpaca IEX data connection before enabling daily updates.")
            self.store.append(self.stream, "DAILY_HISTORY_SYNC_SETTINGS_SAVED",
                              {"enabled": body["enabled"], "actor": self.owner.actor.user_id},
                              secrets.token_hex(16), expected_version=body["version"])

    def tick(self, now=None, transport=None, stop=None):
        now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
        if now.hour == 0 and now.minute < 30 or stop is not None and stop.is_set():
            return False
        with self.store.transaction():
            settings = self.settings()
            if not settings["enabled"]:
                return False
            source = LocalHistory(self.owner).snapshot(now)
            if not source["configured"] or not source["freePlanConfirmed"]:
                return False  # Await reconnection without consuming today's attempt.
            events = self.owner.audited_events(self.runs)
            latest = {}
            for event in events:
                latest[event.payload["symbol"]] = event
            if any(event.payload["status"] == "reserved" and now - event.occurred_at < timedelta(minutes=1)
                   for event in latest.values()):
                return False  # Serialize overlapping workers without holding a lock across network I/O.
            attempted = {event.payload["symbol"] for event in events if event.occurred_at.date() == now.date()}
            symbol = next((symbol for symbol in self.eligible() if symbol not in attempted), None)
            if not symbol:
                return False
            actor_workspace = copy(self.owner)
            actor_workspace.actor = ActorContext(settings["actor"])
            version = PaperResearch(actor_workspace).versions()["historyVersion"]
            attempt = f"daily-history-sync:{self.owner.workspace}:{now.date()}:{symbol}"
            result = {"symbol": symbol, "at": now.isoformat(), "settingsVersion": settings["version"],
                      "status": "reserved", "reason": "Daily update started."}
            self.store.append(self.runs, "DAILY_HISTORY_SYNC_RESERVED", result, attempt, occurred_at=now)

        def guard():
            current = self.settings()
            if (not current["enabled"] or current["version"] != settings["version"]
                    or stop is not None and stop.is_set()):
                raise DeskBlocked("Daily updates were stopped or settings changed. The response was not saved.")
            if symbol not in self.eligible():
                raise DeskBlocked("History source changed. Saved evidence was preserved.")

        try:
            outcome = LocalHistory(actor_workspace).fetch({"version": version, "symbol": symbol, "confirmed": True},
                                                         transport, now=now, guard=guard)
            result.update(outcome, reason=("Completed daily history saved." if outcome["status"] == "updated" else
                                          "No changed completed bars; saved history and research versions were preserved."))
        except AuthorizationError:
            result.update(status="blocked", reason="Daily sync authority was revoked. No history was saved.")
        except StreamVersionConflict:
            result.update(status="blocked", reason="Research inputs changed during the update. Fetch manually or wait for the next daily check.")
        except DeskBlocked as exc:
            result.update(status="blocked", reason=str(exc))
        except (ValueError, KeyError, TypeError):
            result.update(status="blocked", reason="History could not be validated. Saved evidence was preserved.")
        with self.store.transaction():
            self.owner.audited_events(self.runs)
            self.store.append(self.runs, "DAILY_HISTORY_SYNC_FINISHED", result, f"{attempt}:result", occurred_at=now)
        return True
