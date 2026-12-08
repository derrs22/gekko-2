"""First complete decision-to-journal paper workflow for Gekko 2."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from .journal import ExecutionJournal
from .models import (
    AccountSnapshot,
    JournalEvent,
    MarketDataObservation,
    OrderIntent,
    OrderStatus,
    RiskDecision,
    RiskPolicy,
    StrategyVersion,
    WorkspaceConfig,
)
from .paper_broker import OrderState, PaperBroker
from .risk import evaluate_order


@dataclass(frozen=True)
class ResearchAssessment:
    assessment_id: str
    symbol: str
    eligible: bool
    summary: str
    source: str
    assessed_at: datetime

    def __post_init__(self) -> None:
        if not all(x.strip() for x in (
            self.assessment_id,
            self.symbol,
            self.summary,
            self.source,
        )):
            raise ValueError("complete research assessment is required")
        if self.assessed_at.tzinfo is None or self.assessed_at.utcoffset() is None:
            raise ValueError("assessed_at must include a timezone")


@dataclass(frozen=True)
class HumanApproval:
    approval_id: str
    approved: bool
    approved_by: str
    decided_at: datetime
    reason: str = ""

    def __post_init__(self) -> None:
        if not self.approval_id.strip() or not self.approved_by.strip():
            raise ValueError("approval identity is required")
        if self.decided_at.tzinfo is None or self.decided_at.utcoffset() is None:
            raise ValueError("decided_at must include a timezone")


@dataclass(frozen=True)
class WorkflowResult:
    outcome: str
    risk: RiskDecision | None
    order: OrderState | None
    reason: str


class PaperTradingWorkflow:
    """Coordinate Octopus, Hawk, Owl, Beaver and Gekko without an LLM."""

    def __init__(self, broker: PaperBroker, journal: ExecutionJournal) -> None:
        self.broker = broker
        self.journal = journal

    def run(
        self,
        config: WorkspaceConfig,
        strategy: StrategyVersion,
        intent: OrderIntent,
        observation: MarketDataObservation,
        research: ResearchAssessment,
        account: AccountSnapshot,
        policy: RiskPolicy,
        policy_version: int,
        approval: HumanApproval | None = None,
        now: datetime | None = None,
    ) -> WorkflowResult:
        now = now or datetime.now(timezone.utc)
        self._validate_context(config, strategy, intent, observation, research, now)

        self._record(
            intent,
            "strategy",
            "python:octopus",
            (strategy.strategy_id, strategy.rules_hash),
            {
                "strategy_id": strategy.strategy_id,
                "strategy_version": strategy.version,
                "parameters": strategy.parameters,
            },
            f"{intent.idempotency_key}:journal:strategy",
            now,
        )
        self._record(
            intent,
            "candidate",
            "python:hawk",
            (observation.observation_id, strategy.strategy_id),
            {
                "symbol": intent.symbol,
                "side": intent.side.value,
                "quantity": str(intent.requested_quantity),
                "reference_price": str(intent.reference_price),
                "provider": observation.provider_id,
                "effective_at": observation.effective_at.isoformat(),
            },
            f"{intent.idempotency_key}:journal:candidate",
            now,
        )
        self._record(
            intent,
            "research",
            "python:owl" if research.source == "python:owl" else "manual:owl",
            (research.assessment_id,),
            {
                "symbol": research.symbol,
                "eligible": research.eligible,
                "summary": research.summary,
                "research_source": research.source,
                "assessed_at": research.assessed_at.isoformat(),
            },
            f"{intent.idempotency_key}:journal:research",
            now,
        )
        if not research.eligible:
            self._record(
                intent,
                "outcome",
                "python:gekko",
                (research.assessment_id,),
                {"outcome": "blocked", "reason": "research veto"},
                f"{intent.idempotency_key}:journal:research-veto",
                now,
            )
            return WorkflowResult("BLOCKED", None, None, "research veto")

        risk = evaluate_order(intent, observation, account, policy, policy_version, now)
        self._record(
            intent,
            "risk",
            "python:beaver",
            (observation.observation_id,),
            {
                "allowed": risk.allowed,
                "approved_quantity": str(risk.approved_quantity),
                "planned_loss": str(risk.planned_loss),
                "resulting_gross_exposure": str(risk.resulting_gross_exposure),
                "reason": risk.reason,
                "policy_version": risk.policy_version,
            },
            f"{intent.idempotency_key}:journal:risk",
            now,
        )
        if not risk.allowed:
            self._record(
                intent,
                "outcome",
                "python:gekko",
                (observation.observation_id,),
                {"outcome": "blocked", "reason": risk.reason},
                f"{intent.idempotency_key}:journal:risk-block",
                now,
            )
            return WorkflowResult("BLOCKED", risk, None, risk.reason)

        if config.human_approval_required and approval is None:
            self._record(
                intent,
                "approval",
                "manual:gekko",
                (intent.intent_id,),
                {"status": "pending"},
                f"{intent.idempotency_key}:journal:approval-pending",
                now,
            )
            return WorkflowResult("PENDING_APPROVAL", risk, None, "human approval required")

        if approval is not None:
            if approval.decided_at > now:
                raise ValueError("approval cannot be future dated")
            self._record(
                intent,
                "approval",
                "manual:gekko",
                (approval.approval_id, intent.intent_id),
                {
                    "approved": approval.approved,
                    "approved_by": approval.approved_by,
                    "reason": approval.reason,
                    "decided_at": approval.decided_at.isoformat(),
                },
                f"{intent.idempotency_key}:journal:approval:{approval.approval_id}",
                approval.decided_at,
            )
            if not approval.approved:
                return WorkflowResult("REJECTED", risk, None, "human rejected proposal")
        elif not config.human_approval_required:
            self._record(
                intent,
                "approval",
                "policy:gekko",
                (intent.intent_id,),
                {"approved": True, "approved_by": "workspace-policy"},
                f"{intent.idempotency_key}:journal:auto-approval",
                now,
            )

        order = self.broker.submit(intent, risk)
        self._record(
            intent,
            "order",
            "python:gekko",
            (intent.intent_id,),
            {
                "status": order.status.value,
                "approved_quantity": str(order.approved_quantity),
                "order_version": order.version,
            },
            f"{intent.idempotency_key}:journal:submitted",
            now,
        )
        return WorkflowResult("SUBMITTED", risk, order, "paper order submitted")

    def record_fill(
        self,
        intent: OrderIntent,
        quantity: Decimal,
        price: Decimal,
        fill_id: str,
        occurred_at: datetime | None = None,
    ) -> OrderState:
        occurred_at = occurred_at or datetime.now(timezone.utc)
        order = self.broker.record_fill(intent.intent_id, quantity, price, fill_id)
        self._record(
            intent,
            "fill",
            "paper-broker:gekko",
            (intent.intent_id, fill_id),
            {
                "fill_quantity": str(quantity),
                "fill_price": str(price),
                "cumulative_quantity": str(order.filled_quantity),
                "status": order.status.value,
            },
            f"journal:{fill_id}",
            occurred_at,
        )
        return order

    def _validate_context(
        self,
        config: WorkspaceConfig,
        strategy: StrategyVersion,
        intent: OrderIntent,
        observation: MarketDataObservation,
        research: ResearchAssessment,
        now: datetime,
    ) -> None:
        if config.workspace_id != intent.workspace_id or config.version != intent.config_version:
            raise ValueError("intent is not bound to the supplied configuration version")
        expected_strategy = f"{strategy.strategy_id}:{strategy.version}"
        if intent.strategy_version_id != expected_strategy:
            raise ValueError("intent is not bound to the supplied strategy version")
        if observation.symbol != intent.symbol or research.symbol != intent.symbol:
            raise ValueError("workflow evidence symbols do not match")
        if research.assessed_at > now:
            raise ValueError("research cannot be future dated")
        if now - research.assessed_at > timedelta(hours=24):
            raise ValueError("research assessment is stale")
        if intent.mode != config.mode:
            raise ValueError("intent mode does not match workspace configuration")

    def _record(
        self,
        intent: OrderIntent,
        kind: str,
        source: str,
        references: tuple[str, ...],
        payload: dict,
        idempotency_key: str,
        occurred_at: datetime,
    ) -> None:
        self.journal.record(
            JournalEvent(
                event_id=idempotency_key,
                workspace_id=intent.workspace_id,
                kind=kind,
                source=source,
                config_version=intent.config_version,
                references=references,
                payload=payload,
                occurred_at=occurred_at,
            ),
            idempotency_key,
        )
