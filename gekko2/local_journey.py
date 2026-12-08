"""One explicit stock research task; no model call, draft, approval or order."""
from datetime import datetime, timezone
import re
import secrets

from .access_control import WorkspacePermission
from .local_history import LocalHistory
from .local_scanner import LocalScanner
from .paper_desk import DeskBlocked, PaperDesk
from .paper_research import PaperResearch
from .research_tools import ResearchTools


class StockResearch:
    def __init__(self, owner):
        self.owner, self.store = owner, owner.events
        self.stream = f"stock-research:{owner.workspace}"

    def snapshot(self):
        events = self.owner.audited_events(self.stream)
        latest = next((e.payload for e in reversed(events) if e.event_type == "STOCK_RESEARCH_FINISHED"), None)
        return latest

    def run(self, body):
        if (not isinstance(body, dict) or set(body) != {"id", "symbol", "includeNews", "versions"}
                or not isinstance(body["id"], str) or not re.fullmatch(r"[A-Za-z0-9-]{8,80}", body["id"])
                or not isinstance(body["symbol"], str) or not re.fullmatch(r"[A-Z][A-Z0-9.\-]{0,14}", body["symbol"])
                or type(body["includeNews"]) is not bool):
            raise ValueError("Choose one US stock for research")
        research = PaperResearch(self.owner)
        ident = f"stock-research:{self.owner.workspace}:{body['id']}"
        with self.store.transaction():
            self.owner.require(WorkspacePermission.PROPOSE)
            self.owner.audited_events(self.stream)
            previous = self.store.find(ident)
            if previous:
                if previous.payload != body:
                    raise DeskBlocked("Research request identity was reused. Start a new research task.")
                return  # An interrupted/failed task is not automatically retried.
            if body["versions"] != research.versions():
                raise DeskBlocked("Your settings changed. Refresh before researching this stock.")
            if not PaperDesk(self.owner).settings()["version"]:
                raise DeskBlocked("Save your paper account limits first.")
            if not self.owner.library()["selected"]:
                raise DeskBlocked("Choose a strategy first, then return to your stock.")
            self.store.append(self.stream, "STOCK_RESEARCH_STARTED", body, ident)
            base = research.versions()
        symbol, warnings = body["symbol"], []

        def unchanged():
            self.owner.require(WorkspacePermission.PROPOSE)
            self.owner.audited_events(self.stream)
            current = research.versions()
            if any(current[k] != base[k] for k in base if k != "historyVersion"):
                raise DeskBlocked("Your rules or account changed during research. Run again with the new settings.")

        status, message, run_id = "blocked", "", None
        try:
            history = LocalHistory(self.owner)
            window = research.windows().get(symbol)
            now = datetime.now(timezone.utc)
            if (window and window["provenance"] != "alpaca:iex"
                    and (now - datetime.fromisoformat(window["lastAt"])).total_seconds() > 96 * 3600):
                raise DeskBlocked("Your imported CSV is older than 96 hours. Import recent completed sessions, or explicitly remove this CSV window and choose Alpaca. Research will not replace your CSV automatically.")
            imported = next((event for event in reversed(self.owner.audited_events(f"{research.prefix}:history"))
                             if window and event.payload.get("id") == window["id"]), None)
            checked_today = any(event.event_type == "STOCK_HISTORY_CHECKED" and event.payload["symbol"] == symbol
                                and event.occurred_at.astimezone(timezone.utc).date() == now.date()
                                for event in self.owner.audited_events(self.stream))
            refresh = not window or (window["provenance"] == "alpaca:iex" and imported
                                     and imported.occurred_at.astimezone(timezone.utc).date() < now.date() and not checked_today)
            if refresh:
                def history_unchanged():
                    unchanged()
                    current_window = research.windows().get(symbol)
                    if (current_window["id"] if current_window else None) != (window["id"] if window else None):
                        raise DeskBlocked("The saved history source changed during research. Review it before fetching again.")

                outcome = history.fetch({"version": research.versions()["historyVersion"], "symbol": symbol, "confirmed": True}, guard=history_unchanged)
                with self.store.transaction():
                    unchanged()
                    checked_at = datetime.now(timezone.utc)
                    self.store.append(self.stream, "STOCK_HISTORY_CHECKED", {
                        "symbol": symbol, "source": "alpaca:iex", "status": outcome["status"],
                        "lastAt": outcome["lastAt"], "at": checked_at.isoformat()}, ident + ":history-checked", occurred_at=checked_at)
            try:
                self.owner.fetch_current_price({"symbol": symbol}, guard=unchanged, snapshot=False)
            except DeskBlocked as exc:
                warnings.append(str(exc))  # Historical checks remain useful; freshness still blocks proposals.
            if body["includeNews"]:
                try:
                    unchanged()
                    ResearchTools(self.owner).fetch({"id": secrets.token_hex(16), "symbol": symbol, "consent": True})
                except DeskBlocked as exc:
                    warnings.append(str(exc))
            with self.store.transaction():
                unchanged()
                assumptions = LocalScanner(self.owner).snapshot()
                run_id = body["id"]
                research.run({"id": run_id, "quantity": assumptions["quantity"], "stopPercent": assumptions["stopPercent"],
                              "versions": research.versions(), "symbol": symbol})
                status = "complete"
                message = "Research checks saved. Review the evidence and any reasons to wait."
        except DeskBlocked as exc:
            message = str(exc)
        with self.store.transaction():
            self.owner.require(WorkspacePermission.PROPOSE)
            self.owner.audited_events(self.stream)
            self.store.append(self.stream, "STOCK_RESEARCH_FINISHED", {
                "id": body["id"], "symbol": symbol, "status": status, "message": message,
                "warnings": warnings, "runId": run_id if status == "complete" else None,
                "at": datetime.now(timezone.utc).isoformat(), "includeNews": body["includeNews"]}, ident + ":finished")
