"""Validated TradingView webhook intake.

TradingView authenticates HTTPS webhooks with a client certificate at the TLS
layer. The application therefore requires a trusted reverse proxy to attest
that verification and adds its own bounded age and replay checks.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation
import json

from ..event_store import SQLiteEventStore
from ..models import OrderSide, require_aware
from .base import IntegrationError


@dataclass(frozen=True)
class TradingViewSignal:
    event_id: str
    symbol: str
    side: OrderSide
    price: Decimal
    effective_at: datetime
    strategy_id: str


class TradingViewWebhookIntake:
    def __init__(self, event_store: SQLiteEventStore, *, max_age_seconds: int = 300) -> None:
        if max_age_seconds < 1:
            raise ValueError("max_age_seconds must be positive")
        self._event_store = event_store
        self._max_age_seconds = max_age_seconds

    def accept(
        self,
        raw_body: bytes,
        *,
        received_at: datetime,
        client_certificate_verified: bool,
    ) -> TradingViewSignal:
        require_aware(received_at, "received_at")
        if not client_certificate_verified:
            raise IntegrationError("authentication", "tradingview client certificate was not verified")
        if len(raw_body) > 64 * 1024:
            raise IntegrationError("payload_too_large", "tradingview payload exceeds 64 KiB")
        try:
            payload = json.loads(raw_body)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise IntegrationError("invalid_payload", "tradingview payload must be JSON") from exc
        if not isinstance(payload, dict):
            raise IntegrationError("invalid_payload", "tradingview payload must be an object")
        allowed = {"event_id", "symbol", "action", "price", "effective_at", "strategy_id"}
        if set(payload) != allowed:
            raise IntegrationError("invalid_payload", "tradingview payload fields do not match the schema")
        try:
            event_id = str(payload["event_id"]).strip()
            symbol = str(payload["symbol"]).strip().upper()
            strategy_id = str(payload["strategy_id"]).strip()
            side = OrderSide(str(payload["action"]).strip().lower())
            price = Decimal(str(payload["price"]))
            effective_at = datetime.fromisoformat(str(payload["effective_at"]).replace("Z", "+00:00"))
            require_aware(effective_at, "effective_at")
        except (KeyError, ValueError, InvalidOperation) as exc:
            raise IntegrationError("invalid_payload", "tradingview payload values are invalid") from exc
        if not event_id or not symbol or not strategy_id or price <= 0:
            raise IntegrationError("invalid_payload", "tradingview payload values are incomplete")
        age = (received_at - effective_at).total_seconds()
        if age < 0 or age > self._max_age_seconds:
            raise IntegrationError("stale_signal", "tradingview signal is outside the accepted time window")
        stored = self._event_store.append(
            stream_id=f"tradingview:{strategy_id}",
            event_type="tradingview.signal.received",
            payload={
                "event_id": event_id,
                "symbol": symbol,
                "side": side.value,
                "price": str(price),
                "effective_at": effective_at.isoformat(),
            },
            idempotency_key=f"tradingview:{event_id}",
        )
        if stored.replayed:
            raise IntegrationError("replay", "tradingview signal was already received")
        return TradingViewSignal(event_id, symbol, side, price, effective_at, strategy_id)
