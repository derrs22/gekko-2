"""Reconciled fill totals remain authoritative across later fills and restarts."""
from decimal import Decimal

import pytest

from gekko2.event_store import SQLiteEventStore
from gekko2.models import BrokerCapability, OrderStatus
from gekko2.paper_broker import PaperBroker


@pytest.mark.parametrize("prior_quantity", ["0", "2"])
def test_reconciled_notional_survives_subsequent_fill_and_restart(tmp_path, prior_quantity):
    database = tmp_path / "orders.db"
    capability = BrokerCapability(
        "local-paper", True, False, True, True,
        frozenset({"equity"}), frozenset({"US"}),
    )
    store = SQLiteEventStore(database)
    # Seed the persisted submission to isolate recovery accounting from risk validation.
    store.append("order-1", "ORDER_SUBMITTED", {"approved_quantity": "10"}, "submit")
    broker = PaperBroker(store, capability)
    if Decimal(prior_quantity):
        broker.record_fill("order-1", Decimal(prior_quantity), Decimal("100"), "before")
    broker.mark_unknown("order-1", "fill response lost", "unknown")
    broker.reconcile(
        "order-1", OrderStatus.PARTIALLY_FILLED, "reconcile",
        filled_quantity=Decimal("4"), average_fill_price=Decimal("110"),
        broker_order_id="paper-1",
    )

    restarted = PaperBroker(SQLiteEventStore(database), capability)
    reconciled = restarted.state("order-1")
    assert reconciled.filled_quantity == Decimal("4")
    assert reconciled.average_fill_price == Decimal("110")
    later = restarted.record_fill("order-1", Decimal("1"), Decimal("120"), "after")
    assert later.filled_quantity == Decimal("5")
    assert later.remaining_quantity == Decimal("5")
    assert later.average_fill_price == Decimal("112")
    assert later.broker_order_id == "paper-1"
    assert PaperBroker(SQLiteEventStore(database), capability).state("order-1") == later
