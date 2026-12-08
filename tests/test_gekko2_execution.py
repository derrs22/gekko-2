"""Execution-foundation tests for deterministic risk and restart-safe paper orders."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from gekko2.event_store import (
    IdempotencyConflict,
    SQLiteEventStore,
    StreamVersionConflict,
)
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
)
from gekko2.paper_broker import InvalidOrderTransition, PaperBroker
from gekko2.risk import evaluate_order


NOW = datetime(2026, 9, 28, 4, 0, tzinfo=timezone.utc)


def observation(age_seconds: int = 0) -> MarketDataObservation:
    return MarketDataObservation(
        observation_id="obs-1",
        provider_id="fixture",
        symbol="AAPL",
        price=Decimal("100"),
        effective_at=NOW - timedelta(seconds=age_seconds),
        observed_at=NOW,
    )


def account(age_seconds: int = 0) -> AccountSnapshot:
    return AccountSnapshot(
        account_id="paper-us",
        cash=Decimal("10000"),
        equity=Decimal("10000"),
        gross_exposure=Decimal("1000"),
        open_risk=Decimal("100"),
        observed_at=NOW - timedelta(seconds=age_seconds),
    )


def policy() -> RiskPolicy:
    return RiskPolicy(
        max_risk_per_trade=Decimal("0.01"),
        max_portfolio_risk=Decimal("0.05"),
        max_gross_exposure=Decimal("1.2"),
        estimated_fee_rate=Decimal("0.001"),
    )


def intent(
    *,
    intent_id: str = "intent-1",
    idempotency_key: str = "submit-1",
    mode: RuntimeMode = RuntimeMode.LOCAL_PAPER,
    side: OrderSide = OrderSide.BUY,
) -> OrderIntent:
    return OrderIntent(
        intent_id=intent_id,
        workspace_id="workspace-1",
        account_id="paper-us",
        strategy_version_id="trend:1",
        symbol="AAPL",
        asset_class="equity",
        region="US",
        side=side,
        requested_quantity=Decimal("50"),
        reference_price=Decimal("100"),
        observation_id="obs-1",
        management=PositionManagementContract(
            stop_price=Decimal("95"),
            take_profit_price=Decimal("110"),
            max_holding_sessions=10,
        ),
        config_version=1,
        mode=mode,
        idempotency_key=idempotency_key,
        created_at=NOW,
    )


def capability(fractional: bool = True) -> BrokerCapability:
    return BrokerCapability(
        broker_id="local-paper",
        paper_orders=True,
        live_orders=False,
        partial_fills=True,
        fractional_quantities=fractional,
        supported_asset_classes=frozenset({"equity"}),
        supported_regions=frozenset({"US"}),
    )


def decision(order: OrderIntent | None = None):
    order = order or intent()
    return evaluate_order(order, observation(), account(), policy(), 1, NOW)


def test_risk_caps_quantity_and_records_planned_loss():
    result = decision()
    assert result.allowed
    assert result.approved_quantity == Decimal("19.6078")
    assert result.planned_loss == Decimal("99.9998")
    assert result.resulting_gross_exposure == Decimal("2960.7800")


def test_risk_increasing_entry_fails_closed_on_stale_evidence():
    stale_data = evaluate_order(intent(), observation(901), account(), policy(), 1, NOW)
    stale_account = evaluate_order(intent(), observation(), account(301), policy(), 1, NOW)
    assert not stale_data.allowed
    assert stale_data.reason == "market observation is stale"
    assert not stale_account.allowed
    assert stale_account.reason == "account snapshot is stale"


def test_risk_reducing_exit_is_not_blocked_by_stale_market_data():
    result = evaluate_order(
        intent(side=OrderSide.SELL),
        observation(3600),
        account(),
        policy(),
        1,
        NOW,
    )
    assert result.allowed
    assert result.approved_quantity == Decimal("50")
    assert result.planned_loss == 0


def test_event_store_replays_identical_input_and_rejects_conflicts(tmp_path):
    store = SQLiteEventStore(tmp_path / "events.db")
    first = store.append("order-1", "ORDER_SUBMITTED", {"q": "1"}, "key-1", 0, NOW)
    replay = store.append("order-1", "ORDER_SUBMITTED", {"q": "1"}, "key-1", 0, NOW)
    assert replay.replayed
    assert replay.sequence == first.sequence
    with pytest.raises(IdempotencyConflict):
        store.append("order-1", "ORDER_SUBMITTED", {"q": "2"}, "key-1")
    with pytest.raises(StreamVersionConflict):
        store.append("order-1", "ORDER_ACKNOWLEDGED", {}, "key-2", 0)


def test_paper_order_survives_restart_and_partial_fills_are_idempotent(tmp_path):
    database = tmp_path / "events.db"
    broker = PaperBroker(SQLiteEventStore(database), capability())
    order = intent()
    approved = decision(order)
    submitted = broker.submit(order, approved)
    assert submitted.status == OrderStatus.SUBMITTED

    broker.acknowledge(order.intent_id, "paper-123", "ack-1")
    partial = broker.record_fill(
        order.intent_id,
        Decimal("5"),
        Decimal("100.10"),
        "fill-1",
    )
    assert partial.status == OrderStatus.PARTIALLY_FILLED
    assert partial.filled_quantity == Decimal("5")

    replay = broker.record_fill(
        order.intent_id,
        Decimal("5"),
        Decimal("100.10"),
        "fill-1",
    )
    assert replay.version == partial.version

    restarted = PaperBroker(SQLiteEventStore(database), capability())
    recovered = restarted.state(order.intent_id)
    assert recovered.status == OrderStatus.PARTIALLY_FILLED
    assert recovered.broker_order_id == "paper-123"
    assert recovered.remaining_quantity == approved.approved_quantity - Decimal("5")

    completed = restarted.record_fill(
        order.intent_id,
        recovered.remaining_quantity,
        Decimal("100.20"),
        "fill-2",
    )
    assert completed.status == OrderStatus.FILLED
    assert completed.filled_quantity == approved.approved_quantity
    with pytest.raises(InvalidOrderTransition):
        restarted.cancel(order.intent_id, "too late", "cancel-1")


def test_unknown_order_blocks_actions_until_reconciled(tmp_path):
    broker = PaperBroker(SQLiteEventStore(tmp_path / "events.db"), capability())
    order = intent()
    approved = decision(order)
    broker.submit(order, approved)
    broker.acknowledge(order.intent_id, "paper-123", "ack-1")
    unknown = broker.mark_unknown(order.intent_id, "submit response lost", "unknown-1")
    assert unknown.status == OrderStatus.UNKNOWN
    assert broker.recovery_required() == [order.intent_id]

    with pytest.raises(InvalidOrderTransition):
        broker.record_fill(order.intent_id, Decimal("1"), Decimal("100"), "fill-1")

    reconciled = broker.reconcile(
        order.intent_id,
        OrderStatus.ACKNOWLEDGED,
        "reconcile-1",
        broker_order_id="paper-123",
    )
    assert reconciled.status == OrderStatus.ACKNOWLEDGED
    assert broker.recovery_required() == []
    assert broker.record_fill(
        order.intent_id,
        approved.approved_quantity,
        Decimal("100"),
        "fill-2",
    ).status == OrderStatus.FILLED


def test_paper_broker_rejects_live_mode(tmp_path):
    broker = PaperBroker(SQLiteEventStore(tmp_path / "events.db"), capability())
    live = intent(mode=RuntimeMode.LIVE)
    with pytest.raises(ValueError, match="live"):
        broker.submit(live, decision(live))


def test_capability_checks_happen_before_submission(tmp_path):
    broker = PaperBroker(SQLiteEventStore(tmp_path / "events.db"), capability(fractional=False))
    with pytest.raises(ValueError, match="fractional"):
        broker.submit(intent(), decision())
    assert broker.store.load("intent-1") == []

