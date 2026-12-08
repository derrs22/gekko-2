"""Durable local simulation desk. No external broker or invented market prices."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal
import hashlib
import json
import re
import secrets

from .event_store import StreamVersionConflict
from .models import (AccountSnapshot, BrokerCapability, MarketDataObservation, OrderIntent,
                     JournalEvent, OrderSide, OrderStatus, PositionManagementContract, RiskPolicy, StrategyVersion)
from .paper_broker import PaperBroker
from .paper_workflow import HumanApproval, PaperTradingWorkflow, ResearchAssessment
from .journal import ExecutionJournal
from .risk import evaluate_order


class DeskBlocked(ValueError):
    """A recoverable, safe-to-display paper execution blocker."""


def number(value, name, minimum=Decimal("0"), maximum=Decimal("100000000")):
    if not isinstance(value, (str, int, float)) or isinstance(value, bool):
        raise ValueError(f"Invalid {name}")
    try:
        result = Decimal(str(value))
    except Exception as exc:
        raise ValueError(f"Invalid {name}") from exc
    if not result.is_finite() or not minimum < result <= maximum:
        raise ValueError(f"Invalid {name}")
    return result


class PaperDesk:
    def __init__(self, workspace):
        self.owner = workspace
        self.store = workspace.events
        self.prefix = f"desk:{workspace.workspace}"
        self.account_id = f"local-sim:{workspace.workspace}"
        self.broker = PaperBroker(self.store, BrokerCapability(
            "local-simulator", True, False, True, True,
            frozenset({"equity", "etf"}), frozenset({"US"})))
        self.workflow = PaperTradingWorkflow(self.broker, ExecutionJournal(self.store))

    def settings(self):
        events = self.store.load(f"{self.prefix}:settings")
        return {"version": events[-1].stream_version if events else 0,
                **(events[-1].payload if events else {})}

    def configure(self, body):
        if not isinstance(body, dict) or set(body) != {"version", "capital", "tradeRisk", "portfolioRisk", "exposure", "feeBps"}:
            raise ValueError("Expected paper account and risk limits")
        self.version(body["version"])
        capital = number(body["capital"], "capital")
        trade = number(body["tradeRisk"], "trade risk", maximum=Decimal("100")) / 100
        portfolio = number(body["portfolioRisk"], "portfolio risk", maximum=Decimal("100")) / 100
        exposure = number(body["exposure"], "exposure", maximum=Decimal("100")) / 100
        fee = number(body["feeBps"], "fee", minimum=Decimal("-0.000001"), maximum=Decimal("1000")) / 10000
        if trade > portfolio:
            raise DeskBlocked("Risk per trade cannot exceed the portfolio risk limit.")
        RiskPolicy(trade, portfolio, exposure, estimated_fee_rate=fee)
        current = self.settings()
        if current.get("capital") and Decimal(current["capital"]) != capital and self.proposals():
            raise DeskBlocked("Initial capital cannot change after a proposal. Use a new workspace.")
        self.store.append(f"{self.prefix}:settings", "PAPER_LIMITS_SAVED",
                          {"capital": str(capital), "tradeRisk": str(trade * 100),
                           "portfolioRisk": str(portfolio * 100), "exposure": str(exposure * 100),
                           "feeBps": str(fee * 10000), "actor": self.owner.actor.user_id},
                          secrets.token_hex(16), expected_version=body["version"])

    @staticmethod
    def version(value):
        if type(value) is not int or value < 0:
            raise ValueError("Invalid version")

    def policy(self):
        settings = self.settings()
        if not settings["version"]:
            raise DeskBlocked("Set up the paper account and risk limits first.")
        return RiskPolicy(Decimal(settings["tradeRisk"]) / 100,
                          Decimal(settings["portfolioRisk"]) / 100,
                          Decimal(settings["exposure"]) / 100,
                          max_data_age_seconds=300,
                          estimated_fee_rate=Decimal(settings["feeBps"]) / 10000)

    def quotes(self):
        result = {}
        for event in self.store.load(f"{self.prefix}:quotes"):
            result[event.payload["symbol"]] = event.payload
        return result

    def observe(self, body):
        if not isinstance(body, dict) or set(body) != {"symbol", "price", "effectiveAt"}:
            raise ValueError("Expected symbol, price and source timestamp")
        symbol = body["symbol"]
        if not isinstance(symbol, str) or not re.fullmatch(r"[A-Z][A-Z0-9.\-]{0,14}", symbol):
            raise ValueError("Invalid US symbol")
        price = number(body["price"], "price")
        effective = datetime.fromisoformat(body["effectiveAt"])
        now = datetime.now(timezone.utc)
        if effective.tzinfo is None or not 0 <= (now - effective).total_seconds() <= 300:
            raise DeskBlocked("The observation timestamp must be within the last five minutes.")
        previous = self.quotes().get(symbol)
        if previous and effective < datetime.fromisoformat(previous["effectiveAt"]):
            raise DeskBlocked("An older observation cannot replace newer evidence.")
        ident = secrets.token_hex(16)
        payload = {"id": ident, "symbol": symbol, "price": str(price), "provider": "manual",
                   "effectiveAt": effective.isoformat(), "observedAt": now.isoformat()}
        self.store.append(f"{self.prefix}:quotes", "MANUAL_OBSERVATION_RECORDED", payload, ident)

    def observation(self, symbol):
        q = self.quotes().get(symbol)
        if not q:
            raise DeskBlocked(f"Add a timestamped observation for {symbol} first.")
        return MarketDataObservation(q["id"], q["provider"], symbol, Decimal(q["price"]),
                                     datetime.fromisoformat(q["effectiveAt"]), datetime.fromisoformat(q["observedAt"]))

    def proposals(self):
        return [e.payload for e in self.store.load(f"{self.prefix}:proposals")]

    def orders(self):
        result = []
        for proposal in self.proposals():
            events = self.store.load(proposal["intentId"])
            if events:
                result.append((proposal, self.broker.state(proposal["intentId"]), events[0].payload))
        return sorted(result, key=lambda item: self.store.load(item[0]["intentId"])[0].sequence)

    def account(self, now, require_fresh=True):
        settings = self.settings()
        for suffix in ("settings", "quotes", "proposals", "fees"):
            if not self.store.verify_stream(f"{self.prefix}:{suffix}"):
                raise DeskBlocked("Paper ledger audit failed. Restore a verified backup before continuing.")
        if not settings["version"]:
            raise DeskBlocked("Set up the paper account and risk limits first.")
        for p in self.proposals():
            if not self.store.verify_stream(p["intentId"]):
                raise DeskBlocked("Paper order audit failed. Restore a verified backup before continuing.")
        cash = Decimal(settings["capital"])
        positions = {}
        lots = {}
        reserves = Decimal("0")
        reserved_risk = Decimal("0")
        fees = Decimal("0")
        fee_rates = {e.payload["intentId"]: Decimal(e.payload["feeRate"])
                     for e in self.store.load(f"{self.prefix}:fees")}
        for proposal, order, payload in self.orders():
            if order.status == OrderStatus.UNKNOWN:
                raise DeskBlocked("An order has unknown status. Reconcile it before new submissions.")
            if order.filled_quantity:
                signed = order.filled_quantity if payload["side"] == "buy" else -order.filled_quantity
                positions[payload["symbol"]] = positions.get(payload["symbol"], Decimal("0")) + signed
                cash -= signed * order.average_fill_price
                symbol_lots = lots.setdefault(payload["symbol"], [])
                if signed > 0:
                    symbol_lots.append([signed, order.average_fill_price, Decimal(payload["management"]["stop_price"])])
                else:
                    remaining = -signed
                    for lot in symbol_lots:
                        used = min(lot[0], remaining)
                        lot[0] -= used
                        remaining -= used
                    if remaining > 0:
                        raise DeskBlocked("Paper positions do not reconcile. Restore a verified backup.")
                fee = order.filled_quantity * order.average_fill_price * fee_rates.get(order.intent_id, Decimal("0"))
                cash -= fee
                fees += fee
            if not order.terminal:
                reserves += order.remaining_quantity * Decimal(payload["reference_price"])
                reserved_risk += Decimal(payload["risk"]["planned_loss"])
        exposure = Decimal("0")
        open_risk = reserved_risk
        for symbol, quantity in positions.items():
            if quantity <= 0:
                continue
            observation = self.observation(symbol)
            if require_fresh and not 0 <= observation.age_at(now) <= 300:
                raise DeskBlocked(f"The observation for open position {symbol} is stale.")
            exposure += quantity * observation.price
        # FIFO exits release risk while preserving each remaining entry's stop contract.
        for symbol_lots in lots.values():
            for quantity, price, stop in symbol_lots:
                open_risk += max(Decimal("0"), price - stop) * quantity
        if cash < 0 or cash + exposure <= 0:
            raise DeskBlocked("Paper account reconciliation failed.")
        snapshot = AccountSnapshot(self.account_id, max(Decimal("0"), cash - reserves), cash + exposure,
                                   exposure + reserves, open_risk, now)
        return snapshot, positions, fees

    def assess(self, strategy_id, symbol, quantity, stop, side=OrderSide.BUY, ident=None, now=None):
        observation = self.observation(symbol)
        now = now or datetime.now(timezone.utc)
        account, positions, _ = self.account(now)
        quantity = number(quantity, "quantity")
        stop = number(stop, "stop price")
        if side == OrderSide.SELL and quantity > positions.get(observation.symbol, Decimal("0")):
            raise DeskBlocked("Sell quantity exceeds the available paper position.")
        if not 0 <= observation.age_at(now) <= 300:
            raise DeskBlocked("The price observation is stale.")
        ident = ident or secrets.token_hex(16)
        config = self.owner.configs.latest(self.owner.workspace)
        strategy = strategy_id
        intent = OrderIntent(f"{self.prefix}:order:{ident}", self.owner.workspace, self.account_id,
                             f"{strategy}:1", observation.symbol, "equity", "US", side,
                             quantity, observation.price, observation.observation_id,
                             PositionManagementContract(stop), config.version, config.mode,
                             f"{self.prefix}:submit:{ident}", now)
        policy = self.policy()
        # Reserve fees in cash sizing; the shared risk service still owns authorization.
        buffered = AccountSnapshot(account.account_id, account.cash / (1 + policy.estimated_fee_rate),
                                   account.equity, account.gross_exposure, account.open_risk, now)
        risk = evaluate_order(intent, observation, buffered, policy, self.settings()["version"], now)
        if not risk.allowed:
            raise DeskBlocked(risk.reason)
        return intent, risk

    def prepare(self, body, *, research=None):
        if not isinstance(body, dict) or set(body) - {"side"} != {"strategyId", "symbol", "quantity", "stopPrice", "summary", "settingsVersion", "libraryVersion"}:
            raise ValueError("Expected a complete paper proposal")
        self.version(body["settingsVersion"])
        self.version(body["libraryVersion"])
        settings = self.settings()
        library = self.owner.library()
        if body["settingsVersion"] != settings["version"] or body["libraryVersion"] != library["version"]:
            raise StreamVersionConflict("Refresh account limits and strategy choices")
        if body["strategyId"] not in library["selected"]:
            raise DeskBlocked("Select this strategy before proposing a trade.")
        if not isinstance(body["summary"], str) or not 1 <= len(body["summary"].strip()) <= 2000:
            raise ValueError("A research summary is required")
        ident = secrets.token_hex(16)
        side = OrderSide(body.get("side", "buy"))
        intent, risk = self.assess(body["strategyId"], body["symbol"], body["quantity"], body["stopPrice"], side, ident)
        observation = self.observation(body["symbol"])
        quantity, stop = intent.requested_quantity, intent.management.stop_price
        config = self.owner.configs.latest(self.owner.workspace)
        strategy, now = body["strategyId"], intent.created_at
        self.owner.request_review(ident, strategy, body["summary"].strip(), now + timedelta(minutes=10))
        payload = {"id": ident, "intentId": intent.intent_id, "strategyId": strategy,
                   "symbol": observation.symbol, "side": side.value, "quantity": str(risk.approved_quantity),
                   "requestedQuantity": str(quantity), "stopPrice": str(stop),
                   "referencePrice": str(observation.price), "plannedLoss": str(risk.planned_loss),
                   "createdAt": now.isoformat(), "settingsVersion": settings["version"],
                   "configVersion": config.version, "libraryVersion": library["version"],
                   "feeRate": str(self.policy().estimated_fee_rate), "summary": body["summary"].strip()}
        if research is not None:
            payload.update(research)
        self.store.append(f"{self.prefix}:proposals", "PAPER_PROPOSAL_CREATED", payload, f"proposal:{ident}")

    def execute(self, body):
        if not isinstance(body, dict) or set(body) != {"id"} or not isinstance(body["id"], str):
            raise ValueError("Expected proposal identity")
        proposal = next((p for p in self.proposals() if p["id"] == body["id"]), None)
        if not proposal:
            raise DeskBlocked("This paper proposal does not exist in the workspace.")
        # Replayed submissions return their durable state even after evidence expires.
        if self.store.load(proposal["intentId"]):
            return
        reviews = self.owner.reviews()
        review = next((r for r in reviews["items"] if r["id"] == proposal["id"]), None)
        now = datetime.now(timezone.utc)
        config = self.owner.configs.latest(self.owner.workspace)
        if not review or review["status"] != "approved":
            raise DeskBlocked("Research approval is required before paper submission.")
        if datetime.fromisoformat(review["expiresAt"]) <= now:
            raise DeskBlocked("Research expired. Create a new proposal.")
        if (proposal["settingsVersion"] != self.settings()["version"] or proposal["configVersion"] != config.version
                or proposal["libraryVersion"] != self.owner.library()["version"]):
            raise DeskBlocked("Configuration changed. Create and approve a new proposal.")
        if proposal.get("researchRunId"):
            from .paper_research import PaperResearch
            if (proposal["agentVersion"] != self.owner.agent_choices()["version"]
                    or proposal["historyVersion"] != PaperResearch(self.owner).snapshot()["version"]):
                raise DeskBlocked("Research inputs or agent choices changed. Run new research and approve a new proposal.")
        if proposal.get("researchRunId"):
            from .local_llm import LocalLLM
            required = {a for a, mode in self.owner.agent_choices()["agents"].items() if mode == "llm"}
            if required:
                run_event = self.store.find(f"research-run:{self.owner.workspace}:{proposal['researchRunId']}")
                if not run_event or required - LocalLLM(self.owner).completed_agents(run_event.payload):
                    raise DeskBlocked("AI connection or explanations changed. Refresh research before simulation.")
        observation = self.observation(proposal["symbol"])
        reference = Decimal(proposal["referencePrice"])
        if abs(observation.price - reference) / reference > Decimal("0.02"):
            raise DeskBlocked("Price moved more than 2 percent. Create a new proposal.")
        account, positions, _ = self.account(now)
        if proposal.get("side", "buy") == "sell" and Decimal(proposal["quantity"]) > positions.get(proposal["symbol"], Decimal("0")):
            raise DeskBlocked("The available paper position changed. Create a new exit proposal.")
        if not 0 <= observation.age_at(now) <= 300:
            raise DeskBlocked("The price observation is stale.")
        policy = self.policy()
        buffered = AccountSnapshot(account.account_id, account.cash / (1 + policy.estimated_fee_rate),
                                   account.equity, account.gross_exposure, account.open_risk, now)
        intent = OrderIntent(proposal["intentId"], self.owner.workspace, self.account_id,
                             f"{proposal['strategyId']}:1", proposal["symbol"], "equity", "US", OrderSide(proposal.get("side", "buy")),
                             Decimal(proposal["quantity"]), observation.price, observation.observation_id,
                             PositionManagementContract(Decimal(proposal["stopPrice"])), config.version, config.mode,
                             f"{self.prefix}:submit:{proposal['id']}", now)
        strategy = StrategyVersion(proposal["strategyId"], 1,
                                  hashlib.sha256(json.dumps(proposal, sort_keys=True).encode()).hexdigest(),
                                  {"stop_price": proposal["stopPrice"]}, now)
        result = self.workflow.run(config, strategy, intent, observation,
                                   ResearchAssessment(proposal["id"], proposal["symbol"], True,
                                                      proposal["summary"], proposal.get("researchSource", "manual"), datetime.fromisoformat(proposal["createdAt"])),
                                   buffered, policy, self.settings()["version"],
                                   HumanApproval(proposal["id"], True, review["actor"], now), now)
        if result.outcome != "SUBMITTED":
            raise DeskBlocked(result.reason)
        # This fill is a local simulation at the supplied observation price, never a broker fill.
        self.store.append(f"{self.prefix}:fees", "PAPER_FEE_ASSUMPTION",
                          {"intentId": intent.intent_id, "feeRate": proposal["feeRate"]}, f"fee:{proposal['id']}")
        ExecutionJournal(self.store).record(
            JournalEvent(
                f"{self.prefix}:journal:fee:{proposal['id']}", self.owner.workspace,
                "fee", "local-simulator", config.version, (intent.intent_id,),
                {"fee": str(result.order.approved_quantity * observation.price * policy.estimated_fee_rate),
                 "simulation": True}, now), f"{self.prefix}:journal:fee:{proposal['id']}")
        self.workflow.record_fill(intent, result.order.approved_quantity, observation.price,
                                  f"{self.prefix}:fill:{proposal['id']}", now)

    def snapshot(self):
        settings = self.settings()
        account = None
        blocker = ""
        try:
            data, positions, fees = self.account(datetime.now(timezone.utc))
            account = {"cash": str(data.cash), "equity": str(data.equity), "exposure": str(data.gross_exposure),
                       "openRisk": str(data.open_risk), "fees": str(fees),
                       "positions": [{"symbol": k, "quantity": str(v)} for k, v in positions.items() if v]}
        except DeskBlocked as exc:
            blocker = str(exc)
        proposals = []
        for p in reversed(self.proposals()[-100:]):
            order = self.broker.state(p["intentId"]) if self.store.load(p["intentId"]) else None
            proposals.append({**p, "orderStatus": order.status.value if order else None,
                              "filledQuantity": str(order.filled_quantity) if order else None,
                              "fillPrice": str(order.average_fill_price) if order and order.average_fill_price else None})
        return {"settings": settings, "account": account, "blocker": blocker,
                "quotes": list(self.quotes().values()), "proposals": proposals,
                "execution": "local_simulator", "market": "US equities", "manualEvidence": True}
