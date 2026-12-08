"""User-authored AND research filters; notes have no execution authority."""
from decimal import Decimal, InvalidOperation
import operator
import unicodedata

from .customization import AgentId
from .indicator_evidence import calculate


METRIC_LIMITS = {**{metric: (0, 100000000) for metric in ("close", "sma20", "sma50", "sma200")},
                 "rsi14": (0, 100), "roc20": (-100, 1000000), "volume": (0, 1000000000000)}
OPERATORS = {"gt": operator.gt, "gte": operator.ge, "lt": operator.lt, "lte": operator.le}


def empty_rules():
    return {agent.value: {"notes": "", "conditions": []} for agent in AgentId}


def validate_rules(rules):
    if not isinstance(rules, dict) or set(rules) != {agent.value for agent in AgentId}:
        raise ValueError("Provide research rules for all five agents")
    result = {}
    for agent in AgentId:
        card = rules[agent.value]
        if not isinstance(card, dict) or set(card) != {"notes", "conditions"}:
            raise ValueError("Expected personal notes and flat research conditions")
        if not isinstance(card["notes"], str) or len(card["notes"]) > 500:
            raise ValueError("Personal notes are limited to 500 characters")
        notes = card["notes"].replace("\r\n", "\n").replace("\r", "\n")
        if any(unicodedata.category(char) == "Cc" and char != "\n" for char in notes):
            raise ValueError("Personal notes cannot contain control characters")
        conditions = card["conditions"]
        if not isinstance(conditions, list) or len(conditions) > 5:
            raise ValueError("Use at most five research conditions per agent")
        clean = []
        for condition in conditions:
            if not isinstance(condition, dict) or set(condition) != {"metric", "operator", "value"}:
                raise ValueError("Expected a metric, comparison and numeric value")
            metric, comparison, value = condition["metric"], condition["operator"], condition["value"]
            if not isinstance(metric, str) or metric not in METRIC_LIMITS:
                raise ValueError("Unsupported daily research metric")
            if not isinstance(comparison, str) or comparison not in OPERATORS:
                raise ValueError("Unsupported research comparison")
            if type(value) not in (str, int, float):
                raise ValueError("Research thresholds must be finite numbers")
            try:
                text = str(value).strip()
                if not 1 <= len(text) <= 64:
                    raise ValueError("Research threshold is too long")
                number = Decimal(text)
            except InvalidOperation:
                raise ValueError("Research thresholds must be finite numbers") from None
            minimum, maximum = METRIC_LIMITS[metric]
            if not number.is_finite() or not minimum <= number <= maximum:
                raise ValueError("Research threshold is outside this metric's range")
            if number.as_tuple().exponent < -64:
                raise ValueError("Research threshold has excessive decimal precision")
            canonical = "0" if number == 0 else format(number, "f")
            if "." in canonical:
                canonical = canonical.rstrip("0").rstrip(".")
            if len(canonical) > 64:
                raise ValueError("Research threshold is too long")
            clean.append({"metric": metric, "operator": comparison, "value": canonical})
        result[agent.value] = {"notes": notes.strip(), "conditions": clean}
    return result


def metric_value(metric, rows):
    if not rows:
        raise ValueError("Requires completed research bars.")
    if metric in ("close", "volume"):
        return Decimal(rows[-1][metric])
    if metric.startswith("sma"):
        period = int(metric[3:])
        if len(rows) < period:
            raise ValueError(f"Requires {period} completed bars.")
        return sum(Decimal(row["close"]) for row in rows[-period:]) / period
    if metric == "rsi14":
        return calculate("rsi", rows)["value"]
    if len(rows) < 21:
        raise ValueError("Requires 21 completed bars for 20-bar return.")
    return (Decimal(rows[-1]["close"]) / Decimal(rows[-21]["close"]) - 1) * 100


def evaluate_rules(rules, rows):
    """Record every clause without short-circuiting missing evidence or reading notes."""
    checks, values = [], {}
    for agent in AgentId:
        for condition in rules[agent.value]["conditions"]:
            metric, comparison, threshold = condition["metric"], condition["operator"], condition["value"]
            check = {"agent": agent.value, **condition, "actual": None, "status": "blocked", "reason": ""}
            try:
                if metric not in values:
                    values[metric] = metric_value(metric, rows)
                actual = values[metric]
                matched = OPERATORS[comparison](actual, Decimal(str(threshold)))
                display = format(actual, "f")
                check.update(actual=display, status="passed" if matched else "failed",
                             reason=f"{metric} {display} {comparison} {threshold}: {'matched' if matched else 'did not match'}.")
            except ValueError as exc:
                check["reason"] = str(exc)
            checks.append(check)
    return checks
