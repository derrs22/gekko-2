"""Small transport contracts shared by external integrations."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol


class IntegrationError(RuntimeError):
    """A normalized provider failure safe to surface without credentials."""

    def __init__(self, code: str, message: str, *, retryable: bool = False) -> None:
        super().__init__(message)
        self.code = code
        self.retryable = retryable


@dataclass(frozen=True)
class TransportResponse:
    status_code: int
    payload: dict[str, Any]


class HttpTransport(Protocol):
    def request(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str],
        params: dict[str, str] | None = None,
        json_body: dict[str, Any] | None = None,
        timeout_seconds: float = 5.0,
    ) -> TransportResponse: ...


def require_success(response: TransportResponse, provider_id: str) -> dict[str, Any]:
    if response.status_code in (401, 403):
        raise IntegrationError("authentication", f"{provider_id} rejected credentials")
    if response.status_code == 429:
        raise IntegrationError("rate_limit", f"{provider_id} rate limit reached", retryable=True)
    if response.status_code >= 500:
        raise IntegrationError("provider_unavailable", f"{provider_id} is unavailable", retryable=True)
    if response.status_code < 200 or response.status_code >= 300:
        raise IntegrationError("request_rejected", f"{provider_id} rejected the request")
    if not isinstance(response.payload, dict):
        raise IntegrationError("invalid_response", f"{provider_id} returned an invalid response")
    return response.payload
