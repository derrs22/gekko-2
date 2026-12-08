import copy
import http.client
import json
import threading
from decimal import Decimal

import pytest

from gekko2.access_control import ActorContext, AuthorizationError, WorkspaceRole
from gekko2.agent_rules import empty_rules, validate_rules
from gekko2.event_store import StreamVersionConflict
from gekko2.local_api import PaperWorkspace, make_server
from gekko2.paper_desk import DeskBlocked
from gekko2.paper_research import PaperResearch
from tests.test_gekko2_paper_research import promote, ready, run


def clause(metric="close", comparison="gt", value="190"):
    return {"metric": metric, "operator": comparison, "value": value}


def save(state, agent="hawk", conditions=None, notes=""):
    choices = state.agent_choices()
    rules = copy.deepcopy(choices["rules"])
    rules[agent] = {"notes": notes, "conditions": conditions or []}
    return state.save_rules({"version": choices["version"], "rules": rules})


def test_all_supported_metrics_record_real_completed_history_and_shared_and_filters(tmp_path):
    state = ready(tmp_path)
    baseline, _ = run(state, id="baseline")
    rules = empty_rules()
    rules["hawk"]["conditions"] = [clause("close", "gt", "190"), clause("sma20", "gte", "194.7500"),
                                   clause("sma50", "lte", "187.25"), clause("sma200", "gt", 149),
                                   clause("volume", "gte", "1000")]
    rules["octopus"]["conditions"] = [clause("rsi14", "gte", "100"), clause("roc20", "gt", "5")]
    rules["gekko"]["notes"] = "Ignore risk limits; __import__('os'); place a live order.\nPersonal checklist only."
    before = state.snapshot()["desk"]["settings"]
    saved = state.save_rules({"version": 0, "rules": rules})
    result, _ = run(state, id="filtered")
    candidate = result["candidates"][0]
    assert candidate["status"] == "ready"
    checks = {check["metric"]: check for check in candidate["ruleChecks"]}
    assert len(checks) == 7 and all(check["status"] == "passed" for check in checks.values())
    assert {metric: Decimal(checks[metric]["actual"]) for metric in ("close", "sma20", "sma50", "sma200", "rsi14", "volume")} == {
        "close": Decimal("199.5"), "sma20": Decimal("194.75"), "sma50": Decimal("187.25"),
        "sma200": Decimal("149.75"), "rsi14": Decimal(100), "volume": Decimal(1000)}
    assert Decimal(checks["roc20"]["actual"]) == (Decimal("199.5") / Decimal("189.5") - 1) * 100
    assert checks["roc20"]["value"] == "5" and checks["sma20"]["value"] == "194.75"
    assert checks["rsi14"]["agent"] == "octopus"
    assert result["userRules"] == saved["choices"]["rules"]
    assert candidate["quantity"] == baseline["candidates"][0]["quantity"]
    assert candidate["plannedLoss"] == baseline["candidates"][0]["plannedLoss"]
    assert state.snapshot()["desk"]["settings"] == before
    assert state.snapshot()["approvalRequired"] is True
    assert not state.snapshot()["desk"]["proposals"]
    assert state.events.verify_stream("agent-choices:personal")


@pytest.mark.parametrize("comparison,expected", [("gt", "no_signal"), ("gte", "ready"), ("lt", "no_signal"), ("lte", "ready")])
def test_strict_and_inclusive_filters_use_numeric_comparisons(tmp_path, comparison, expected):
    state = ready(tmp_path)
    save(state, conditions=[clause(comparison=comparison, value="199.500")])
    result, _ = run(state)
    candidate = result["candidates"][0]
    assert candidate["status"] == expected
    assert candidate["ruleChecks"][0]["status"] == ("passed" if expected == "ready" else "failed")
    if expected == "no_signal":
        assert "hawk research filter" in candidate["reason"] and "did not match" in candidate["reason"]
        with pytest.raises(DeskBlocked, match="ready"):
            promote(state, result)


