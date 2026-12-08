"""Versioned domain contracts for Gekko 2 execution."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from enum import StrEnum
from typing import Any


class RuntimeMode(StrEnum):
    TEST = "test"
    LOCAL_PAPER = "local_paper"
    CONNECTED_PAPER = "connected_paper"
    LIVE = "live"


class OrderSide(StrEnum):
    BUY = "buy"
    SELL = "sell"


class OrderStatus(StrEnum):
    SUBMITTED = "submitted"
    ACKNOWLEDGED = "acknowledged"
    PARTIALLY_FILLED = "partially_filled"
    FILLED = "filled"
    CANCELLED = "cancelled"
    REJECTED = "rejected"
    EXPIRED = "expired"
    UNKNOWN = "unknown"


TERMINAL_ORDER_STATUSES = {
    OrderStatus.FILLED,
    OrderStatus.CANCELLED,
    OrderStatus.REJECTED,
    OrderStatus.EXPIRED,
}


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def require_aware(value: datetime, name: str) -> None:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{name} must include a timezone")


def require_positive(value: Decimal, name: str) -> None:
    if not value.is_finite() or value <= 0:
        raise ValueError(f"{name} must be positive and finite")


@dataclass(frozen=True)
class SecretReference:
    provider_id: str
    key_id: str

    def __post_init__(self) -> None:
        if not self.provider_id.strip() or not self.key_id.strip():
            raise ValueError("secret reference identity is required")


@dataclass(frozen=True)
class WorkspaceConfig:
    workspace_id: str
    version: int
    mode: RuntimeMode = RuntimeMode.LOCAL_PAPER
    human_approval_required: bool = True
    provider_priority: tuple[str, ...] = ()
    secret_references: tuple[SecretReference, ...] = ()
    created_at: datetime = field(default_factory=utc_now)

    def __post_init__(self) -> None:
        if not self.workspace_id.strip() or self.version < 1:
            raise ValueError("workspace_id and positive version are required")
        require_aware(self.created_at, "created_at")


@dataclass(frozen=True)
class StrategyVersion:
    strategy_id: str
    version: int
    rules_hash: str
    parameters: dict[str, Any]
    created_at: datetime = field(default_factory=utc_now)

    def __post_init__(self) -> None:
        if not self.strategy_id.strip() or self.version < 1 or not self.rules_hash.strip():
            raise ValueError("strategy identity, version and rules_hash are required")
        require_aware(self.created_at, "created_at")


@dataclass(frozen=True)
class BrokerCapability:
    broker_id: str
    paper_orders: bool
    live_orders: bool
    partial_fills: bool
    fractional_quantities: bool
    supported_asset_classes: frozenset[str]
    supported_regions: frozenset[str]

    def supports_mode(self, mode: RuntimeMode) -> bool:
        if mode in (RuntimeMode.TEST, RuntimeMode.LOCAL_PAPER, RuntimeMode.CONNECTED_PAPER):
            return self.paper_orders
        return self.live_orders

@dataclass(frozen=True)
class ProviderCapability:
    provider_id: str
    asset_classes: frozenset[str]
    regions: frozenset[str]
    historical_data: bool = False
    streaming_data: bool = False
    news: bool = False
    delayed: bool = False
    cost_tier: str = "user_configured"

    def __post_init__(self) -> None:
        if not self.provider_id.strip() or not self.cost_tier.strip():
            raise ValueError("provider identity and cost tier are required")


@dataclass(frozen=True)
class MarketDataObservation:
    observation_id: str
    provider_id: str
    symbol: str
    price: Decimal
    effective_at: datetime
    observed_at: datetime
    delayed: bool = False

    def __post_init__(self) -> None:
        if not all(x.strip() for x in (self.observation_id, self.provider_id, self.symbol)):
            raise ValueError("observation identity is required")
        require_positive(self.price, "price")
        require_aware(self.effective_at, "effective_at")
        require_aware(self.observed_at, "observed_at")
        if self.effective_at > self.observed_at:
            raise ValueError("effective_at cannot be after observed_at")

    def age_at(self, now: datetime) -> float:
        require_aware(now, "now")
        return (now - self.effective_at).total_seconds()


@dataclass(frozen=True)
class PositionManagementContract:
    stop_price: Decimal
    take_profit_price: Decimal | None = None
    max_holding_sessions: int | None = None

    def __post_init__(self) -> None:
        require_positive(self.stop_price, "stop_price")
        if self.take_profit_price is not None:
            require_positive(self.take_profit_price, "take_profit_price")
        if self.max_holding_sessions is not None and self.max_holding_sessions < 1:
            raise ValueError("max_holding_sessions must be positive")


@dataclass(frozen=True)
class OrderIntent:
    intent_id: str
    workspace_id: str
    account_id: str
    strategy_version_id: str
    symbol: str
    asset_class: str
    region: str
    side: OrderSide
    requested_quantity: Decimal
    reference_price: Decimal
    observation_id: str
    management: PositionManagementContract
    config_version: int
    mode: RuntimeMode
    idempotency_key: str
    created_at: datetime = field(default_factory=utc_now)

    def __post_init__(self) -> None:
        required = (
            self.intent_id,
            self.workspace_id,
            self.account_id,
            self.strategy_version_id,
            self.symbol,
            self.asset_class,
            self.region,
            self.observation_id,
            self.idempotency_key,
        )
        if not all(x.strip() for x in required) or self.config_version < 1:
            raise ValueError("complete order identity and config_version are required")
        require_positive(self.requested_quantity, "requested_quantity")
        require_positive(self.reference_price, "reference_price")
        require_aware(self.created_at, "created_at")


@dataclass(frozen=True)
class AccountSnapshot:
    account_id: str
    cash: Decimal
    equity: Decimal
    gross_exposure: Decimal
    open_risk: Decimal
    observed_at: datetime

    def __post_init__(self) -> None:
        if not self.account_id.strip():
            raise ValueError("account_id is required")
        require_aware(self.observed_at, "observed_at")
        for name in ("cash", "equity", "gross_exposure", "open_risk"):
            value = getattr(self, name)
            if not value.is_finite() or value < 0:
                raise ValueError(f"{name} must be finite and non-negative")
        if self.equity <= 0:
            raise ValueError("equity must be positive")


@dataclass(frozen=True)
class RiskPolicy:
    max_risk_per_trade: Decimal
    max_portfolio_risk: Decimal
    max_gross_exposure: Decimal
    max_account_age_seconds: int = 300
    max_data_age_seconds: int = 900
    estimated_fee_rate: Decimal = Decimal("0")
    allow_borrowing: bool = False

    def __post_init__(self) -> None:
        ratios = (
            self.max_risk_per_trade,
            self.max_portfolio_risk,
            self.max_gross_exposure,
            self.estimated_fee_rate,
        )
        if any(not x.is_finite() or x < 0 for x in ratios):
            raise ValueError("risk policy values must be finite and non-negative")
        if not Decimal("0") < self.max_risk_per_trade <= self.max_portfolio_risk <= Decimal("1"):
            raise ValueError("risk limits must be ordered inside 0..1")
        if self.max_gross_exposure <= 0:
            raise ValueError("max_gross_exposure must be positive")
        if self.max_account_age_seconds < 1 or self.max_data_age_seconds < 1:
            raise ValueError("freshness limits must be positive")


@dataclass(frozen=True)
class RiskDecision:
    allowed: bool
    approved_quantity: Decimal
    reason: str
    planned_loss: Decimal
    resulting_gross_exposure: Decimal
    policy_version: int

    def __post_init__(self) -> None:
        if self.policy_version < 1 or not self.reason.strip():
            raise ValueError("risk decision reason and policy version are required")
        if any(not x.is_finite() or x < 0 for x in (
            self.approved_quantity,
            self.planned_loss,
            self.resulting_gross_exposure,
        )):
            raise ValueError("risk decision values must be finite and non-negative")
        if self.allowed != (self.approved_quantity > 0):
            raise ValueError("allowed must match approved quantity")


@dataclass(frozen=True)
class ReconciliationResult:
    account_id: str
    matched: bool
    checked_at: datetime
    differences: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.account_id.strip():
            raise ValueError("account_id is required")
        require_aware(self.checked_at, "checked_at")
        if self.matched == bool(self.differences):
            raise ValueError("matched results cannot have differences")


@dataclass(frozen=True)
class JournalEvent:
    event_id: str
    workspace_id: str
    kind: str
    source: str
    config_version: int
    references: tuple[str, ...]
    payload: dict[str, Any]
    occurred_at: datetime = field(default_factory=utc_now)

    def __post_init__(self) -> None:
        if not all(x.strip() for x in (self.event_id, self.workspace_id, self.kind, self.source)):
            raise ValueError("journal identity is required")
        if self.config_version < 1:
            raise ValueError("config_version must be positive")
        require_aware(self.occurred_at, "occurred_at")
