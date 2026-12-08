"""User-paid models and reviewed learning through the actual workspace boundary."""
import json
from datetime import datetime, timedelta, timezone
import pytest
from gekko2.agent_memory import AgentMemory
from gekko2.local_api import PaperWorkspace
from gekko2.local_chat import LocalChat
from gekko2.local_llm import LocalLLM
from gekko2.paper_desk import DeskBlocked
from gekko2.research_tools import ResearchTools
from tests.test_gekko2_local_chat import request
from tests.test_gekko2_local_llm import response


def profile(state, **changes):
    memory=AgentMemory(state)
    memory.action({"op":"profile","version":memory.snapshot()["version"],"goal":"Learn patiently",
                   "horizon":"Long term","style":"Concise explanations","learningEnabled":True,**changes})


def paid(state, agent="gekko"):
    LocalLLM(state).connect({"agent":agent,"key":"fictional-user-paid-key","model":"example/model",
                             "freeConfirmed":False,"billingMode":"paid","paidConfirmed":True})


def test_python_personality_and_reviewed_feedback_survive_restart(tmp_path):
    path=tmp_path/"paper.db"
    state=PaperWorkspace(path);profile(state)
    chat=LocalChat(state)
    chat.ask(request("feedback-local",question="Lesson: Prefer fewer examples with clear uncertainty."))
    memory=AgentMemory(state);notes=memory.snapshot()["agents"]["gekko"]["items"]
    assert len(notes)==1 and notes[0]["status"]=="pending"
    assert not memory.context("gekko")["lessons"]
    memory.action({"op":"approve","agent":"gekko","version":memory.snapshot()["version"],"id":notes[0]["id"]})
    restarted=PaperWorkspace(path)
    LocalChat(restarted).ask(request("remembered",question="Explain my portfolio"))
    text=LocalChat(restarted).snapshot()["items"][-1]["summary"]
    assert "Learn patiently" in text and "clear uncertainty" in text
    assert not restarted.snapshot()["desk"]["proposals"]


def test_persistent_context_requires_specific_transmission_consent(tmp_path):
    state=PaperWorkspace(tmp_path/"paper.db");profile(state);paid(state)
    chat=LocalChat(state);sent=[]
    chat.ask(request("no-memory-egress",engine="llm",consent=True),lambda p:sent.append(p) or response())
    context=json.loads(sent[-1]["messages"][-1]["content"])
    assert "memory" not in context["evidence"] and "researchTools" not in context["evidence"]
    assert "max_price" not in sent[-1]["provider"]
    chat.ask(request("approved-context",engine="llm",consent=True,contextConsent=True),lambda p:sent.append(p) or response({"summary":"A careful explanation.","concerns":[],"memory":["Prefers clear uncertainty."]}))
    context=json.loads(sent[-1]["messages"][-1]["content"])
    assert context["evidence"]["memory"]["profile"]["goal"]=="Learn patiently"
    note=AgentMemory(state).snapshot()["agents"]["gekko"]["items"][0]
    assert note["status"]=="pending" and not AgentMemory(state).context("gekko")["lessons"]
    assert "fictional-user-paid-key" not in json.dumps(state.snapshot())
    assert b"fictional-user-paid-key" not in (tmp_path/"paper.db").read_bytes()


@pytest.mark.parametrize("extra", [{}, {"contextConsent": False}])
def test_personalized_local_history_needs_its_own_egress_consent(tmp_path, extra):
    state=PaperWorkspace(tmp_path/"paper.db");paid(state)
    memory=AgentMemory(state)
    marker="PRIVATE_PROFILE_MARKER"
    profile(state,goal=marker)
    chat=LocalChat(state);chat.ask(request("personalized-python"))
    assert marker in chat.snapshot()["items"][-1]["summary"]
    sent=[]
    chat.ask(request("without-context",engine="llm",consent=True,**extra),lambda p:sent.append(p) or response())
    content=sent[-1]["messages"][-1]["content"]
    assert json.loads(content)["recentConversation"]==[] and marker not in content
    assert marker in chat.snapshot()["items"][0]["summary"]  # Local history remains available.
    assert memory.snapshot()["profile"]["goal"]==marker


@pytest.mark.parametrize("change", ["forget", "profile"])
def test_changed_memory_cannot_return_through_old_chat_answers(tmp_path,change):
    state=PaperWorkspace(tmp_path/"paper.db");paid(state)
    memory=AgentMemory(state);marker="FORGOTTEN_MEMORY_MARKER"
    if change=="profile":
        profile(state,goal=marker)
    else:
        memory.action({"op":"add","version":0,"agent":"gekko","text":marker})
    chat=LocalChat(state);chat.ask(request("old-personalized"))
    assert marker in chat.snapshot()["items"][-1]["summary"]
    if change=="profile":
        profile(state,goal="A new goal")
    else:
        note=memory.snapshot()["agents"]["gekko"]["items"][0]
        memory.action({"op":"remove","version":memory.snapshot()["version"],"agent":"gekko","id":note["id"]})
    sent=[]
    chat.ask(request("fresh-personalized",engine="llm",consent=True,contextConsent=True),lambda p:sent.append(p) or response())
    content=sent[-1]["messages"][-1]["content"]
    assert json.loads(content)["recentConversation"]==[] and marker not in content
    assert marker in chat.snapshot()["items"][0]["summary"]


