"""One explicit IEX latest-trade read, with the provider's source timestamp."""
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import hashlib
import json
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import build_opener, HTTPSHandler, ProxyHandler, Request

from .integrations.base import IntegrationError, TransportResponse
from .local_quotes import NoRedirect
from .models import MarketDataObservation, require_aware
from .paper_desk import DeskBlocked

ENDPOINT = "https://data.alpaca.markets/v2/stocks/{symbol}/trades/latest"


class AlpacaQuoteTransport:
    def request(self, method, url, *, headers, params):
        if (method != "GET" or not re.fullmatch(
                r"https://data\.alpaca\.markets/v2/stocks/[A-Z][A-Z0-9.\-]{0,14}/trades/latest", url)
                or params != {"feed": "iex", "currency": "USD"}):
            raise IntegrationError("request_rejected", "Only one USD IEX latest trade is allowed")
        try:
            request = Request(url + "?" + urlencode(params), headers=headers, method="GET")
            with build_opener(ProxyHandler({}), NoRedirect(), HTTPSHandler()).open(request, timeout=5) as response:
                content = response.read(65537)
                if len(content) > 65536:
                    raise IntegrationError("invalid_response", "Latest-trade response is too large")
                return TransportResponse(response.status, json.loads(content, parse_float=Decimal))
        except HTTPError as exc:
            return TransportResponse(exc.code, {})
        except (URLError, TimeoutError, OSError):
            raise IntegrationError("provider_unavailable", "Alpaca latest trade could not be reached") from None
        except (UnicodeError, ValueError):
            raise IntegrationError("invalid_response", "Alpaca returned an invalid latest trade") from None


def latest_observation(payload, symbol, now):
    """Never relabel a last close or retrieval time as a fresh traded price."""
    require_aware(now, "now")
    trade = payload.get("trade")
    if payload.get("symbol") != symbol or not isinstance(trade, dict) or trade.get("x") != "V":
        raise DeskBlocked("Alpaca returned no matching IEX trade.")
    value, timestamp = trade.get("p"), trade.get("t")
    if isinstance(value, bool) or not isinstance(value, (str, int, float, Decimal)) or not isinstance(timestamp, str):
        raise DeskBlocked("Alpaca latest-trade price or source timestamp is missing.")
    try:
        price = Decimal(str(value))
        effective_at = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    except (InvalidOperation, ValueError):
        raise DeskBlocked("Alpaca latest-trade price or source timestamp is invalid.") from None
    if not price.is_finite() or not Decimal("0") < price <= Decimal("100000000"):
        raise DeskBlocked("Alpaca latest-trade price is invalid.")
    if effective_at.tzinfo is None or effective_at.utcoffset() is None:
        raise DeskBlocked("Alpaca latest-trade source timestamp requires a timezone.")
    effective_at = effective_at.astimezone(timezone.utc)
    if not 0 <= (now - effective_at).total_seconds() <= 300:
        raise DeskBlocked("No fresh IEX trade is available within five minutes. The market may be closed; the source timestamp was not changed.")
    fingerprint = hashlib.sha256(f"alpaca:iex:{symbol}:{effective_at.isoformat()}:{price}".encode()).hexdigest()[:24]
    return MarketDataObservation(f"alpaca-iex-{fingerprint}", "alpaca:iex", symbol, price, effective_at, now)
