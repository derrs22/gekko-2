"""Moomoo OpenD boundary without taking a dependency on its SDK."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from ..models import BrokerCapability, OrderIntent, RuntimeMode
from .base import IntegrationError


MOOMOO_CAPABILITY = BrokerCapability(
    broker_id="moomoo",
    paper_orders=True,
    live_orders=True,
    partial_fills=True,
    fractional_quantities=False,
    supported_asset_classes=frozenset({"equity", "etf"}),
    supported_regions=frozenset({"US", "HK", "CN", "SG", "JP", "MY"}),
)


class MoomooGateway(Protocol):
    def is_connected(self) -> bool: ...

    def place_order(self, *, environment: str, order: dict[str, Any]) -> dict[str, Any]: ...


@dataclass(frozen=True)
class MoomooSubmission:
    broker_order_id: str
    status: str
    environment: str


class MoomooOrderAdapter:
    def __init__(self, gateway: MoomooGateway, *, live_activation: bool = False) -> None:
        self._gateway = gateway
        self._live_activation = live_activation

    def submit(self, intent: OrderIntent) -> MoomooSubmission:
        if not self._gateway.is_connected():
            raise IntegrationError("gateway_unavailable", "moomoo OpenD is disconnected", retryable=True)
        if intent.mode in (RuntimeMode.TEST, RuntimeMode.LOCAL_PAPER):
            raise IntegrationError("mode_mismatch", "moomoo requires a connected account mode")
        if intent.asset_class.lower() not in {"equity", "etf"} or intent.region.upper() not in MOOMOO_CAPABILITY.supported_regions:
            raise IntegrationError("unsupported_capability", "moomoo does not support this order contract")
        if intent.requested_quantity != intent.requested_quantity.to_integral_value():
            raise IntegrationError("unsupported_capability", "moomoo adapter requires whole-share quantities")
        environment = "REAL" if intent.mode is RuntimeMode.LIVE else "SIMULATE"
        if environment == "REAL" and not self._live_activation:
            raise IntegrationError("live_blocked", "moomoo live trading is not activated")
        try:
            payload = self._gateway.place_order(
                environment=environment,
                order={
                    "symbol": intent.symbol,
                    "quantity": int(intent.requested_quantity),
                    "side": intent.side.value.upper(),
                    "order_type": "MARKET",
                    "client_order_id": intent.idempotency_key,
                },
            )
        except IntegrationError:
            raise
        except Exception as exc:
            raise IntegrationError("gateway_unavailable", "moomoo order request failed", retryable=True) from exc
        if not isinstance(payload, dict):
            raise IntegrationError("invalid_response", "moomoo acknowledgement is invalid")
        order_id = str(payload.get("order_id", "")).strip()
        status = str(payload.get("status", "unknown")).strip().lower()
        if not order_id:
            raise IntegrationError("invalid_response", "moomoo acknowledgement has no order id")
        return MoomooSubmission(order_id, status, environment)
