"""Alpaca Trading API adapter with paper-first activation gates."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ..models import BrokerCapability, OrderIntent, RuntimeMode
from ..secrets import SecretValue
from .base import HttpTransport, IntegrationError, require_success


ALPACA_CAPABILITY = BrokerCapability(
    broker_id="alpaca",
    paper_orders=True,
    live_orders=True,
    partial_fills=True,
    fractional_quantities=True,
    supported_asset_classes=frozenset({"equity", "etf", "crypto"}),
    supported_regions=frozenset({"US"}),
)


@dataclass(frozen=True)
class BrokerSubmission:
    broker_order_id: str
    client_order_id: str
    status: str
    raw: dict[str, Any]


class AlpacaOrderAdapter:
    PAPER_BASE_URL = "https://paper-api.alpaca.markets"
    LIVE_BASE_URL = "https://api.alpaca.markets"

    def __init__(
        self,
        transport: HttpTransport,
        api_key: SecretValue,
        api_secret: SecretValue,
        *,
        live_activation: bool = False,
    ) -> None:
        self._transport = transport
        self._api_key = api_key
        self._api_secret = api_secret
        self._live_activation = live_activation

    def submit(self, intent: OrderIntent) -> BrokerSubmission:
        if intent.mode in (RuntimeMode.TEST, RuntimeMode.LOCAL_PAPER):
            raise IntegrationError("mode_mismatch", "alpaca requires a connected account mode")
        if intent.region.upper() != "US" or intent.asset_class.lower() not in {"equity", "etf", "crypto"}:
            raise IntegrationError("unsupported_capability", "alpaca does not support this order contract")
        if intent.mode is RuntimeMode.LIVE:
            if not self._live_activation:
                raise IntegrationError("live_blocked", "alpaca live trading is not activated")
            base_url = self.LIVE_BASE_URL
        else:
            base_url = self.PAPER_BASE_URL
        response = self._transport.request(
            "POST",
            f"{base_url}/v2/orders",
            headers={
                "APCA-API-KEY-ID": self._api_key.reveal(),
                "APCA-API-SECRET-KEY": self._api_secret.reveal(),
                "Content-Type": "application/json",
            },
            json_body={
                "symbol": intent.symbol,
                "qty": str(intent.requested_quantity),
                "side": intent.side.value,
                "type": "market",
                "time_in_force": "day" if intent.asset_class.lower() != "crypto" else "gtc",
                "client_order_id": intent.idempotency_key,
            },
        )
        payload = require_success(response, "alpaca")
        order_id = str(payload.get("id", "")).strip()
        client_order_id = str(payload.get("client_order_id", "")).strip()
        status = str(payload.get("status", "unknown")).strip().lower()
        if not order_id or client_order_id != intent.idempotency_key:
            raise IntegrationError("invalid_response", "alpaca order acknowledgement is incomplete")
        return BrokerSubmission(order_id, client_order_id, status, payload)