def test_disabling_learning_invalidates_prior_history_without_erasing_approved_notes(tmp_path):
    state=PaperWorkspace(tmp_path/"paper.db");paid(state);profile(state)
    memory=AgentMemory(state)
    memory.action({"op":"add","version":memory.snapshot()["version"],"agent":"gekko","text":"Prefer clear fee explanations."})
    chat=LocalChat(state);marker="OLDER_LEARNING_RESPONSE_MARKER"
    chat.ask(request("learning-enabled",engine="llm",consent=True,contextConsent=True),lambda _:response({"summary":marker,"concerns":[]}))
    profile(state,learningEnabled=False)
    sent=[]
    chat.ask(request("learning-disabled",engine="llm",consent=True,contextConsent=True),lambda p:sent.append(p) or response())
    content=sent[-1]["messages"][-1]["content"];context=json.loads(content)
    assert context["recentConversation"]==[] and marker not in content
    assert context["evidence"]["memory"]["learningEnabled"] is False
    assert context["evidence"]["memory"]["lessons"][0]["text"]=="Prefer clear fee explanations."


def test_expired_research_cannot_return_through_previous_ai_summary(tmp_path,monkeypatch):
    monkeypatch.setattr("gekko2.research_tools.openbb_available",lambda:True)
    current=datetime.now(timezone.utc)
    class Clock(datetime):
        @classmethod
        def now(cls,tz=None):
            return current.astimezone(tz) if tz else current.replace(tzinfo=None)
    monkeypatch.setattr("gekko2.local_chat.datetime",Clock)
    monkeypatch.setattr("gekko2.research_tools.datetime",Clock)
    state=PaperWorkspace(tmp_path/"paper.db");paid(state)
    marker="EXPIRED_RESEARCH_MARKER"
    class News:
        def fetch(self,_):
            return {"articles":[{"title":marker,"summary":"A bounded excerpt.",
                                  "url":"https://news.example/article","publishedAt":current.isoformat()}]}
    tools=ResearchTools(state)
    tools.fetch({"id":"source-for-chat","symbol":"AAPL","consent":True},News())
    chat=LocalChat(state)
    chat.ask(request("current-source",engine="llm",consent=True,contextConsent=True),lambda _:response({"summary":marker,"concerns":[]}))
    current+=timedelta(hours=7)
    assert tools.context("gekko")["items"]==[]
    sent=[]
    chat.ask(request("expired-source",engine="llm",consent=True,contextConsent=True),lambda p:sent.append(p) or response())
    content=sent[-1]["messages"][-1]["content"]
    assert json.loads(content)["recentConversation"]==[] and marker not in content


def test_consented_history_is_same_agent_question_independent_and_skips_legacy(tmp_path):
    state=PaperWorkspace(tmp_path/"paper.db");paid(state)
    memory=AgentMemory(state)
    for agent,text in (("gekko","Discuss currency fees first."),("gekko","Discuss returns patiently."),("owl","OTHER_AGENT_MARKER")):
        memory.action({"op":"add","version":memory.snapshot()["version"],"agent":agent,"text":text})
    chat=LocalChat(state)
    chat.ask(request("fee-question",question="Explain currency fees"))
    chat.ask(request("owl-question",agent="owl"))
    state.events.append(chat.stream,"CHAT_ANSWER_RECORDED",{
        "id":"legacy","agent":"gekko","question":"A previous question","summary":"LEGACY_PRIVATE_MARKER"},"legacy-chat")
    sent=[]
    chat.ask(request("return-question",question="Explain returns",engine="llm",consent=True,contextConsent=True),lambda p:sent.append(p) or response())
    content=sent[-1]["messages"][-1]["content"]
    recent=json.loads(content)["recentConversation"]
    assert len(recent)==1 and recent[0]["question"]=="Explain currency fees"
    assert "LEGACY_PRIVATE_MARKER" not in content and "OTHER_AGENT_MARKER" not in content
    chat.ask(request("follow-up",question="Explain position sizing",engine="llm",consent=True,contextConsent=True),lambda p:sent.append(p) or response())
    content=sent[-1]["messages"][-1]["content"]
    assert [item["question"] for item in json.loads(content)["recentConversation"]]==["Explain currency fees","Explain returns"]
    assert "LEGACY_PRIVATE_MARKER" not in content and "OTHER_AGENT_MARKER" not in content


def test_memory_change_discards_inflight_answer(tmp_path):
    state=PaperWorkspace(tmp_path/"paper.db");profile(state);paid(state)
    def transport(_):
        profile(state,style="More detail")
        return response()
    with pytest.raises(DeskBlocked,match="changed"):
        LocalChat(state).ask(request("drift",engine="llm",consent=True,contextConsent=True),transport)
    assert not LocalChat(state).snapshot()["items"]


def test_adjusting_request_limits_never_resets_counted_calls(tmp_path):
    state=PaperWorkspace(tmp_path/"paper.db");paid(state)
    llm=LocalLLM(state);llm.configure_limits({"version":0,"dailyLimit":1,"minuteLimit":1})
    chat=LocalChat(state);chat.ask(request("one",engine="llm",consent=True),lambda _:response())
    with pytest.raises(DeskBlocked,match="budget"):
        chat.ask(request("two-blocked",engine="llm",consent=True),lambda _:pytest.fail("Limit must block"))
    llm.configure_limits({"version":1,"dailyLimit":200,"minuteLimit":20})
    chat.ask(request("two-allowed",engine="llm",consent=True),lambda _:response())
    assert llm.snapshot()["requestsToday"]==2


def test_owl_cannot_use_an_ai_key_as_a_research_platform(tmp_path,monkeypatch):
    monkeypatch.setattr("gekko2.research_tools.openbb_available",lambda:False)
    state=PaperWorkspace(tmp_path/"paper.db");paid(state,"owl")
    with pytest.raises(DeskBlocked,match="research platform"):
        LocalChat(state).ask(request("missing-tool",agent="owl",engine="llm",consent=True,contextConsent=True),lambda _:pytest.fail("No platform"))
    assert not LocalLLM(state).snapshot()["requestsToday"]