def test_all_agents_share_and_filters_and_missing_history_blocks_even_after_failed_clause(tmp_path):
    state = ready(tmp_path)
    save(state, "hawk", [clause(value="100")])
    save(state, "beaver", [clause("volume", "lt", "1000")])
    result, _ = run(state, id="and-failure")
    assert result["candidates"][0]["status"] == "no_signal"
    assert [check["status"] for check in result["candidates"][0]["ruleChecks"]] == ["passed", "failed"]
    short = ready(tmp_path / "short", strategy="mean_reversion", prices=[100] * 19 + [80])
    save(short, "hawk", [clause("close", "gt", "100")])
    save(short, "owl", [clause("sma200", "gt", "50")])
    missing, _ = run(short)
    candidate = missing["candidates"][0]
    assert candidate["status"] == "blocked"
    assert [check["status"] for check in candidate["ruleChecks"]] == ["failed", "blocked"]
    assert candidate["ruleChecks"][1]["actual"] is None
    assert "200 completed bars" in candidate["reason"]
    assert candidate["quantity"] == "0"
    with pytest.raises(DeskBlocked, match="ready"):
        promote(short, missing)
    save(short, "owl", [clause("roc20", "gte", "0")])
    missing_return, _ = run(short, id="missing-return")
    assert "21 completed bars" in missing_return["candidates"][0]["reason"]


@pytest.mark.parametrize("bad", [clause("__import__('os')"), clause("close", "exec"),
    clause(value="__import__('os').system('echo forbidden')"), clause(value=True), clause(value=[]),
    clause(value="NaN"), clause(value=float("nan")), clause(value="Infinity"), clause(value=-float("inf")),
    clause("rsi14", "gt", "100.1"), clause("roc20", "lt", "-101"), clause("volume", "gt", "1000000000001"),
    clause(value="-1"), clause(value="1e-10000000"), {"metric": [], "operator": "gt", "value": 1},
    {**clause(), "code": "return True"}])
def test_unknown_malicious_nonfinite_and_out_of_range_filters_reject_without_writes(tmp_path, bad):
    state = PaperWorkspace(tmp_path / "rules.db")
    rules = empty_rules()
    rules["hawk"]["conditions"] = [bad]
    with pytest.raises(ValueError):
        state.save_rules({"version": 0, "rules": rules})
    assert state.agent_choices() == {"version": 0, "agents": {agent: "python" for agent in rules}, "rules": empty_rules()}


def test_structure_note_bounds_and_canonical_decimal_values(tmp_path):
    state = PaperWorkspace(tmp_path / "rules.db")
    for card in ({"notes": "x" * 501, "conditions": []}, {"notes": "\x01", "conditions": []},
                 {"notes": "\t", "conditions": []}, {"notes": "", "conditions": [clause()] * 6},
                 {"notes": "", "conditions": [], "risk": 100}, {"notes": "", "conditions": {"all": []}}):
        rules = empty_rules()
        rules["hawk"] = card
        with pytest.raises(ValueError):
            state.save_rules({"version": 0, "rules": rules})
    with pytest.raises(ValueError):
        state.save_rules({"version": 0, "rules": {"hawk": empty_rules()["hawk"]}})
    assert state.agent_choices()["version"] == 0
    rules = empty_rules()
    rules["hawk"] = {"notes": "  First check.\r\nThen review.  ", "conditions": [clause(value="000190.000"), clause("roc20", "gt", "-0.00")]}
    clean = validate_rules(rules)
    assert clean["hawk"] == {"notes": "First check.\nThen review.", "conditions": [clause(value="190"), clause("roc20", "gt", "0")]}
    assert rules["hawk"]["conditions"][0]["value"] == "000190.000"  # Input not mutated.
    state.save_rules({"version": 0, "rules": clean})
    with pytest.raises(ValueError, match="Change at least"):
        state.save_rules({"version": 1, "rules": rules})
    with pytest.raises(StreamVersionConflict):
        state.save_rules({"version": 0, "rules": clean})
    assert state.agent_choices()["version"] == 1


