"""End-to-end tests for the first backend-only five-agent paper workflow."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from gekko2.event_store import SQLiteEventStore
from gekko2.journal import ExecutionJournal
from gekko2.models import (
    AccountSnapshot,
    BrokerCapability,
    MarketDataObservation,
    OrderIntent,
    OrderSide,
    OrderStatus,
    PositionManagementContract,
    RiskPolicy,
    RuntimeMode,
    StrategyVersion,
    WorkspaceConfig,
)
from gekko2.paper_broker import PaperBroker
from gekko2.paper_workflow import (
    HumanApproval,
    PaperTradingWorkflow,
    ResearchAssessment,
)


NOW = datetime(2026, 9, 28, 4, 0, tzinfo=timezone.utc)


def build(tmp_path, human_approval: bool = True):
    store = SQLiteEventStore(tmp_path / "workflow.db")
    capability = BrokerCapability(
        broker_id="local-paper",
        paper_orders=True,
        live_orders=False,
        partial_fills=True,
        fractional_quantities=True,
        supported_asset_classes=frozenset({"equity"}),
        supported_regions=frozenset({"US"}),
    )
    workflow = PaperTradingWorkflow(
        PaperBroker(store, capability),
        ExecutionJournal(store),
    )
    config = WorkspaceConfig(
        workspace_id="workspace-1",
        version=1,
        mode=RuntimeMode.LOCAL_PAPER,
        human_approval_required=human_approval,
        provider_priority=("manual",),
        created_at=NOW,
    )
    strategy = StrategyVersion(
        strategy_id="trend",
        version=1,
        rules_hash="sha256:trend-v1",
        parameters={"stop_percent": 5, "target_percent": 10},
        created_at=NOW,
    )
    observation = MarketDataObservation(
        observation_id="obs-1",
        provider_id="manual",
        symbol="AAPL",
        price=Decimal("100"),
        effective_at=NOW,
        observed_at=NOW,
    )
    research = ResearchAssessment(
        assessment_id="research-1",
        symbol="AAPL",
        eligible=True,
        summary="No active evidence veto in the supplied review.",
        source="manual",
        assessed_at=NOW,
    )
    account = AccountSnapshot(
        account_id="paper-us",
        cash=Decimal("10000"),
        equity=Decimal("10000"),
        gross_exposure=Decimal("1000"),
        open_risk=Decimal("100"),
        observed_at=NOW,
    )
    policy = RiskPolicy(
        max_risk_per_trade=Decimal("0.01"),
        max_portfolio_risk=Decimal("0.05"),
        max_gross_exposure=Decimal("1.2"),
        estimated_fee_rate=Decimal("0.001"),
    )
    intent = OrderIntent(
        intent_id="intent-1",
        workspace_id=config.workspace_id,
        account_id=account.account_id,
        strategy_version_id="trend:1",
        symbol="AAPL",
        asset_class="equity",
        region="US",
        side=OrderSide.BUY,
        requested_quantity=Decimal("50"),
        reference_price=Decimal("100"),
        observation_id=observation.observation_id,
        management=PositionManagementContract(
            stop_price=Decimal("95"),
            take_profit_price=Decimal("110"),
            max_holding_sessions=10,
        ),
        config_version=config.version,
        mode=config.mode,
        idempotency_key="workflow-submit-1",
        created_at=NOW,
    )
    return workflow, config, strategy, intent, observation, research, account, policy


def approval(approved: bool = True) -> HumanApproval:
    return HumanApproval(
        approval_id="approval-1",
        approved=approved,
        approved_by="owner",
        decided_at=NOW,
        reason="reviewed",
    )


def run(parts, approval_value=None):
    workflow, config, strategy, intent, observation, research, account, policy = parts
    return workflow.run(
        config,
        strategy,
        intent,
        observation,
        research,
        account,
        policy,
        policy_version=1,
        approval=approval_value,
        now=NOW,
    )


def test_complete_five_agent_paper_workflow_and_fill(tmp_path):
    parts = build(tmp_path)
    result = run(parts, approval())
    workflow, _, _, intent, *_ = parts
    assert result.outcome == "SUBMITTED"
    assert result.order.status == OrderStatus.SUBMITTED

    completed = workflow.record_fill(
        intent,
        result.order.approved_quantity,
        Decimal("100.10"),
        "fill-1",
        NOW,
    )
    assert completed.status == OrderStatus.FILLED

    entries = workflow.journal.entries("workspace-1")
    kinds = [event.payload["kind"] for event in entries]
    sources = [event.payload["source"] for event in entries]
    assert kinds == [
        "strategy",
        "candidate",
        "research",
        "risk",
        "approval",
        "order",
        "fill",
    ]
    assert sources[:5] == [
        "python:octopus",
        "python:hawk",
        "manual:owl",
        "python:beaver",
        "manual:gekko",
    ]


def test_human_approval_gate_submits_only_after_approval(tmp_path):
    parts = build(tmp_path)
    pending = run(parts)
    assert pending.outcome == "PENDING_APPROVAL"
    assert pending.order is None
    assert parts[0].broker.store.load("intent-1") == []

    submitted = run(parts, approval())
    assert submitted.outcome == "SUBMITTED"
    assert submitted.order.status == OrderStatus.SUBMITTED


def test_workspace_can_use_policy_approval(tmp_path):
    parts = build(tmp_path, human_approval=False)
    result = run(parts)
    assert result.outcome == "SUBMITTED"
    approval_entries = [
        event for event in parts[0].journal.entries("workspace-1")
        if event.payload["kind"] == "approval"
    ]
    assert approval_entries[-1].payload["source"] == "policy:gekko"


def test_owl_veto_blocks_before_risk_or_order(tmp_path):
    parts = list(build(tmp_path))
    parts[5] = ResearchAssessment(
        assessment_id="research-veto",
        symbol="AAPL",
        eligible=False,
        summary="Unresolved earnings event.",
        source="manual",
        assessed_at=NOW,
    )
    result = run(tuple(parts), approval())
    assert result.outcome == "BLOCKED"
    assert result.risk is None
    assert parts[0].broker.store.load("intent-1") == []


def test_stale_research_fails_closed(tmp_path):
    parts = list(build(tmp_path))
    parts[5] = ResearchAssessment(
        assessment_id="research-old",
        symbol="AAPL",
        eligible=True,
        summary="Old assessment.",
        source="manual",
        assessed_at=NOW - timedelta(hours=25),
    )
    with pytest.raises(ValueError, match="stale"):
        run(tuple(parts), approval())


def test_complete_workflow_replay_does_not_duplicate_order_or_journal(tmp_path):
    parts = build(tmp_path)
    first = run(parts, approval())
    second = run(parts, approval())
    assert second.order.version == first.order.version
    assert len(parts[0].broker.store.load("intent-1")) == 1
    assert len(parts[0].journal.entries("workspace-1")) == 6
