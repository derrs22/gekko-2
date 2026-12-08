"""Contract tests for Phase 7 provider and broker boundaries."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import json

import pytest

from gekko2.event_store import SQLiteEventStore
from gekko2.integrations.alpaca import AlpacaOrderAdapter
from gekko2.integrations.base import IntegrationError, TransportResponse
from gekko2.integrations.finnhub import FinnhubQuoteAdapter
from gekko2.integrations.moomoo import MoomooOrderAdapter
from gekko2.integrations.openbb import OpenBBHistoricalAdapter
from gekko2.integrations.tradingview import TradingViewWebhookIntake
from gekko2.market_packs import get_market_pack
from gekko2.models import (
    OrderIntent,
    OrderSide,
    PositionManagementContract,
    RuntimeMode,
)
from gekko2.secrets import SecretValue


NOW = datetime(2026, 9, 28, 5, 0, tzinfo=timezone.utc)


class FakeTransport:
    def __init__(self, response: TransportResponse) -> None:
        self.response = response
        self.calls = []

    def request(self, method, url, **kwargs):
        self.calls.append((method, url, kwargs))
        return self.response


def intent(mode=RuntimeMode.CONNECTED_PAPER, quantity="2"):
    return OrderIntent(
        intent_id="intent-1",
        workspace_id="workspace-1",
        account_id="account-1",
        strategy_version_id="trend:1",
        symbol="AAPL",
        asset_class="equity",
        region="US",
        side=OrderSide.BUY,
        requested_quantity=Decimal(quantity),
        reference_price=Decimal("100"),
        observation_id="obs-1",
        management=PositionManagementContract(stop_price=Decimal("95")),
        config_version=1,
        mode=mode,
        idempotency_key="workspace-1-intent-1",
        created_at=NOW,
    )


def test_finnhub_uses_header_secret_and_normalizes_quote():
    transport = FakeTransport(TransportResponse(200, {"c": 101.25, "t": int(NOW.timestamp())}))
    secret = SecretValue("private-key")
    quote = FinnhubQuoteAdapter(transport, secret).quote("aapl", observed_at=NOW)
    method, url, kwargs = transport.calls[0]
    assert (method, url) == ("GET", "https://finnhub.io/api/v1/quote")
    assert kwargs["headers"]["X-Finnhub-Token"] == "private-key"
    assert kwargs["params"] == {"symbol": "AAPL"}
    assert quote.price == Decimal("101.25")
    assert "private-key" not in repr(secret)


def test_finnhub_rate_limit_is_retryable_but_not_bypassed():
    adapter = FinnhubQuoteAdapter(
        FakeTransport(TransportResponse(429, {})), SecretValue("key")
    )
    with pytest.raises(IntegrationError, match="rate limit") as error:
        adapter.quote("AAPL", observed_at=NOW)
    assert error.value.code == "rate_limit"
    assert error.value.retryable


class FakeFrame:
    def __init__(self, rows):
        self.rows = rows

    def reset_index(self):
        return self

    def to_dict(self, orient):
        assert orient == "records"
        return self.rows


class FakeOpenBBResult:
    def __init__(self, rows):
        self.rows = rows

    def to_df(self):
        return FakeFrame(self.rows)


class FakeOpenBBHistorical:
    calls = []
    rows = []

    @classmethod
    def historical(cls, **kwargs):
        cls.calls.append(kwargs)
        return FakeOpenBBResult(cls.rows)


class FakeOpenBBClient:
    class equity:
        class price:
            historical = FakeOpenBBHistorical.historical


def test_openbb_requires_explicit_provider_and_ignores_incomplete_bar():
    FakeOpenBBHistorical.calls = []
    FakeOpenBBHistorical.rows = [
        {"date": "2026-09-25", "close": 100, "intra_period": False},
        {"date": "2026-09-28", "close": 999, "intra_period": True},
    ]
    observation = OpenBBHistoricalAdapter(FakeOpenBBClient()).latest_complete_daily_close(
        "aapl", provider="fmp", observed_at=NOW
    )
    assert FakeOpenBBHistorical.calls[0]["provider"] == "fmp"
    assert observation.price == Decimal("100")
    assert observation.provider_id == "openbb:fmp"
    with pytest.raises(ValueError, match="explicit provider"):
        OpenBBHistoricalAdapter(FakeOpenBBClient()).latest_complete_daily_close(
            "AAPL", provider="", observed_at=NOW
        )


def tradingview_body(event_id="tv-1", effective_at=None):
    return json.dumps({
        "event_id": event_id,
        "symbol": "AAPL",
        "action": "buy",
        "price": "101.50",
        "effective_at": (effective_at or NOW).isoformat(),
        "strategy_id": "breakout-1",
    }).encode()


def test_tradingview_requires_tls_attestation_and_rejects_replay(tmp_path):
    intake = TradingViewWebhookIntake(SQLiteEventStore(tmp_path / "events.db"))
    with pytest.raises(IntegrationError) as untrusted:
        intake.accept(tradingview_body(), received_at=NOW, client_certificate_verified=False)
    assert untrusted.value.code == "authentication"
    signal = intake.accept(tradingview_body(), received_at=NOW, client_certificate_verified=True)
    assert signal.symbol == "AAPL"
    with pytest.raises(IntegrationError) as replay:
        intake.accept(tradingview_body(), received_at=NOW, client_certificate_verified=True)
    assert replay.value.code == "replay"


def test_tradingview_rejects_stale_and_extra_fields(tmp_path):
    intake = TradingViewWebhookIntake(SQLiteEventStore(tmp_path / "events.db"))
    with pytest.raises(IntegrationError) as stale:
        intake.accept(
            tradingview_body(effective_at=NOW - timedelta(seconds=301)),
            received_at=NOW,
            client_certificate_verified=True,
        )
    assert stale.value.code == "stale_signal"
    body = json.loads(tradingview_body())
    body["api_key"] = "must-not-be-accepted"
    with pytest.raises(IntegrationError) as invalid:
        intake.accept(json.dumps(body).encode(), received_at=NOW, client_certificate_verified=True)
    assert invalid.value.code == "invalid_payload"


def test_alpaca_routes_paper_only_and_preserves_idempotency_key():
    transport = FakeTransport(TransportResponse(200, {
        "id": "alpaca-1", "client_order_id": "workspace-1-intent-1", "status": "accepted"
    }))
    adapter = AlpacaOrderAdapter(transport, SecretValue("key"), SecretValue("secret"))
    result = adapter.submit(intent())
    _, url, kwargs = transport.calls[0]
    assert url.startswith("https://paper-api.alpaca.markets/")
    assert kwargs["json_body"]["client_order_id"] == "workspace-1-intent-1"
    assert result.broker_order_id == "alpaca-1"
    with pytest.raises(IntegrationError) as blocked:
        adapter.submit(intent(RuntimeMode.LIVE))
    assert blocked.value.code == "live_blocked"


class FakeMoomooGateway:
    def __init__(self, connected=True):
        self.connected = connected
        self.calls = []

    def is_connected(self):
        return self.connected

    def place_order(self, **kwargs):
        self.calls.append(kwargs)
        return {"order_id": "moo-1", "status": "submitted"}


def test_moomoo_fails_closed_when_gateway_is_down_or_live_is_disabled():
    with pytest.raises(IntegrationError) as disconnected:
        MoomooOrderAdapter(FakeMoomooGateway(False)).submit(intent())
    assert disconnected.value.code == "gateway_unavailable"
    gateway = FakeMoomooGateway()
    submission = MoomooOrderAdapter(gateway).submit(intent())
    assert submission.environment == "SIMULATE"
    with pytest.raises(IntegrationError) as blocked:
        MoomooOrderAdapter(gateway).submit(intent(RuntimeMode.LIVE))
    assert blocked.value.code == "live_blocked"


def test_market_packs_are_explicit_and_do_not_hide_credentials():
    us = get_market_pack("us_equities")
    asia = get_market_pack("asia_equities")
    assert us.data_priority == ("openbb", "finnhub", "alpaca")
    assert asia.broker_options == ("moomoo",)
    assert us.requires_user_credentials and asia.requires_user_credentials
    with pytest.raises(ValueError, match="unknown market pack"):
        get_market_pack("everything")
