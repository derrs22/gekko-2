"""On-demand deterministic paper research over user-attested completed daily data."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import csv
import hashlib
import io
import json
import re
import secrets

from .access_control import WorkspacePermission
from .event_store import StreamVersionConflict
from .journal import ExecutionJournal
from .models import JournalEvent
from .paper_desk import DeskBlocked, PaperDesk, number
from .presets import STRATEGY_PRESETS
from .indicator_evidence import indicator_evidence
from .agent_rules import evaluate_rules
from .timeframes import TIMEFRAMES, aggregate_rows, timeframe_window, validate_timeframe

SUPPORTED = {p.strategy_id: p for p in STRATEGY_PRESETS if p.strategy_id in ("trend", "mean_reversion", "breakout", "rotation")}


def parse_daily_csv(text, now):
    if not isinstance(text, str) or not 1 <= len(text.encode()) <= 64000:
        raise ValueError("Provide a daily CSV up to 64 KB")
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")))
    if reader.fieldnames not in (["timestamp", "close", "volume"], ["timestamp", "open", "high", "low", "close", "volume"]):
        raise DeskBlocked("CSV headers must be timestamp,close,volume or timestamp,open,high,low,close,volume, with timezone-aware completed-session timestamps.")
    rows = []
    previous = None
    for row in reader:
        if len(rows) >= 400 or set(row) != set(reader.fieldnames) or any(v is None for v in row.values()):
            raise DeskBlocked("Use 20 to 400 complete daily rows, with exactly the declared columns.")
        at = datetime.fromisoformat(row["timestamp"].strip())
        if at.tzinfo is None or at.utcoffset() is None or at > now:
            raise DeskBlocked("Every session timestamp must include a timezone and be in the past.")
        at = at.astimezone(timezone.utc)
        if previous and not timedelta(hours=18) <= at - previous <= timedelta(days=7):
            raise DeskBlocked("Daily rows must be ordered, unique and no more than seven days apart.")
        close = number(row["close"].strip(), "daily close")
        volume = number(row["volume"].strip(), "daily volume", minimum=Decimal("-1"), maximum=Decimal("1000000000000"))
        if volume < 0:
            raise ValueError("Volume cannot be negative")
        candle = {"at": at.isoformat(), "close": str(close), "volume": str(volume)}
        if "open" in row:
            prices = {key: number(row[key].strip(), f"daily {key}") for key in ("open", "high", "low")}
            if not prices["low"] <= min(prices["open"], close) <= max(prices["open"], close) <= prices["high"]:
                raise DeskBlocked("Daily OHLC prices must fit within the low and high.")
            candle.update({key: str(value) for key, value in prices.items()})
        rows.append(candle)
        previous = at
    if len(rows) < 20:
        raise DeskBlocked("At least 20 completed daily sessions are required.")
    return rows


def signal(strategy_id, rows, parameters=None):
    """Preset rules only; this does not optimize parameters or estimate performance."""
    if strategy_id not in ("trend", "mean_reversion", "breakout"):
        raise ValueError("This strategy requires watchlist research or is unsupported")
    parameters = parameters or SUPPORTED[strategy_id].default_parameters
    prices = [Decimal(r["close"]) for r in rows]
    if not prices:
        return False, Decimal(0), "No completed bars are available for this timeframe."
    mean = lambda values: sum(values) / len(values)
    last = prices[-1]
    if strategy_id == "trend":
        if len(prices) < parameters["slow"]:
            return False, Decimal(0), f"Trend needs {parameters['slow']} completed bars."
        fast_period, slow_period = parameters["fast"], parameters["slow"]
        fast, slow = mean(prices[-fast_period:]), mean(prices[-slow_period:])
        matched = last > fast > slow
        return matched, last / slow - 1, f"Close {last:.4f}; SMA({fast_period}) {fast:.4f}; SMA({slow_period}) {slow:.4f}. Requires close > fast SMA > slow SMA."
    if strategy_id == "mean_reversion":
        lookback, threshold = parameters["lookback"], Decimal(str(parameters["entry_z"]))
        if len(prices) < lookback:
            return False, Decimal(0), f"Mean reversion needs {lookback} completed bars."
        window = prices[-lookback:]
        average = mean(window)
        deviation = mean([(p - average) ** 2 for p in window]).sqrt()
        z = (last - average) / deviation if deviation else Decimal(0)
        return deviation > 0 and z < -threshold, -z / 10, f"{lookback}-bar population z-score {z:.4f}. Requires z < -{threshold}."
    lookback, threshold = parameters["lookback"], Decimal(str(parameters["volume_multiple"]))
    if len(rows) < lookback + 1:
        return False, Decimal(0), f"Breakout needs {lookback + 1} completed bars."
    prior = rows[-lookback-1:-1]
    high = max(Decimal(r["close"]) for r in prior)
    average_volume = mean([Decimal(r["volume"]) for r in prior])
    multiple = Decimal(rows[-1]["volume"]) / average_volume if average_volume else Decimal(0)
    matched = last > high and average_volume > 0 and multiple >= threshold
    return matched, last / high - 1, f"Close {last:.4f}; prior {lookback}-close high {high:.4f}; volume ratio {multiple:.4f}. Requires a close breakout and volume >= {threshold}x."


def rotation_signals(windows, parameters=None):
    """Rank only this imported watchlist, never imply a market-wide universe."""
    parameters = parameters or SUPPORTED["rotation"].default_parameters
    lookback, cap = parameters["lookback"], parameters["selection_count"]
    reason = f"Relative strength needs at least two symbols with {lookback + 1} aligned bars and the same provenance."
    invalid = {symbol: (False, Decimal(0), reason) for symbol in windows}
    if len(windows) < 2 or any(len(w["rows"]) < lookback + 1 for w in windows.values()):
        return invalid
    dates = [[datetime.fromisoformat(r["at"]).date() for r in w["rows"][-lookback-1:]] for w in windows.values()]
    if any(d != dates[0] for d in dates[1:]) or len({w["provenance"] for w in windows.values()}) != 1:
        return invalid
    scores = {symbol: Decimal(w["rows"][-1]["close"]) / Decimal(w["rows"][-lookback-1]["close"]) - 1
              for symbol, w in windows.items()}
    ranked = sorted(scores, key=lambda symbol: (-scores[symbol], symbol))
    return {symbol: (scores[symbol] > 0 and rank <= cap, scores[symbol],
                    f"{lookback}-bar return {scores[symbol]:.4%}; rank {rank} of {len(windows)} imported symbols. Requires positive return and rank <= {cap}. Ties use symbol order. Candidates are alternatives; no automatic rotation.")
            for rank, symbol in enumerate(ranked, 1)}


class PaperResearch:
    def __init__(self, workspace):
        self.owner, self.store = workspace, workspace.events
        self.prefix = f"research:{workspace.workspace}"

    def windows(self):
        latest = {}
        for e in self.owner.audited_events(f"{self.prefix}:history"):
            if e.event_type == "DAILY_HISTORY_REMOVED":
                latest.pop(e.payload["symbol"], None)
            else:
                latest[e.payload["symbol"]] = e.payload
        return latest

    def analysis_windows(self, now=None, timeframe=None):
        now = now or datetime.now(timezone.utc)
        timeframe = validate_timeframe(timeframe if timeframe is not None else self.owner.library()["timeframe"])
        return {symbol: timeframe_window(window, timeframe, now) for symbol, window in self.windows().items()}

    def snapshot(self):
        for suffix in ("history", "runs", "promotions"):
            if not self.store.verify_stream(f"{self.prefix}:{suffix}"):
                raise DeskBlocked("Research ledger audit failed. Restore a verified backup.")
        events = self.store.load(f"{self.prefix}:history")
        windows = self.windows()
        now = datetime.now(timezone.utc)
        analysis = self.analysis_windows(now=now)
        promotions = self.store.load(f"{self.prefix}:promotions")
        runs = []
        for e in reversed(self.store.load(f"{self.prefix}:runs")[-10:]):
            run = {k: v for k, v in e.payload.items() if k != "request"}
            run["promoted"] = [p.payload["candidateId"] for p in promotions if p.payload["runId"] == run["id"]]
            from .local_llm import LocalLLM
            completed = LocalLLM(self.owner).completed_agents(run)
            run["stages"] = [{**stage, "status":"complete", "summary":stage["summary"] + " AI explanation recorded for this connection."}
                             if stage["status"] == "awaiting_llm" and stage["agent"] in completed else stage for stage in run["stages"]]
            runs.append(run)
        return {"version": events[-1].stream_version if events else 0,
                "windows": [{k: v for k, v in w.items() if k != "rows"} |
                            {"timeframe": analysis[symbol]["timeframe"], "barCount": analysis[symbol]["count"],
                             "dailyCount": analysis[symbol]["dailyCount"], "lastBarAt": analysis[symbol]["lastBarAt"],
                             "barCounts": {frame: len(aggregate_rows(w["rows"], frame, now)) for frame in TIMEFRAMES}}
                            for symbol, w in windows.items()],
                "runs": runs, "supportedStrategies": list(SUPPORTED)}

    def import_history(self, body):
        self.owner.require(WorkspacePermission.PROPOSE)
        if not isinstance(body, dict) or set(body) != {"version", "symbol", "source", "csv", "completed"}:
            raise ValueError("Expected a complete history import")
        PaperDesk.version(body["version"])
        if not isinstance(body["symbol"], str) or not re.fullmatch(r"[A-Z][A-Z0-9.\-]{0,14}", body["symbol"]):
            raise ValueError("Expected a US equity symbol")
        if body["completed"] is not True or not isinstance(body["source"], str) or not 2 <= len(body["source"].strip()) <= 120:
            raise DeskBlocked("Name the source and confirm completed sessions with consistent split adjustments.")
        rows = parse_daily_csv(body["csv"], datetime.now(timezone.utc))
        self.save_window(body, rows, provenance="manual_csv")

    def save_window(self, body, rows, *, provenance):
        windows = self.windows()
        if body["symbol"] not in windows and len(windows) >= 10:
            raise DeskBlocked("This local research watchlist is limited to 10 symbols.")
        ident = secrets.token_hex(16)
        self.store.append(f"{self.prefix}:history", "DAILY_HISTORY_IMPORTED",
                          {"id": ident, "symbol": body["symbol"], "source": body["source"].strip(),
                           "provenance": provenance, "completedAttested": provenance == "manual_csv",
                           "count": len(rows), "lastAt": rows[-1]["at"], "rows": rows},
                          f"history:{ident}", expected_version=body["version"])

    def remove_history(self, body):
        self.owner.require(WorkspacePermission.PROPOSE)
        if not isinstance(body, dict) or set(body) != {"version", "symbol"}:
            raise ValueError("Expected a history version and symbol")
        PaperDesk.version(body["version"])
        if not isinstance(body["symbol"], str):
            raise ValueError("Expected a history symbol")
        snapshot = self.snapshot()
        if body["version"] != snapshot["version"]:
            raise StreamVersionConflict("Research history changed. Refresh before removing a symbol.")
        window = self.windows().get(body["symbol"])
        if window is None:
            raise DeskBlocked("This symbol is not in the research watchlist.")
        ident = secrets.token_hex(16)
        self.store.append(f"{self.prefix}:history", "DAILY_HISTORY_REMOVED",
                          {"symbol": body["symbol"], "historyId": window["id"]},
                          f"history-remove:{ident}", expected_version=body["version"])

    def versions(self):
        history = self.owner.audited_events(f"{self.prefix}:history")
        return {"historyVersion": history[-1].stream_version if history else 0, "agentVersion": self.owner.agent_choices()["version"],
                "settingsVersion": PaperDesk(self.owner).settings()["version"], "libraryVersion": self.owner.library()["version"],
                "configVersion": self.owner.configs.latest(self.owner.workspace).version}

    def run(self, body):
        config = self.owner.require(WorkspacePermission.PROPOSE)
        if (not isinstance(body, dict) or set(body) - {"symbol"} != {"id", "quantity", "stopPercent", "versions"}
                or "symbol" in body and (not isinstance(body["symbol"], str) or not re.fullmatch(r"[A-Z][A-Z0-9.\-]{0,14}", body["symbol"]))):
            raise ValueError("Expected a research run and frozen input versions")
        if not isinstance(body["id"], str) or not re.fullmatch(r"[a-zA-Z0-9-]{1,80}", body["id"]):
            raise ValueError("Invalid research run identity")
        key = f"research-run:{self.owner.workspace}:{body['id']}"
        existing = self.store.find(key)
        if existing:
            if existing.payload["request"] != body:
                raise StreamVersionConflict("Run identity was reused with different inputs")
            return
        versions = self.versions()
        if (not isinstance(body["versions"], dict) or any(type(v) is not int for v in body["versions"].values())
                or body["versions"] != versions):
            raise StreamVersionConflict("Research inputs changed. Refresh before running.")
        quantity = number(body["quantity"], "requested shares")
        stop_percent = number(body["stopPercent"], "stop distance", maximum=Decimal(20))
        now = datetime.now(timezone.utc)
        library = self.owner.library()
        timeframe = library["timeframe"]
        choices = self.owner.agent_choices()
        agents, user_rules = choices["agents"], choices["rules"]
        manual = [a for a, mode in agents.items() if mode == "manual"]
        candidates, stages, evidence = [], [], []
        if manual:
            stages = [{"agent": a, "status": "waiting" if a in manual else "not_run",
                       "summary": "Manual engine: you lead this stage." if a in manual else "Waiting for manual stages before Python research."} for a in ("octopus", "hawk", "owl", "beaver", "gekko")]
        else:
            raw_windows = self.windows()
            windows = self.analysis_windows(now, timeframe)
            selected, parameters = library["selected"], library["parameters"]
            if not windows or not selected:
                raise DeskBlocked("Import daily sessions and select a strategy before running research.")
            evidence = [{"symbol":symbol,"historyId":window["id"],"source":window["source"],"at":window["lastBarAt"],
                         "timeframe":timeframe,"barCount":window["count"],"dailyCount":window["dailyCount"],"lastBarAt":window["lastBarAt"],
                         "indicators":indicator_evidence(window["rows"],library["indicators"])}
                        for symbol,window in sorted(windows.items())
                        if not body.get("symbol") or symbol == body["symbol"]] if library["indicators"] else []
            rotation = rotation_signals(windows, parameters["rotation"]) if "rotation" in selected else {}
            for symbol, window in sorted(windows.items()):
                if body.get("symbol") and symbol != body["symbol"]:
                    continue
                checks = evaluate_rules(user_rules, window["rows"])
                blocked = next((check for check in checks if check["status"] == "blocked"), None)
                failed = next((check for check in checks if check["status"] == "failed"), None)
                for strategy_id in selected:
                    if strategy_id not in SUPPORTED:
                        continue
                    matched, score, explanation = rotation[symbol] if strategy_id == "rotation" else signal(strategy_id, window["rows"], parameters[strategy_id])
                    c = {"id": f"{symbol}:{strategy_id}", "symbol": symbol, "strategyId": strategy_id,
                         "historyId": window["id"], "source": window["source"], "provenance": window["provenance"], "score": str(score),
                         "timeframe": timeframe, "barCount": window["count"], "dailyCount": window["dailyCount"], "lastBarAt": window["lastBarAt"],
                         "parameters": parameters[strategy_id], "explanation": explanation, "ruleChecks": checks,
                         "status": "no_signal", "reason": "Rule did not match.",
                         "quantity": "0", "referencePrice": "0", "stopPrice": "0", "plannedLoss": "0"}
                    if not window["rows"]:
                        c.update(status="blocked", reason=f"No completed {timeframe} bars are available. Import more completed daily history.")
                    elif blocked:
                        c.update(status="blocked", reason=f"{blocked['agent']} research filter: {blocked['reason']}")
                    elif failed:
                        c.update(reason=f"{failed['agent']} research filter: {failed['reason']}")
                    elif matched:
                        try:
                            last_at = datetime.fromisoformat(window["lastAt"])
                            if not 0 <= (now - last_at).total_seconds() <= 96 * 3600:
                                raise DeskBlocked("Daily history is older than 96 hours. Import recent completed sessions.")
                            desk = PaperDesk(self.owner)
                            quote = desk.observation(symbol)
                            close = Decimal(raw_windows[symbol]["rows"][-1]["close"])
                            if abs(quote.price - close) / close > Decimal("0.02"):
                                raise DeskBlocked("Current price differs from the last daily close by more than 2 percent.")
                            stop = quote.price * (1 - stop_percent / 100)
                            intent, risk = desk.assess(strategy_id, symbol, str(quantity), str(stop), now=now)
                            c.update(status="ready", reason=risk.reason, quantity=str(risk.approved_quantity),
                                     referencePrice=str(intent.reference_price), stopPrice=str(stop), plannedLoss=str(risk.planned_loss))
                        except DeskBlocked as exc:
                            c.update(status="blocked", reason=str(exc))
                    candidates.append(c)
            candidates.sort(key=lambda c: (c["status"] == "ready", Decimal(c["score"]), c["id"]), reverse=True)
            skipped = [s for s in selected if s not in SUPPORTED]
            stages = [
                {"agent": "octopus", "status": "complete", "summary": f"Evaluated {timeframe} bars from saved completed daily history with your selected presets and shared AND research filters. Personal notes are not executable. Unsupported selections skipped: {', '.join(skipped) or 'none'}."},
                {"agent": "hawk", "status": "complete", "summary": f"Ranked {len(candidates)} symbol/rule checks by a rule score, not predicted return."},
                {"agent": "owl", "status": "complete", "summary": "Checked source timestamps and fresh quote evidence for matching signals. No news or filings were read."},
                {"agent": "beaver", "status": "complete", "summary": "Each matching signal was checked against the same account risk service. Candidates are alternatives, not a combined allocation."},
                {"agent": "gekko", "status": "complete", "summary": f"{sum(c['status'] == 'ready' for c in candidates)} candidates ready for a separate proposal and human review. No order submitted."}]
        for stage in stages:
            if agents[stage["agent"]] == "llm" and not manual:
                stage.update(status="awaiting_llm", summary=stage["summary"] + " Deterministic checks finished; request this agent's AI explanation before preparing a proposal.")
        from .research_tools import ResearchTools
        tool_context = ResearchTools(self.owner).context("owl")
        if not manual and tool_context["items"]:
            relevant = [item for item in tool_context["items"] if item["symbol"] in windows]
            count = sum(len(item["articles"]) for item in relevant)
            if count:
                owl = next(stage for stage in stages if stage["agent"] == "owl")
                owl["summary"] = (f"Checked source timestamps and fresh quote evidence. {count} recent news titles/excerpts "
                                  f"from {tool_context['selected']} are attached for review. No full articles or filings were verified.")
        payload = {"id": body["id"], "request": body, **versions, "timeframe": timeframe, "at": now.isoformat(),
                   "requestedSymbol": body.get("symbol"),
                   "expiresAt": (now + timedelta(minutes=10)).isoformat(), "stages": stages, "candidates": candidates,
                   "indicatorEvidence": evidence, "userRules": user_rules,
                   "researchToolEvidence": tool_context}
        self.store.append(f"{self.prefix}:runs", "PYTHON_RESEARCH_RUN", payload, key, occurred_at=now)
        for stage in stages:
            ExecutionJournal(self.store).record(JournalEvent(f"{key}:{stage['agent']}", self.owner.workspace,
                "research_run", f"{'manual' if agents[stage['agent']] == 'manual' else 'python'}:{stage['agent']}", config.version, (body["id"],),
                {"reason": stage["summary"], "status": stage["status"]}, now), f"{key}:{stage['agent']}:journal")

    def promote(self, body):
        self.owner.require(WorkspacePermission.PROPOSE)
        if not isinstance(body, dict) or set(body) != {"runId", "candidateId"} or not all(isinstance(v, str) for v in body.values()):
            raise ValueError("Expected a research candidate identity")
        key = f"research-proposal:{self.owner.workspace}:" + hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
        if self.store.find(key):
            return  # Repeated clicks or a timed-out response do not create another draft.
        e = self.store.find(f"research-run:{self.owner.workspace}:{body['runId']}")
        if not e:
            raise DeskBlocked("Research run was not found in this workspace.")
        run = e.payload
        if datetime.fromisoformat(run["expiresAt"]) <= datetime.now(timezone.utc) or any(run[k] != v for k, v in self.versions().items()):
            raise DeskBlocked("Research expired or inputs changed. Run fresh research.")
        from .local_llm import LocalLLM
        required = {a for a, mode in self.owner.agent_choices()["agents"].items() if mode == "llm"}
        if required - LocalLLM(self.owner).completed_agents(run):
            raise DeskBlocked("Selected AI agents need current explanations before preparing a proposal.")
        candidate = next((c for c in run["candidates"] if c["id"] == body["candidateId"]), None)
        if not candidate or candidate["status"] != "ready":
            raise DeskBlocked("Only a checked, ready candidate can become a proposal.")
        desk = PaperDesk(self.owner)
        current = desk.observation(candidate["symbol"])
        reference = Decimal(candidate["referencePrice"])
        if abs(current.price - reference) / reference > Decimal("0.02"):
            raise DeskBlocked("Price moved more than 2 percent. Run fresh research.")
        basis = ("Alpaca IEX single-exchange daily bars; split adjustment requested; prior UTC dates only; provider/calendar correctness not independently verified"
                 if candidate.get("provenance") == "alpaca:iex" else "user-imported CSV; completed/split-consistent sessions attested")
        summary = f"Python {run.get('timeframe', 'daily')} bar research: {candidate['explanation']} Source: {candidate['source']} ({basis}). No news, optimization or backtest."
        desk.prepare({"strategyId": candidate["strategyId"], "symbol": candidate["symbol"], "quantity": candidate["quantity"],
                      "stopPrice": candidate["stopPrice"], "summary": summary, "settingsVersion": run["settingsVersion"], "libraryVersion": run["libraryVersion"]},
                     research={"researchRunId": run["id"], "researchSource": "python:owl", "historyId": candidate["historyId"],
                               "historyVersion": run["historyVersion"], "agentVersion": run["agentVersion"]})
        proposal = desk.proposals()[-1]
        self.store.append(f"{self.prefix}:promotions", "RESEARCH_PROPOSAL_PREPARED", {**body, "proposalId": proposal["id"]}, key)
