"""Customization tests for agent engines, presets, budgets and bounded adaptation."""
from datetime import datetime, timezone

import pytest

from gekko2.customization import (
    AdaptationPolicy,
    AgentEngineConfig,
    AgentEngineMode,
    AgentId,
    CustomizationDraft,
    CustomizationProfile,
    IndicatorConfig,
    ParameterBoundary,
    ParameterChange,
    StrategyConfig,
    apply_draft,
)
from gekko2.models import SecretReference
from gekko2.presets import INDICATOR_PRESETS, STRATEGY_PRESETS


NOW = datetime(2026, 9, 28, tzinfo=timezone.utc)


def agents(with_llm: bool = True):
    result = [
        AgentEngineConfig(AgentId.GEKKO, AgentEngineMode.PYTHON),
        AgentEngineConfig(AgentId.HAWK, AgentEngineMode.PYTHON),
        AgentEngineConfig(AgentId.OWL, AgentEngineMode.MANUAL),
        AgentEngineConfig(AgentId.BEAVER, AgentEngineMode.PYTHON),
        AgentEngineConfig(AgentId.OCTOPUS, AgentEngineMode.PYTHON),
    ]
    if with_llm:
        result[2] = AgentEngineConfig(
            AgentId.OWL,
            AgentEngineMode.LLM,
            provider_id="openai-compatible",
            model_id="user-model",
            secret_reference=SecretReference(
                "openai-compatible",
                "USER_LLM_API_KEY",
            ),
        )
    return tuple(result)


def profile(auto_apply: bool = True) -> CustomizationProfile:
    return CustomizationProfile(
        workspace_id="workspace-1",
        version=1,
        agents=agents(),
        indicators=(
            IndicatorConfig("rsi", True, {"period": 14}),
            IndicatorConfig("ema", True, {"period": 50}),
        ),
        strategies=(
            StrategyConfig("trend", True, 0.6, {"fast": 50, "slow": 200}),
            StrategyConfig("reversion", True, 0.4, {"lookback": 20}),
        ),
        human_approval_required=True,
        adaptation=AdaptationPolicy(
            enabled=True,
            auto_apply_within_boundaries=auto_apply,
            boundaries={
                "indicator.rsi.period": ParameterBoundary(5, 30, 1),
                "strategy.trend.fast": ParameterBoundary(20, 100, 5),
            },
        ),
        created_at=NOW,
    )


def test_people_without_llm_keys_can_run_all_five_agents():
    configured = CustomizationProfile(
        workspace_id="workspace-1",
        version=1,
        agents=agents(with_llm=False),
        indicators=(),
        strategies=(),
        created_at=NOW,
    )
    assert set(agent.mode for agent in configured.agents) <= {
        AgentEngineMode.MANUAL,
        AgentEngineMode.PYTHON,
    }


def test_llm_engine_requires_matching_secret_reference():
    with pytest.raises(ValueError, match="requires"):
        AgentEngineConfig(AgentId.OWL, AgentEngineMode.LLM)
    with pytest.raises(ValueError, match="match"):
        AgentEngineConfig(
            AgentId.OWL,
            AgentEngineMode.LLM,
            provider_id="provider-a",
            model_id="model",
            secret_reference=SecretReference("provider-b", "API_KEY"),
        )


def test_profile_requires_each_agent_once_and_bounded_budgets():
    with pytest.raises(ValueError, match="five agents"):
        CustomizationProfile(
            workspace_id="workspace-1",
            version=1,
            agents=agents()[:-1],
            indicators=(),
            strategies=(),
            created_at=NOW,
        )
    with pytest.raises(ValueError, match="100 percent"):
        CustomizationProfile(
            workspace_id="workspace-1",
            version=1,
            agents=agents(),
            indicators=(),
            strategies=(
                StrategyConfig("a", True, 0.6, {}),
                StrategyConfig("b", True, 0.5, {}),
            ),
            created_at=NOW,
        )


def test_adaptation_applies_only_declared_in_range_parameters():
    current = profile()
    draft = CustomizationDraft(
        draft_id="draft-1",
        base_version=1,
        changes=(
            ParameterChange("indicator", "rsi", "period", 10),
            ParameterChange("strategy", "trend", "fast", 60),
        ),
        explanation="Use slightly faster settings inside owner boundaries.",
        proposed_by="octopus",
    )
    updated = apply_draft(current, draft, now=NOW)
    assert updated.version == 2
    assert updated.indicators[0].parameters["period"] == 10
    assert updated.strategies[0].parameters["fast"] == 60
    assert current.indicators[0].parameters["period"] == 14


def test_adaptation_rejects_out_of_range_and_hard_setting_changes():
    with pytest.raises(ValueError, match="outside"):
        apply_draft(
            profile(),
            CustomizationDraft(
                "draft-1",
                1,
                (ParameterChange("indicator", "rsi", "period", 31),),
                "Try an out-of-range period.",
                "octopus",
            ),
            now=NOW,
        )
    with pytest.raises(ValueError, match="not adaptable"):
        apply_draft(
            profile(),
            CustomizationDraft(
                "draft-2",
                1,
                (ParameterChange("workspace", "workspace-1", "live_mode", 1),),
                "Attempt to change a hard setting.",
                "octopus",
            ),
            now=NOW,
        )


def test_manual_adaptation_policy_requires_approval():
    draft = CustomizationDraft(
        "draft-1",
        1,
        (ParameterChange("indicator", "rsi", "period", 10),),
        "Bounded change.",
        "octopus",
    )
    with pytest.raises(PermissionError):
        apply_draft(profile(auto_apply=False), draft, now=NOW)
    assert apply_draft(
        profile(auto_apply=False),
        draft,
        approved=True,
        now=NOW,
    ).version == 2


def test_starter_catalog_is_distinct_and_customizable():
    assert len(INDICATOR_PRESETS) >= 12
    assert len(STRATEGY_PRESETS) >= 5
    assert len({item.indicator_id for item in INDICATOR_PRESETS}) == len(INDICATOR_PRESETS)
    assert len({item.strategy_id for item in STRATEGY_PRESETS}) == len(STRATEGY_PRESETS)
    assert all(item.default_parameters is not None for item in INDICATOR_PRESETS)
