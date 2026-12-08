"""Memory remains persistent, bounded, attributable and outside order authority."""
import json
import sqlite3

import pytest

from gekko2.access_control import ActorContext, AuthorizationError, WorkspaceRole
from gekko2.agent_memory import AgentMemory, validate_lessons
from gekko2.event_store import StreamVersionConflict
from gekko2.local_api import PaperWorkspace
from gekko2.paper_desk import DeskBlocked


def state(tmp_path, workspace="personal"):
    return PaperWorkspace(tmp_path / "memory.sqlite3", workspace)


def change(memory, op, **fields):
    return memory.action({"version": memory.snapshot()["version"], "op": op, **fields})


def profile(memory, enabled=True, **changes):
    return change(memory, "profile", goal="Preserve paper capital", horizon="Three years",
                  style="Explain risks in simple language", learningEnabled=enabled, **changes)


def source(owner, agent="owl", ident="feedback-1", question="Please compare the downside first.", engine="llm"):
    key = f"chat:{owner.workspace}:{ident}"
    owner.events.append(f"workspace-chat:{owner.workspace}", "CHAT_ANSWER_RECORDED",
                        {"agent": agent, "engine": engine, "question": question, "summary": "Recorded answer", "concerns": []}, key)
    return key, question


def test_profile_and_five_distinct_agents_persist_without_changing_trading_settings(tmp_path):
    owner = state(tmp_path)
    memory = AgentMemory(owner)
    baseline = owner.configs.latest(owner.workspace)
    assert memory.snapshot()["learningEnabled"] is False
    assert set(memory.snapshot()["agents"]) == {"gekko", "owl", "hawk", "beaver", "octopus"}
    profile(memory)
    for agent in memory.snapshot()["agents"]:
        change(memory, "add", agent=agent, text=f"Explain the {agent} reasoning step by step.")
    assert owner.configs.latest(owner.workspace) == baseline
    assert AgentMemory(state(tmp_path)).snapshot() == memory.snapshot()
    assert len(memory.context("owl")["lessons"]) == 1
    assert "owl" in memory.context("owl")["lessons"][0]["text"]
    assert memory.context("owl")["profile"]["horizon"] == "Three years"
    assert memory.context("owl")["learningEnabled"] is True
    assert AgentMemory(state(tmp_path, "another-workspace")).snapshot()["version"] == 0


def test_learning_is_opt_in_and_model_suggestions_require_review(tmp_path):
    owner = state(tmp_path)
    memory = AgentMemory(owner)
    key, question = source(owner)
    result = {"summary": "Answer", "concerns": [], "memory": ["The user wants downside explained before upside."]}
    assert memory.learn("owl", result, key, question) == []
    assert memory.snapshot()["version"] == 0
    profile(memory)
    added = memory.learn("owl", result, key, question)
    assert len(added) == 1 and added[0]["status"] == "pending"
    assert memory.context("owl", "downside")["lessons"] == []
    assert memory.learn("owl", result, key, question) == []
    change(memory, "approve", agent="owl", id=added[0]["id"])
    assert memory.context("owl", "downside")["lessons"][0]["text"] == result["memory"][0]
    assert memory.context("gekko")["lessons"] == []
    assert AgentMemory(state(tmp_path)).context("owl") == memory.context("owl")
    change(memory, "profile", goal="", horizon="", style="", learningEnabled=False)
    key2, question2 = source(owner, ident="feedback-2")
    assert memory.learn("owl", {"memory": ["A different suggestion"]}, key2, question2) == []
    assert len(memory.context("owl")["lessons"]) == 1  # Opt-out stops new suggestions, not approved recall.


def test_manual_notes_python_lessons_remove_clear_and_stale_actions(tmp_path):
    owner = state(tmp_path)
    memory = AgentMemory(owner)
    profile(memory)
    snapshot = change(memory, "add", agent="beaver", text="Show the position fee before the net result.")
    note = snapshot["agents"]["beaver"]["items"][0]
    assert note["kind"] == "user" and note["status"] == "approved"
    with pytest.raises(StreamVersionConflict):
        memory.action({"version": 0, "op": "clear", "agent": "beaver"})
    key, question = source(owner, agent="beaver", engine="python")
    suggestion = memory.learn("beaver", {"memory": ["The user prefers concise fee explanations."]}, key, question, engine="python")[0]
    assert suggestion["status"] == "pending"
    change(memory, "remove", agent="beaver", id=suggestion["id"])
    assert len(memory.snapshot()["agents"]["beaver"]["items"]) == 1
    assert memory.learn("beaver", {"memory": [suggestion["text"]]}, key, question, engine="python") == []
    change(memory, "clear", agent="beaver")
    assert memory.context("beaver")["lessons"] == []
    assert AgentMemory(state(tmp_path)).context("beaver")["lessons"] == []
    assert any(event.payload.get("item", {}).get("text") == note["text"] for event in owner.audited_events(memory.stream))