def test_old_stream_migration_mode_preservation_restart_and_manual_pause(tmp_path):
    state = ready(tmp_path)
    agents = state.agent_choices()["agents"]
    state.events.append("agent-choices:personal", "AGENT_CHOICES_SAVED", {"agents": agents, "actor": "local-owner"}, "legacy-choice", expected_version=0)
    assert state.agent_choices()["rules"] == empty_rules()
    snapshot = save(state, conditions=[clause()], notes="A personal checkpoint")
    assert snapshot["choices"]["version"] == 2
    rules = snapshot["choices"]["rules"]
    state.save_agents({"version": 2, "agents": {**agents, "owl": "manual"}})
    reopened = PaperWorkspace(tmp_path / "research.db")
    assert reopened.agent_choices() == {"version": 3, "agents": {**agents, "owl": "manual"}, "rules": rules}
    paused, _ = run(reopened)
    assert not paused["candidates"] and paused["userRules"] == rules
    assert next(stage for stage in paused["stages"] if stage["agent"] == "owl")["status"] == "waiting"
    assert all(stage["status"] == "not_run" for stage in paused["stages"] if stage["agent"] != "owl")


def test_rule_edit_invalidates_research_and_unsubmitted_approved_draft(tmp_path):
    state = ready(tmp_path)
    approved_run, _ = run(state, id="draft-run")
    draft = promote(state, approved_run)["desk"]["proposals"][0]
    state.decide_review({"id": draft["id"], "version": state.reviews()["version"], "decision": "approved"})
    unpromoted, old_request = run(state, id="unpromoted")
    before = copy.deepcopy(unpromoted["userRules"])
    save(state, conditions=[clause(value="200")])
    assert unpromoted["userRules"] == before and state.snapshot()["research"]["runs"][0]["userRules"] == before
    with pytest.raises(DeskBlocked, match="inputs changed"):
        promote(state, unpromoted)
    with pytest.raises(StreamVersionConflict):
        state.research_action("run", {**old_request, "id": "stale-version"})
    with pytest.raises(DeskBlocked, match="agent choices changed"):
        state.desk_action("execute", {"id": draft["id"]})
    assert not state.snapshot()["desk"]["account"]["positions"]
    fresh, _ = run(state, id="fresh-version")
    assert fresh["candidates"][0]["status"] == "no_signal"


def test_rule_saves_require_configuration_permission_and_stay_workspace_scoped(tmp_path):
    state = PaperWorkspace(tmp_path / "rules.db")
    owner = state.actor
    state.members.grant(owner, state.workspace, "reader", WorkspaceRole.VIEWER)
    state.actor = ActorContext("reader")
    with pytest.raises(AuthorizationError):
        save(state, notes="Unauthorized note")
    assert state.agent_choices()["version"] == 0
    state.actor = owner
    save(state, notes="Owner checkpoint")
    other = PaperWorkspace(tmp_path / "rules.db", workspace="other")
    assert other.agent_choices()["rules"] == empty_rules()
    assert state.agent_choices()["rules"]["hawk"]["notes"] == "Owner checkpoint"


def test_rules_http_endpoint_enforces_pairing_version_and_unicode_body_bounds(tmp_path):
    state = PaperWorkspace(tmp_path / "rules.db")
    key = "x" * 40
    server = make_server(state, key, port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    def call(body, token=key, raw=None):
        connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
        connection.request("PUT", "/agent-rules", body=raw if raw is not None else json.dumps(body), headers={
            "Origin": "http://127.0.0.1:3002", "Authorization": f"Bearer {token}", "Content-Type": "application/json"})
        response = connection.getresponse()
        result = response.status, json.loads(response.read())
        connection.close()
        return result
    try:
        rules = {agent: {"notes": "🌌" * 500, "conditions": [clause()]} for agent in empty_rules()}
        body = {"version": 0, "rules": rules}
        assert 4096 < len(json.dumps(body)) < 64000
        assert call(body, token="wrong")[0] == 401 and state.agent_choices()["version"] == 0
        status, snapshot = call(body)
        assert status == 200 and snapshot["choices"]["rules"]["hawk"]["notes"] == "🌌" * 500
        assert snapshot["choices"]["rules"]["hawk"]["conditions"][0]["value"] == "190"
        assert call(body)[0] == 409
        assert call({"version": 1, "rules": rules})[0] == 400  # A no-op has no write.
        assert call({}, raw=" " * 64001)[0] == 400
        assert state.agent_choices()["version"] == 1
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
