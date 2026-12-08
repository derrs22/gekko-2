"""OpenBB historical-data adapter with explicit provider selection."""
from __future__ import annotations

from datetime import date, datetime, time, timezone
from decimal import Decimal, InvalidOperation
from typing import Any, Protocol

from ..models import MarketDataObservation, ProviderCapability, require_aware
from .base import IntegrationError


OPENBB_CAPABILITY = ProviderCapability(
    provider_id="openbb",
    asset_classes=frozenset({"equity", "etf", "crypto", "forex", "index"}),
    regions=frozenset({"provider_dependent"}),
    historical_data=True,
)


class OpenBBResult(Protocol):
    def to_df(self) -> Any: ...


class OpenBBClient(Protocol):
    class equity(Protocol):
        class price(Protocol):
            @staticmethod
            def historical(**kwargs: Any) -> OpenBBResult: ...


def _records(frame: Any) -> list[dict[str, Any]]:
    if hasattr(frame, "reset_index"):
        frame = frame.reset_index()
    if hasattr(frame, "to_dict"):
        value = frame.to_dict(orient="records")
    else:
        value = frame
    if not isinstance(value, list) or not all(isinstance(row, dict) for row in value):
        raise IntegrationError("invalid_response", "openbb history is not tabular")
    return value


def _as_utc(value: Any) -> datetime:
    if isinstance(value, datetime):
        result = value
    elif isinstance(value, date):
        result = datetime.combine(value, time.min)
    else:
        text = str(value).replace("Z", "+00:00")
        try:
            result = datetime.fromisoformat(text)
        except ValueError as exc:
            raise IntegrationError("invalid_response", "openbb bar date is invalid") from exc
    if result.tzinfo is None:
        result = result.replace(tzinfo=timezone.utc)
    return result.astimezone(timezone.utc)


class OpenBBHistoricalAdapter:
    def __init__(self, client: OpenBBClient) -> None:
        self._client = client

    def latest_complete_daily_close(
        self,
        symbol: str,
        *,
        provider: str,
        observed_at: datetime,
    ) -> MarketDataObservation:
        require_aware(observed_at, "observed_at")
        clean_symbol = symbol.strip().upper()
        clean_provider = provider.strip().lower()
        if not clean_symbol or not clean_provider:
            raise ValueError("symbol and explicit provider are required")
        try:
            result = self._client.equity.price.historical(
                symbol=clean_symbol,
                interval="1d",
                provider=clean_provider,
            )
            rows = _records(result.to_df())
        except IntegrationError:
            raise
        except Exception as exc:
            raise IntegrationError("provider_unavailable", "openbb history request failed", retryable=True) from exc
        complete = [row for row in rows if not bool(row.get("intra_period", False))]
        if not complete:
            raise IntegrationError("no_data", "openbb returned no completed daily bars")
        row = complete[-1]
        raw_date = row.get("date", row.get("timestamp", row.get("index")))
        try:
            price = Decimal(str(row["close"]))
        except (KeyError, TypeError, InvalidOperation) as exc:
            raise IntegrationError("invalid_response", "openbb close is invalid") from exc
        effective_at = _as_utc(raw_date)
        if price <= 0 or effective_at > observed_at:
            raise IntegrationError("invalid_response", "openbb completed bar is invalid")
        return MarketDataObservation(
            observation_id=f"openbb-{clean_provider}-{clean_symbol}-{effective_at.date().isoformat()}",
            provider_id=f"openbb:{clean_provider}",
            symbol=clean_symbol,
            price=price,
            effective_at=effective_at,
            observed_at=observed_at,
            delayed=True,
        )