def test_learning_accepts_only_same_workspace_recorded_user_conversation(tmp_path):
    owner = state(tmp_path)
    memory = AgentMemory(owner)
    profile(memory)
    key, question = source(owner)
    result = {"memory": ["An unreviewed suggestion"]}
    for wrong_agent, wrong_key, wrong_text, engine in (
        ("gekko", key, question, "llm"), ("owl", key, "Invented user feedback", "llm"),
        ("owl", "news:source", question, "llm"), ("owl", key, question, "python"),
        ("owl", key, question, "manual"), ("owl", key, "", "llm"),
    ):
        assert memory.learn(wrong_agent, result, wrong_key, wrong_text, engine) == []
    owner.events.append("news:personal", "NEWS_RETRIEVED", {"agent": "owl", "question": question}, "news:source")
    assert memory.learn("owl", result, "news:source", question) == []
    another = state(tmp_path, "another")
    other_memory = AgentMemory(another)
    profile(other_memory)
    assert other_memory.learn("owl", result, key, question) == []
    assert not memory.snapshot()["agents"]["owl"]["items"]


@pytest.mark.parametrize("text", ["api_key=fictional-secret", "password: do-not-save", "Bearer opaque-access-token",
                                  "sk-example-credentials-0123456", "-----BEGIN PRIVATE KEY-----",
                                  "abc123XYZ789abc123XYZ789abc123XYZ789", "hidden\u202econtent", "bad\x00data"])
def test_secret_patterns_and_hidden_text_are_not_persisted(tmp_path, text):
    owner = state(tmp_path)
    memory = AgentMemory(owner)
    with pytest.raises(ValueError):
        change(memory, "add", agent="owl", text=text)
    with pytest.raises(ValueError):
        change(memory, "profile", goal=text, horizon="", style="", learningEnabled=True)
    assert not owner.events.load(memory.stream)
    profile(memory)
    key, question = source(owner)
    assert memory.learn("owl", {"memory": [text]}, key, question) == []
    assert text not in json.dumps(memory.snapshot())


def test_configured_keys_are_blocked_even_when_they_are_short(tmp_path, monkeypatch):
    owner = state(tmp_path)
    owner.llm_connections["owl"] = {"key": "tiny-key"}
    owner.tool_connections = {"alpaca": {"secret": "tiny-tool-secret"}}
    monkeypatch.setenv("GEKKO2_ALPACA_DATA_SECRET", "small-env-secret")
    memory = AgentMemory(owner)
    for value in ("tiny-key", "tiny-tool-secret", "small-env-secret"):
        with pytest.raises(ValueError):
            change(memory, "add", agent="owl", text=f"Remember {value}")
    assert memory.snapshot()["version"] == 0


def test_memory_bounds_keyword_recall_and_duplicate_notes(tmp_path):
    memory = AgentMemory(state(tmp_path))
    change(memory, "add", agent="hawk", text="Discuss currency fees before returns.")
    for index in range(19):
        change(memory, "add", agent="hawk", text=f"Lesson {index}: " + "A" * 460)
    with pytest.raises(ValueError, match="twenty"):
        change(memory, "add", agent="hawk", text="The twenty first lesson")
    context = memory.context("hawk", "currency fees")
    assert len(context["lessons"]) == 6 and "currency" in context["lessons"][0]["text"]
    assert len(json.dumps(context)) < 5000
    with pytest.raises(ValueError):
        change(memory, "add", agent="owl", text="x" * 501)
    change(memory, "add", agent="owl", text="A distinct note")
    with pytest.raises(ValueError, match="already"):
        change(memory, "add", agent="owl", text="A distinct note")
    for bad in (None, [], {"memory": "bad"}, {"memory": ["x"] * 4}, {"memory": ["same", "same"]}, {"memory": [{}]}):
        if isinstance(bad, dict):
            with pytest.raises(ValueError):
                validate_lessons(bad)
    assert validate_lessons({"summary": "Answer", "concerns": []}) == []


def test_permissions_versions_and_memory_audit_fail_closed(tmp_path):
    owner = state(tmp_path)
    memory = AgentMemory(owner)
    owner.members.grant(owner.actor, owner.workspace, "viewer", WorkspaceRole.VIEWER)
    owner.actor = ActorContext("viewer")
    assert memory.snapshot()["version"] == 0
    with pytest.raises(AuthorizationError):
        change(memory, "add", agent="owl", text="A note")
    with pytest.raises(AuthorizationError):
        memory.learn("owl", {"memory": ["A note"]}, "source", "question")
    owner.actor = ActorContext("local-owner")
    with pytest.raises(ValueError):
        memory.action({"version": True, "op": "clear", "agent": "owl"})
    with pytest.raises(ValueError):
        memory.action({"version": 0, "op": "clear", "agent": "owl", "risk": 100})
    change(memory, "add", agent="owl", text="A safe note")
    with sqlite3.connect(owner.events.path) as connection:
        connection.execute("UPDATE events SET payload_json = '{}' WHERE stream_id = ?", (memory.stream,))
    with pytest.raises(DeskBlocked, match="audit"):
        memory.snapshot()
