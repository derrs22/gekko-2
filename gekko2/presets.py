"""Starter indicator and strategy metadata; calculations stay in deterministic code."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class IndicatorPreset:
    indicator_id: str
    name: str
    category: str
    default_parameters: dict[str, float]


@dataclass(frozen=True)
class StrategyPreset:
    strategy_id: str
    name: str
    family: str
    compatible_asset_classes: frozenset[str]
    default_parameters: dict[str, float]


INDICATOR_PRESETS = (
    IndicatorPreset("sma", "Simple Moving Average", "trend", {"period": 20}),
    IndicatorPreset("ema", "Exponential Moving Average", "trend", {"period": 50}),
    IndicatorPreset("rsi", "Relative Strength Index", "momentum", {"period": 14}),
    IndicatorPreset("macd", "MACD", "momentum", {"fast": 12, "slow": 26, "signal": 9}),
    IndicatorPreset("bollinger", "Bollinger Bands", "volatility", {"period": 20, "deviation": 2}),
    IndicatorPreset("atr", "Average True Range", "volatility", {"period": 14}),
    IndicatorPreset("adx", "Average Directional Index", "trend", {"period": 14}),
    IndicatorPreset("stochastic", "Stochastic Oscillator", "momentum", {"k": 14, "d": 3}),
    IndicatorPreset("obv", "On-Balance Volume", "volume", {}),
    IndicatorPreset("vwap", "Volume Weighted Average Price", "volume", {}),
    IndicatorPreset("roc", "Rate of Change", "momentum", {"period": 12}),
    IndicatorPreset("volume_sma", "Volume Moving Average", "volume", {"period": 20}),
    IndicatorPreset("supertrend", "Supertrend", "trend", {"period": 10, "multiplier": 3}),
    IndicatorPreset("ichimoku", "Ichimoku Cloud", "trend", {"conversion": 9, "base": 26, "span": 52}),
)

STRATEGY_PRESETS = (
    StrategyPreset("trend", "Trend Continuation", "trend", frozenset({"equity", "etf", "crypto"}), {"fast": 50, "slow": 200}),
    StrategyPreset("mean_reversion", "Mean Reversion", "reversion", frozenset({"equity", "etf", "crypto"}), {"lookback": 20, "entry_z": 2}),
    StrategyPreset("breakout", "Volume Breakout", "breakout", frozenset({"equity", "etf", "crypto"}), {"lookback": 20, "volume_multiple": 1.5}),
    StrategyPreset("momentum", "Cross-Sectional Momentum", "momentum", frozenset({"equity", "etf", "crypto"}), {"lookback": 90, "hold_sessions": 20}),
    StrategyPreset("rotation", "Relative Strength Rotation", "rotation", frozenset({"equity", "etf", "crypto"}), {"lookback": 60, "selection_count": 5}),
    StrategyPreset("pairs", "Pairs Reversion", "relative_value", frozenset({"equity", "etf", "crypto"}), {"lookback": 120, "entry_z": 2}),
)


# User-editable research settings. These limits never change account risk limits.
RESEARCH_PARAMETER_LIMITS = {
    "trend": {"fast": {"label": "Fast average sessions", "minimum": 5, "maximum": 100, "step": 1},
              "slow": {"label": "Slow average sessions", "minimum": 20, "maximum": 300, "step": 1}},
    "mean_reversion": {"lookback": {"label": "Lookback sessions", "minimum": 5, "maximum": 200, "step": 1},
                       "entry_z": {"label": "Entry deviation", "minimum": 0.5, "maximum": 5, "step": 0.1}},
    "breakout": {"lookback": {"label": "Lookback sessions", "minimum": 5, "maximum": 200, "step": 1},
                 "volume_multiple": {"label": "Minimum volume multiple", "minimum": 1, "maximum": 5, "step": 0.1}},
    "rotation": {"lookback": {"label": "Return lookback sessions", "minimum": 5, "maximum": 200, "step": 1},
                 "selection_count": {"label": "Candidate rank limit", "minimum": 1, "maximum": 10, "step": 1}},
}


def research_parameters(values=None):
    from .customization import ParameterBoundary
    defaults = {p.strategy_id: dict(p.default_parameters) for p in STRATEGY_PRESETS
                if p.strategy_id in RESEARCH_PARAMETER_LIMITS}
    if values is None:
        return defaults
    if not isinstance(values, dict) or set(values) != set(defaults):
        raise ValueError("Provide parameters for all supported research strategies")
    result = {}
    for strategy, limits in RESEARCH_PARAMETER_LIMITS.items():
        parameters = values[strategy]
        if not isinstance(parameters, dict) or set(parameters) != set(limits):
            raise ValueError("Unknown or missing strategy parameter")
        result[strategy] = {}
        for name, rule in limits.items():
            value = parameters[name]
            if (type(value) not in (int, float) or not rule["minimum"] <= value <= rule["maximum"]
                    or not ParameterBoundary(rule["minimum"], rule["maximum"], rule["step"]).accepts(value)):
                raise ValueError(f"Parameter outside its allowed range: {strategy}.{name}")
            result[strategy][name] = int(value) if rule["step"] == 1 else float(value)
    if result["trend"]["fast"] >= result["trend"]["slow"]:
        raise ValueError("Fast average must be shorter than slow average")
    return result
