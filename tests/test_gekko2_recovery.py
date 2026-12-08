"""Failure and recovery tests for the provider-neutral execution core."""
from datetime import datetime, timezone
from decimal import Decimal
import sqlite3

import pytest

from gekko2.config_store import SQLiteConfigStore
from gekko2.event_store import IdempotencyConflict, SQLiteEventStore
from gekko2.models import (
    AccountSnapshot,
    BrokerCapability,
    MarketDataObservation,
    OrderIntent,
    OrderSide,
    PositionManagementContract,
    RiskPolicy,
    RuntimeMode,
    SecretReference,
    WorkspaceConfig,
)
from gekko2.paper_broker import PaperBroker
from gekko2.risk import evaluate_order
from gekko2.secrets import EnvironmentSecretResolver


NOW = datetime(2026, 9, 28, tzinfo=timezone.utc)


def setup_order(database):
    store = SQLiteEventStore(database)
    broker = PaperBroker(
        store,
        BrokerCapability(
            broker_id="local-paper",
            paper_orders=True,
            live_orders=False,
            partial_fills=True,
            fractional_quantities=True,
            supported_asset_classes=frozenset({"equity"}),
            supported_regions=frozenset({"US"}),
        ),
    )
    observation = MarketDataObservation(
        "obs-1", "manual", "AAPL", Decimal("100"), NOW, NOW
    )
    account = AccountSnapshot(
        "paper-us",
        Decimal("10000"),
        Decimal("10000"),
        Decimal("0"),
        Decimal("0"),
        NOW,
    )
    order = OrderIntent(
        intent_id="intent-1",
        workspace_id="workspace-1",
        account_id="paper-us",
        strategy_version_id="trend:1",
        symbol="AAPL",
        asset_class="equity",
        region="US",
        side=OrderSide.BUY,
        requested_quantity=Decimal("10"),
        reference_price=Decimal("100"),
        observation_id="obs-1",
        management=PositionManagementContract(Decimal("95"), Decimal("110"), 10),
        config_version=1,
        mode=RuntimeMode.LOCAL_PAPER,
        idempotency_key="submit-1",
        created_at=NOW,
    )
    decision = evaluate_order(
        order,
        observation,
        account,
        RiskPolicy(
            Decimal("0.01"),
            Decimal("0.05"),
            Decimal("1"),
        ),
        1,
        NOW,
    )
    return broker, order, decision


def test_lost_submit_response_replays_without_second_order(tmp_path):
    broker, order, decision = setup_order(tmp_path / "events.db")
    first = broker.submit(order, decision)
    recovered = PaperBroker(
        SQLiteEventStore(tmp_path / "events.db"),
        broker.capability,
    ).submit(order, decision)
    assert recovered.version == first.version
    assert len(broker.store.load(order.intent_id)) == 1


def test_conflicting_fill_replay_is_rejected(tmp_path):
    broker, order, decision = setup_order(tmp_path / "events.db")
    broker.submit(order, decision)
    broker.record_fill(order.intent_id, Decimal("2"), Decimal("100"), "fill-1")
    with pytest.raises(IdempotencyConflict):
        broker.record_fill(order.intent_id, Decimal("3"), Decimal("100"), "fill-1")


def test_hash_chain_detects_audit_tampering(tmp_path):
    database = tmp_path / "events.db"
    broker, order, decision = setup_order(database)
    broker.submit(order, decision)
    broker.acknowledge(order.intent_id, "paper-1", "ack-1")
    assert broker.store.verify_stream(order.intent_id)

    with sqlite3.connect(database) as connection:
        connection.execute(
            "UPDATE events SET payload_json = ? WHERE idempotency_key = ?",
            ('{"broker_order_id":"changed"}', "ack-1"),
        )
    assert not broker.store.verify_stream(order.intent_id)


def test_backup_replays_order_state_in_a_new_database(tmp_path):
    source = tmp_path / "events.db"
    backup = tmp_path / "backup" / "events.db"
    broker, order, decision = setup_order(source)
    broker.submit(order, decision)
    broker.acknowledge(order.intent_id, "paper-1", "ack-1")
    broker.record_fill(order.intent_id, Decimal("2"), Decimal("100"), "fill-1")
    broker.store.backup_to(backup)

    restored = PaperBroker(SQLiteEventStore(backup), broker.capability)
    state = restored.state(order.intent_id)
    assert state.filled_quantity == Decimal("2")
    assert state.broker_order_id == "paper-1"
    assert restored.store.verify_stream(order.intent_id)


def test_missing_credentials_fail_without_exposing_a_value(monkeypatch):
    monkeypatch.delenv("ALPACA_API_KEY", raising=False)
    resolver = EnvironmentSecretResolver()
    with pytest.raises(KeyError, match="alpaca"):
        resolver.resolve(SecretReference("alpaca", "ALPACA_API_KEY"))


def test_configuration_survives_store_restart(tmp_path):
    database = tmp_path / "config.db"
    original = WorkspaceConfig(
        workspace_id="workspace-1",
        version=1,
        provider_priority=("manual",),
        created_at=NOW,
    )
    SQLiteConfigStore(database).save(original)
    assert SQLiteConfigStore(database).latest("workspace-1") == original
