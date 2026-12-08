"""Paper broker state machine backed by the append-only event store."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from .event_store import IdempotencyConflict, SQLiteEventStore, StoredEvent
from .models import (
    BrokerCapability,
    OrderIntent,
    OrderStatus,
    RiskDecision,
    RuntimeMode,
    TERMINAL_ORDER_STATUSES,
)


class InvalidOrderTransition(ValueError):
    pass


@dataclass(frozen=True)
class OrderState:
    intent_id: str
    status: OrderStatus
    approved_quantity: Decimal
    filled_quantity: Decimal
    average_fill_price: Decimal | None
    broker_order_id: str | None
    version: int

    @property
    def remaining_quantity(self) -> Decimal:
        return self.approved_quantity - self.filled_quantity

    @property
    def terminal(self) -> bool:
        return self.status in TERMINAL_ORDER_STATUSES


class PaperBroker:
    def __init__(self, store: SQLiteEventStore, capability: BrokerCapability) -> None:
        if not capability.paper_orders:
            raise ValueError("paper broker capability is required")
        self.store = store
        self.capability = capability

    def submit(self, intent: OrderIntent, decision: RiskDecision) -> OrderState:
        if intent.mode == RuntimeMode.LIVE:
            raise ValueError("PaperBroker cannot submit live orders")
        if not self.capability.supports_mode(intent.mode):
            raise ValueError("broker does not support requested mode")
        if intent.asset_class not in self.capability.supported_asset_classes:
            raise ValueError("broker does not support asset class")
        if intent.region not in self.capability.supported_regions:
            raise ValueError("broker does not support region")
        if not decision.allowed or decision.approved_quantity <= 0:
            raise ValueError("risk decision did not authorize an order")
        if (
            not self.capability.fractional_quantities
            and decision.approved_quantity != decision.approved_quantity.to_integral_value()
        ):
            raise ValueError("broker does not support fractional quantities")

        payload = {
            "intent_id": intent.intent_id,
            "workspace_id": intent.workspace_id,
            "account_id": intent.account_id,
            "strategy_version_id": intent.strategy_version_id,
            "symbol": intent.symbol,
            "asset_class": intent.asset_class,
            "region": intent.region,
            "side": intent.side.value,
            "approved_quantity": str(decision.approved_quantity),
            "reference_price": str(intent.reference_price),
            "observation_id": intent.observation_id,
            "config_version": intent.config_version,
            "mode": intent.mode.value,
            "management": {
                "stop_price": str(intent.management.stop_price),
                "take_profit_price": (
                    None
                    if intent.management.take_profit_price is None
                    else str(intent.management.take_profit_price)
                ),
                "max_holding_sessions": intent.management.max_holding_sessions,
            },
            "risk": {
                "planned_loss": str(decision.planned_loss),
                "resulting_gross_exposure": str(decision.resulting_gross_exposure),
                "policy_version": decision.policy_version,
                "reason": decision.reason,
            },
        }
        self.store.append(
            stream_id=intent.intent_id,
            event_type="ORDER_SUBMITTED",
            payload=payload,
            idempotency_key=intent.idempotency_key,
            expected_version=0,
            occurred_at=intent.created_at,
        )
        return self.state(intent.intent_id)

    def acknowledge(
        self,
        intent_id: str,
        broker_order_id: str,
        idempotency_key: str,
    ) -> OrderState:
        existing = self._replay(idempotency_key, "ORDER_ACKNOWLEDGED")
        if existing is not None:
            if existing.payload.get("broker_order_id") != broker_order_id:
                raise IdempotencyConflict("acknowledgement key conflicts with broker order")
            return self.state(intent_id)
        current = self.state(intent_id)
        if current.status not in (OrderStatus.SUBMITTED, OrderStatus.ACKNOWLEDGED):
            raise InvalidOrderTransition(f"cannot acknowledge {current.status}")
        if not broker_order_id.strip():
            raise ValueError("broker_order_id is required")
        self.store.append(
            intent_id,
            "ORDER_ACKNOWLEDGED",
            {"broker_order_id": broker_order_id},
            idempotency_key,
            expected_version=current.version,
        )
        return self.state(intent_id)

    def record_fill(
        self,
        intent_id: str,
        quantity: Decimal,
        price: Decimal,
        idempotency_key: str,
    ) -> OrderState:
        existing = self.store.find(idempotency_key)
        if existing is not None:
            if existing.event_type not in ("ORDER_PARTIALLY_FILLED", "ORDER_FILLED"):
                raise IdempotencyConflict("fill key is already used by another event")
            if (
                Decimal(existing.payload["fill_quantity"]) != quantity
                or Decimal(existing.payload["fill_price"]) != price
            ):
                raise IdempotencyConflict("fill key conflicts with existing fill")
            return self.state(intent_id)

        if quantity <= 0 or price <= 0 or not quantity.is_finite() or not price.is_finite():
            raise ValueError("fill quantity and price must be positive and finite")
        current = self.state(intent_id)
        if current.status not in (
            OrderStatus.SUBMITTED,
            OrderStatus.ACKNOWLEDGED,
            OrderStatus.PARTIALLY_FILLED,
        ):
            raise InvalidOrderTransition(f"cannot fill {current.status}")
        if quantity > current.remaining_quantity:
            raise ValueError("fill exceeds remaining quantity")
        cumulative = current.filled_quantity + quantity
        event_type = (
            "ORDER_FILLED"
            if cumulative == current.approved_quantity
            else "ORDER_PARTIALLY_FILLED"
        )
        self.store.append(
            intent_id,
            event_type,
            {
                "fill_quantity": str(quantity),
                "fill_price": str(price),
                "cumulative_quantity": str(cumulative),
            },
            idempotency_key,
            expected_version=current.version,
        )
        return self.state(intent_id)

    def cancel(self, intent_id: str, reason: str, idempotency_key: str) -> OrderState:
        return self._terminal(intent_id, OrderStatus.CANCELLED, reason, idempotency_key)

    def reject(self, intent_id: str, reason: str, idempotency_key: str) -> OrderState:
        return self._terminal(intent_id, OrderStatus.REJECTED, reason, idempotency_key)

    def expire(self, intent_id: str, reason: str, idempotency_key: str) -> OrderState:
        return self._terminal(intent_id, OrderStatus.EXPIRED, reason, idempotency_key)

    def mark_unknown(self, intent_id: str, reason: str, idempotency_key: str) -> OrderState:
        existing = self._replay(idempotency_key, "ORDER_UNKNOWN")
        if existing is not None:
            return self.state(intent_id)
        current = self.state(intent_id)
        if current.terminal or current.status == OrderStatus.UNKNOWN:
            raise InvalidOrderTransition(f"cannot mark {current.status} unknown")
        if not reason.strip():
            raise ValueError("unknown-state reason is required")
        self.store.append(
            intent_id,
            "ORDER_UNKNOWN",
            {"reason": reason},
            idempotency_key,
            expected_version=current.version,
        )
        return self.state(intent_id)

    def reconcile(
        self,
        intent_id: str,
        resolved_status: OrderStatus,
        idempotency_key: str,
        filled_quantity: Decimal = Decimal("0"),
        average_fill_price: Decimal | None = None,
        broker_order_id: str | None = None,
    ) -> OrderState:
        existing = self._replay(idempotency_key, "ORDER_RECONCILED")
        if existing is not None:
            return self.state(intent_id)
        current = self.state(intent_id)
        if current.status != OrderStatus.UNKNOWN:
            raise InvalidOrderTransition("only unknown orders can be reconciled")
        if resolved_status == OrderStatus.UNKNOWN:
            raise ValueError("reconciliation must resolve uncertainty")
        if filled_quantity < current.filled_quantity or filled_quantity > current.approved_quantity:
            raise ValueError("reconciled fill quantity is invalid")
        if filled_quantity > 0 and (average_fill_price is None or average_fill_price <= 0):
            raise ValueError("reconciled fills require a positive average price")
        if resolved_status == OrderStatus.FILLED and filled_quantity != current.approved_quantity:
            raise ValueError("filled reconciliation requires the full quantity")
        if (
            resolved_status == OrderStatus.PARTIALLY_FILLED
            and not Decimal("0") < filled_quantity < current.approved_quantity
        ):
            raise ValueError("partial reconciliation requires a partial quantity")
        if resolved_status in (OrderStatus.SUBMITTED, OrderStatus.ACKNOWLEDGED) and filled_quantity != current.filled_quantity:
            raise ValueError("open reconciliation cannot invent fills")

        self.store.append(
            intent_id,
            "ORDER_RECONCILED",
            {
                "resolved_status": resolved_status.value,
                "filled_quantity": str(filled_quantity),
                "average_fill_price": (
                    None if average_fill_price is None else str(average_fill_price)
                ),
                "broker_order_id": broker_order_id,
            },
            idempotency_key,
            expected_version=current.version,
        )
        return self.state(intent_id)

    def recovery_required(self) -> list[str]:
        return self.store.streams_with_latest_type({"ORDER_UNKNOWN"})

    def state(self, intent_id: str) -> OrderState:
        events = self.store.load(intent_id)
        if not events:
            raise KeyError(f"order intent not found: {intent_id}")
        status = OrderStatus.SUBMITTED
        approved = Decimal(events[0].payload["approved_quantity"])
        filled = Decimal("0")
        average: Decimal | None = None
        broker_order_id: str | None = None
        fill_value = Decimal("0")
        for event in events[1:]:
            if event.event_type == "ORDER_ACKNOWLEDGED":
                status = OrderStatus.ACKNOWLEDGED
                broker_order_id = event.payload["broker_order_id"]
            elif event.event_type in ("ORDER_PARTIALLY_FILLED", "ORDER_FILLED"):
                quantity = Decimal(event.payload["fill_quantity"])
                price = Decimal(event.payload["fill_price"])
                fill_value += quantity * price
                filled += quantity
                average = fill_value / filled
                status = (
                    OrderStatus.FILLED
                    if event.event_type == "ORDER_FILLED"
                    else OrderStatus.PARTIALLY_FILLED
                )
            elif event.event_type == "ORDER_UNKNOWN":
                status = OrderStatus.UNKNOWN
            elif event.event_type == "ORDER_RECONCILED":
                status = OrderStatus(event.payload["resolved_status"])
                filled = Decimal(event.payload["filled_quantity"])
                average = (
                    None
                    if event.payload["average_fill_price"] is None
                    else Decimal(event.payload["average_fill_price"])
                )
                fill_value = filled * average if average is not None else Decimal("0")
                broker_order_id = event.payload.get("broker_order_id") or broker_order_id
            elif event.event_type.startswith("ORDER_"):
                status = OrderStatus(event.event_type.removeprefix("ORDER_").lower())
        return OrderState(
            intent_id=intent_id,
            status=status,
            approved_quantity=approved,
            filled_quantity=filled,
            average_fill_price=average,
            broker_order_id=broker_order_id,
            version=events[-1].stream_version,
        )

    def _terminal(
        self,
        intent_id: str,
        target: OrderStatus,
        reason: str,
        idempotency_key: str,
    ) -> OrderState:
        event_type = f"ORDER_{target.value.upper()}"
        existing = self._replay(idempotency_key, event_type)
        if existing is not None:
            return self.state(intent_id)
        current = self.state(intent_id)
        if current.terminal or current.status == OrderStatus.UNKNOWN:
            raise InvalidOrderTransition(f"cannot transition {current.status} to {target}")
        if not reason.strip():
            raise ValueError("terminal-state reason is required")
        self.store.append(
            intent_id,
            event_type,
            {"reason": reason},
            idempotency_key,
            expected_version=current.version,
        )
        return self.state(intent_id)

    def _replay(self, idempotency_key: str, expected_type: str) -> StoredEvent | None:
        existing = self.store.find(idempotency_key)
        if existing is not None and existing.event_type != expected_type:
            raise IdempotencyConflict("idempotency key is already used by another event")
        return existing
