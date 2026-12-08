"""Selected bars remain explicit in read-only explanations and chat context."""
import json

import pytest

from gekko2.local_chat import LocalChat
from gekko2.local_llm import LocalLLM
from gekko2.paper_desk import DeskBlocked
from tests.test_gekko2_local_chat import connect, request as chat_request
from tests.test_gekko2_local_llm import request as explain_request, response
from tests.test_gekko2_paper_research import ready, run
from tests.test_gekko2_timeframe_workflow import choose, weekly_setup


@pytest.fixture(autouse=True)
def installed_research_platform(monkeypatch):
    monkeypatch.setattr("gekko2.research_tools.openbb_available", lambda: True)


def test_weekly_model_explanation_receives_frozen_frame_and_same_indicator_evidence(tmp_path):
    state = weekly_setup(tmp_path)
    result, _ = run(state)
    connect(state)
    calls = []
    LocalLLM(state).explain(explain_request(), lambda p: calls.append(p) or response())
    context = json.loads(calls[0]["messages"][-1]["content"])
    assert context["timeframe"] == "weekly" and context["sourceTimeframe"] == "daily"
    assert context["indicatorEvidence"] == result["indicatorEvidence"]
    assert context["candidates"][0]["timeframe"] == "weekly"
    assert not state.reviews()["items"] and not state.snapshot()["desk"]["proposals"]


def test_guide_never_calls_old_daily_preview_ready_after_changing_frame(tmp_path):
    state = ready(tmp_path)
    run(state)
    chat = LocalChat(state)
    chat.ask(chat_request("daily-guide", question="What research is ready?"))
    assert "1 ready candidates" in chat.snapshot()["items"][-1]["summary"]
    choose(state, "weekly")
    chat.ask(chat_request("weekly-guide", question="What research is ready?"))
    assert "no current research preview" in chat.snapshot()["items"][-1]["summary"]
    assert not chat.evidence()["research"]["current"]
    chat.ask(chat_request("frame-guide", question="What timeframe is saved?"))
    assert "Weekly" in chat.snapshot()["items"][-1]["summary"]


def test_previous_frame_chat_context_is_not_replayed_but_stays_in_local_journal(tmp_path):
    state = ready(tmp_path)
    connect(state)
    chat = LocalChat(state)
    marker = "OLD_DAILY_CONTEXT_MARKER"
    chat.ask(chat_request("daily-context", engine="llm", consent=True, contextConsent=True),
             lambda _: response({"summary": marker, "concerns": []}))
    choose(state, "monthly")
    calls = []
    chat.ask(chat_request("monthly-context", engine="llm", consent=True, contextConsent=True),
             lambda p: calls.append(p) or response())
    content = calls[0]["messages"][-1]["content"]
    context = json.loads(content)
    assert context["evidence"]["timeframe"] == "monthly"
    assert context["recentConversation"] == [] and marker not in content
    assert chat.snapshot()["items"][0]["summary"] == marker


@pytest.mark.parametrize("engine", ["chat", "explanation"])
def test_timeframe_change_discards_an_inflight_model_answer_without_retry(tmp_path, engine):
    state = ready(tmp_path)
    run(state)
    connect(state)
    def change(_):
        choose(state, "weekly")
        return response()
    with pytest.raises(DeskBlocked, match="changed"):
        if engine == "chat":
            LocalChat(state).ask(chat_request(engine="llm", consent=True), change)
        else:
            LocalLLM(state).explain(explain_request(), change)
    assert not LocalChat(state).snapshot()["items"] and not LocalLLM(state).snapshot()["items"]
    assert LocalLLM(state).snapshot()["requestsToday"] == 1
