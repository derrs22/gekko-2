"""Versioned customization contracts and bounded parameter adaptation."""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from enum import StrEnum
import math
from typing import Any

from .models import SecretReference


class AgentId(StrEnum):
    GEKKO = "gekko"
    HAWK = "hawk"
    OWL = "owl"
    BEAVER = "beaver"
    OCTOPUS = "octopus"


class AgentEngineMode(StrEnum):
    MANUAL = "manual"
    PYTHON = "python"
    LLM = "llm"


@dataclass(frozen=True)
class AgentEngineConfig:
    agent_id: AgentId
    mode: AgentEngineMode
    provider_id: str | None = None
    model_id: str | None = None
    secret_reference: SecretReference | None = None

    def __post_init__(self) -> None:
        if self.mode == AgentEngineMode.LLM:
            if (
                self.provider_id is None
                or not self.provider_id.strip()
                or self.model_id is None
                or not self.model_id.strip()
                or self.secret_reference is None
            ):
                raise ValueError("LLM mode requires provider, model and secret reference")
            if self.secret_reference.provider_id != self.provider_id:
                raise ValueError("LLM provider and secret reference must match")
        elif any(
            value is not None
            for value in (self.provider_id, self.model_id, self.secret_reference)
        ):
            raise ValueError("manual and Python modes do not accept LLM credentials")


@dataclass(frozen=True)
class ParameterBoundary:
    minimum: float
    maximum: float
    step: float | None = None

    def __post_init__(self) -> None:
        values = (self.minimum, self.maximum)
        if any(not math.isfinite(value) for value in values) or self.minimum > self.maximum:
            raise ValueError("parameter boundary is invalid")
        if self.step is not None and (not math.isfinite(self.step) or self.step <= 0):
            raise ValueError("boundary step must be positive")

    def accepts(self, value: Any) -> bool:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return False
        number = float(value)
        if not math.isfinite(number) or not self.minimum <= number <= self.maximum:
            return False
        if self.step is None:
            return True
        steps = (number - self.minimum) / self.step
        return abs(steps - round(steps)) < 1e-9


@dataclass(frozen=True)
class IndicatorConfig:
    indicator_id: str
    enabled: bool
    parameters: dict[str, float]

    def __post_init__(self) -> None:
        if not self.indicator_id.strip():
            raise ValueError("indicator_id is required")


@dataclass(frozen=True)
class StrategyConfig:
    strategy_id: str
    enabled: bool
    budget_fraction: float
    parameters: dict[str, float]

    def __post_init__(self) -> None:
        if not self.strategy_id.strip():
            raise ValueError("strategy_id is required")
        if not math.isfinite(self.budget_fraction) or not 0 <= self.budget_fraction <= 1:
            raise ValueError("strategy budget must be between 0 and 1")


@dataclass(frozen=True)
class AdaptationPolicy:
    enabled: bool = True
    auto_apply_within_boundaries: bool = True
    boundaries: dict[str, ParameterBoundary] = field(default_factory=dict)


@dataclass(frozen=True)
class CustomizationProfile:
    workspace_id: str
    version: int
    agents: tuple[AgentEngineConfig, ...]
    indicators: tuple[IndicatorConfig, ...]
    strategies: tuple[StrategyConfig, ...]
    human_approval_required: bool = True
    adaptation: AdaptationPolicy = field(default_factory=AdaptationPolicy)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def __post_init__(self) -> None:
        if not self.workspace_id.strip() or self.version < 1:
            raise ValueError("workspace_id and positive version are required")
        if self.created_at.tzinfo is None or self.created_at.utcoffset() is None:
            raise ValueError("created_at must include a timezone")
        agent_ids = [agent.agent_id for agent in self.agents]
        if len(agent_ids) != len(set(agent_ids)) or set(agent_ids) != set(AgentId):
            raise ValueError("profile must configure each of the five agents exactly once")
        indicator_ids = [item.indicator_id for item in self.indicators]
        strategy_ids = [item.strategy_id for item in self.strategies]
        if len(indicator_ids) != len(set(indicator_ids)):
            raise ValueError("indicator IDs must be unique")
        if len(strategy_ids) != len(set(strategy_ids)):
            raise ValueError("strategy IDs must be unique")
        total_budget = sum(
            strategy.budget_fraction for strategy in self.strategies if strategy.enabled
        )
        if total_budget > 1 + 1e-9:
            raise ValueError("enabled strategy budgets cannot exceed 100 percent")


@dataclass(frozen=True)
class ParameterChange:
    target_type: str
    target_id: str
    parameter: str
    value: float

    @property
    def boundary_key(self) -> str:
        return f"{self.target_type}.{self.target_id}.{self.parameter}"


@dataclass(frozen=True)
class CustomizationDraft:
    draft_id: str
    base_version: int
    changes: tuple[ParameterChange, ...]
    explanation: str
    proposed_by: str

    def __post_init__(self) -> None:
        if not self.draft_id.strip() or not self.explanation.strip() or not self.proposed_by.strip():
            raise ValueError("draft identity, author and explanation are required")
        if self.base_version < 1 or not self.changes:
            raise ValueError("draft requires a base version and changes")


def apply_draft(
    profile: CustomizationProfile,
    draft: CustomizationDraft,
    *,
    approved: bool = False,
    now: datetime | None = None,
) -> CustomizationProfile:
    """Apply only strategy/indicator parameters declared in adaptation boundaries."""
    if not profile.adaptation.enabled:
        raise ValueError("adaptation is disabled")
    if draft.base_version != profile.version:
        raise ValueError("draft was created for another profile version")
    if not profile.adaptation.auto_apply_within_boundaries and not approved:
        raise PermissionError("this workspace requires approval for adaptation")

    indicators = {item.indicator_id: item for item in profile.indicators}
    strategies = {item.strategy_id: item for item in profile.strategies}
    for change in draft.changes:
        boundary = profile.adaptation.boundaries.get(change.boundary_key)
        if boundary is None:
            raise ValueError(f"parameter is not adaptable: {change.boundary_key}")
        if not boundary.accepts(change.value):
            raise ValueError(f"value is outside its boundary: {change.boundary_key}")
        if change.target_type == "indicator" and change.target_id in indicators:
            item = indicators[change.target_id]
            indicators[change.target_id] = replace(
                item,
                parameters={**item.parameters, change.parameter: change.value},
            )
        elif change.target_type == "strategy" and change.target_id in strategies:
            item = strategies[change.target_id]
            strategies[change.target_id] = replace(
                item,
                parameters={**item.parameters, change.parameter: change.value},
            )
        else:
            raise ValueError("draft target does not exist")

    return replace(
        profile,
        version=profile.version + 1,
        indicators=tuple(indicators[item.indicator_id] for item in profile.indicators),
        strategies=tuple(strategies[item.strategy_id] for item in profile.strategies),
        created_at=now or datetime.now(timezone.utc),
    )
