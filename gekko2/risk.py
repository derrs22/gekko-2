"""One deterministic risk service for manual, Python and LLM proposals."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal, ROUND_DOWN

from .models import (
    AccountSnapshot,
    MarketDataObservation,
    OrderIntent,
    OrderSide,
    RiskDecision,
    RiskPolicy,
)


_ZERO = Decimal("0")
_QUANTITY_STEP = Decimal("0.0001")


def _deny(reason: str, account: AccountSnapshot, policy_version: int) -> RiskDecision:
    return RiskDecision(
        allowed=False,
        approved_quantity=_ZERO,
        reason=reason,
        planned_loss=_ZERO,
        resulting_gross_exposure=account.gross_exposure,
        policy_version=policy_version,
    )


def evaluate_order(
    intent: OrderIntent,
    observation: MarketDataObservation,
    account: AccountSnapshot,
    policy: RiskPolicy,
    policy_version: int,
    now: datetime | None = None,
) -> RiskDecision:
    """Evaluate an order without side effects.

    Risk-increasing buys fail closed on stale data, stale account state, price
    mismatch, exposure, cash, and portfolio-risk limits. Sells are treated as
    risk-reducing exits and are not blocked by stale market data, but a broker
    adapter must still verify the position before submission.
    """
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("now must include a timezone")
    if policy_version < 1:
        raise ValueError("policy_version must be positive")
    if intent.account_id != account.account_id:
        return _deny("account snapshot does not match intent", account, policy_version)
    if intent.symbol != observation.symbol or intent.observation_id != observation.observation_id:
        return _deny("market observation does not match intent", account, policy_version)
    if intent.created_at > now or observation.observed_at > now or account.observed_at > now:
        return _deny("future-dated evidence is not allowed", account, policy_version)

    if intent.side == OrderSide.SELL:
        return RiskDecision(
            allowed=True,
            approved_quantity=intent.requested_quantity,
            reason="risk-reducing exit; broker must verify available position",
            planned_loss=_ZERO,
            resulting_gross_exposure=max(
                _ZERO,
                account.gross_exposure - intent.reference_price * intent.requested_quantity,
            ),
            policy_version=policy_version,
        )

    account_age = (now - account.observed_at).total_seconds()
    if account_age > policy.max_account_age_seconds:
        return _deny("account snapshot is stale", account, policy_version)
    if observation.age_at(now) < 0 or observation.age_at(now) > policy.max_data_age_seconds:
        return _deny("market observation is stale", account, policy_version)
    price_drift = abs(observation.price - intent.reference_price) / intent.reference_price
    if price_drift > Decimal("0.02"):
        return _deny("reference price moved more than 2 percent", account, policy_version)
    if intent.management.stop_price >= intent.reference_price:
        return _deny("buy stop must be below reference price", account, policy_version)
    if (
        intent.management.take_profit_price is not None
        and intent.management.take_profit_price <= intent.reference_price
    ):
        return _deny("buy target must be above reference price", account, policy_version)

    per_unit_loss = intent.reference_price - intent.management.stop_price
    per_unit_loss += intent.reference_price * policy.estimated_fee_rate
    trade_budget = account.equity * policy.max_risk_per_trade
    portfolio_budget = account.equity * policy.max_portfolio_risk - account.open_risk
    exposure_budget = account.equity * policy.max_gross_exposure - account.gross_exposure
    cash_budget = (
        account.equity * policy.max_gross_exposure - account.gross_exposure
        if policy.allow_borrowing
        else account.cash
    )
    quantity_cap = min(
        intent.requested_quantity,
        max(_ZERO, trade_budget) / per_unit_loss,
        max(_ZERO, portfolio_budget) / per_unit_loss,
        max(_ZERO, exposure_budget) / intent.reference_price,
        max(_ZERO, cash_budget) / intent.reference_price,
    )
    approved = quantity_cap.quantize(_QUANTITY_STEP, rounding=ROUND_DOWN)
    if approved <= 0:
        return _deny("cash, exposure, or risk budget is exhausted", account, policy_version)

    planned_loss = (per_unit_loss * approved).quantize(Decimal("0.0001"))
    exposure = (
        account.gross_exposure + intent.reference_price * approved
    ).quantize(Decimal("0.0001"))
    return RiskDecision(
        allowed=True,
        approved_quantity=approved,
        reason="approved within deterministic risk and exposure limits",
        planned_loss=planned_loss,
        resulting_gross_exposure=exposure,
        policy_version=policy_version,
    )
