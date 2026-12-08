"""Finnhub quote adapter with an injected HTTP transport."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import hashlib

from ..models import MarketDataObservation, ProviderCapability, require_aware
from ..secrets import SecretValue
from .base import HttpTransport, IntegrationError, require_success


FINNHUB_CAPABILITY = ProviderCapability(
    provider_id="finnhub",
    asset_classes=frozenset({"equity", "etf", "crypto", "forex"}),
    regions=frozenset({"global"}),
    historical_data=True,
    streaming_data=True,
    news=True,
)


class FinnhubQuoteAdapter:
    def __init__(
        self,
        transport: HttpTransport,
        api_key: SecretValue,
        *,
        base_url: str = "https://finnhub.io/api/v1",
    ) -> None:
        self._transport = transport
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")

    def quote(self, symbol: str, *, observed_at: datetime) -> MarketDataObservation:
        require_aware(observed_at, "observed_at")
        clean_symbol = symbol.strip().upper()
        if not clean_symbol:
            raise ValueError("symbol is required")
        response = self._transport.request(
            "GET",
            f"{self._base_url}/quote",
            headers={"X-Finnhub-Token": self._api_key.reveal()},
            params={"symbol": clean_symbol},
        )
        payload = require_success(response, "finnhub")
        try:
            price = Decimal(str(payload["c"]))
            timestamp = int(payload["t"])
        except (KeyError, TypeError, ValueError, OverflowError, InvalidOperation) as exc:
            raise IntegrationError("invalid_response", "finnhub quote is incomplete") from exc
        if not price.is_finite():
            raise IntegrationError("invalid_response", "finnhub quote price is invalid")
        if price <= 0 or timestamp <= 0:
            raise IntegrationError("no_data", "finnhub returned no current quote")
        try:
            effective_at = datetime.fromtimestamp(timestamp, tz=timezone.utc)
        except (ValueError, OverflowError, OSError) as exc:
            raise IntegrationError("invalid_response", "finnhub quote timestamp is invalid") from exc
        if effective_at > observed_at:
            raise IntegrationError("invalid_response", "finnhub quote timestamp is in the future")
        fingerprint = hashlib.sha256(
            f"finnhub:{clean_symbol}:{timestamp}:{price}".encode("utf-8")
        ).hexdigest()[:24]
        return MarketDataObservation(
            observation_id=f"finnhub-{fingerprint}",
            provider_id="finnhub",
            symbol=clean_symbol,
            price=price,
            effective_at=effective_at,
            observed_at=observed_at,
        )
