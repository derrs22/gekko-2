import json
from datetime import datetime, timezone
from datetime import timedelta
from unittest.mock import patch
import pytest

from gekko2.access_control import ActorContext, AuthorizationError
from gekko2.local_api import PaperWorkspace
from gekko2.local_chat import LocalChat
from gekko2.local_llm import LocalLLM
from gekko2.paper_desk import DeskBlocked
from tests.test_gekko2_paper_research import ready, run
from tests.test_gekko2_local_llm import response, request as explain_request


@pytest.fixture(autouse=True)
def installed_research_platform(monkeypatch):
    monkeypatch.setattr("gekko2.research_tools.openbb_available", lambda: True)


def request(ident="chat-one", **changes):
    return {"id": ident, "question": "Explain my portfolio", "engine": "python", "agent": "gekko", "consent": False, **changes}


def connect(state):
    for agent in ("gekko", "owl"):
        LocalLLM(state).connect({"agent":agent,"key": "fictional-model-secret", "model": "example/model:free", "freeConfirmed": True})


def test_python_guide_is_durable_read_only_and_does_not_need_a_key(tmp_path):
    state = ready(tmp_path)
    before = state.snapshot()["desk"]
    chat = LocalChat(state)
    chat.ask(request(), lambda _: pytest.fail("Python must not call a model"))
    chat.ask(request())
    assert len(chat.snapshot()["items"]) == 1
    item = chat.snapshot()["items"][0]
    assert "$10000" in item["summary"] and item["model"] == "Python guide"
    assert state.snapshot()["desk"] == before and not state.reviews()["items"]
    assert not LocalLLM(state).snapshot()["requestsToday"]
    assert LocalChat(PaperWorkspace(tmp_path / "research.db")).snapshot() == chat.snapshot()
    with pytest.raises(ValueError, match="reused"):
        chat.ask(request(question="changed"))
    state.actor = ActorContext("unknown")
    with pytest.raises(AuthorizationError):
        chat.ask(request("unauthorized"))


@pytest.mark.parametrize("change", [{"question":""}, {"question":"x"*1001}, {"agent":[]}, {"engine":"exec"}, {"consent":1}, {"id":"../bad"}])
def test_invalid_chat_requests_do_not_write(tmp_path, change):
    state = ready(tmp_path)
    with pytest.raises(ValueError):
        LocalChat(state).ask(request(**change))
    assert not LocalChat(state).snapshot()["items"]


def test_ai_consent_free_key_shared_budget_and_no_actions(tmp_path):
    state = ready(tmp_path); run(state); chat = LocalChat(state); calls = []
    with pytest.raises(DeskBlocked):
        chat.ask(request(engine="llm", consent=True))
    connect(state)
    with pytest.raises(DeskBlocked, match="Consent"):
        chat.ask(request(engine="llm"))
    body = request(engine="llm", consent=True)
    chat.ask(body, lambda payload: calls.append(payload) or response())
    chat.ask(body, lambda _: pytest.fail("Duplicate request must not call model"))
    assert len(calls) == 1 and LocalLLM(state).snapshot()["requestsToday"] == 1
    assert calls[0]["provider"]["max_price"] == {"prompt":0, "completion":0, "request":0}
    assert not calls[0]["provider"]["allow_fallbacks"] and "tools" not in calls[0]
    assert "fictional-model-secret" not in json.dumps(calls + chat.snapshot()["items"])
    assert not state.snapshot()["desk"]["proposals"] and not state.reviews()["items"]
    for n in range(11):
        state.events.append("local-llm-attempts", "EXPLANATION_RESERVED", {"id": str(n)}, f"fixture-attempt:{n}", occurred_at=datetime.now(timezone.utc))
    with pytest.raises(DeskBlocked, match="budget"):
        chat.ask(request("exhausted", engine="llm", consent=True), lambda _: pytest.fail("Budget must block"))
    with pytest.raises(DeskBlocked, match="budget"):
        LocalLLM(state).explain(explain_request(), lambda _: pytest.fail("Budget shared with explanations"))


def test_invalid_model_output_is_counted_never_retried_and_cools_explanations(tmp_path):
    state=ready(tmp_path); run(state); connect(state); chat=LocalChat(state)
    body=request(engine="llm", consent=True)
    with pytest.raises(DeskBlocked, match="validation"):
        chat.ask(body, lambda _: response({"summary":"Buy now", "concerns":[], "order":"buy"}))
    assert LocalLLM(state).snapshot()["requestsToday"] == 1 and not chat.snapshot()["items"]
    with pytest.raises(DeskBlocked, match="already counted"):
        chat.ask(body, lambda _: pytest.fail("No retry"))
    with pytest.raises(DeskBlocked, match="cooling"):
        LocalLLM(state).explain(explain_request(), lambda _: pytest.fail("Shared circuit"))


@pytest.mark.parametrize("change", ["connection", "evidence"])
def test_answer_is_discarded_if_workspace_or_connection_changes_in_flight(tmp_path, change):
    state=ready(tmp_path); connect(state); chat=LocalChat(state)
    def transport(_):
        if change == "connection":
            LocalLLM(state).connect({"agent":"gekko","key":"replacement", "model":"example/model:free", "freeConfirmed":True})
        else:
            state.save_library({"version":state.library()["version"], "selected":["breakout"]})
        return response()
    with pytest.raises(DeskBlocked, match="changed"):
        chat.ask(request(engine="llm", consent=True), transport)
    assert not chat.snapshot()["items"] and LocalLLM(state).snapshot()["requestsToday"] == 1


def test_chat_routes_all_five_agents_to_their_own_keys_and_models(tmp_path,monkeypatch):
    state=ready(tmp_path);chat=LocalChat(state);llm=LocalLLM(state);sent=[]
    agents=("gekko","hawk","owl","beaver","octopus")
    def provider(payload,key):
        sent.append((payload["model"],key));return response()
    monkeypatch.setattr("gekko2.local_chat.send",provider)
    for agent in agents:
        llm.connect({"agent":agent,"key":"fictional-chat-"+agent+"-key","model":"example/"+agent+":free","freeConfirmed":True})
        chat.ask(request("chat-"+agent,agent=agent,engine="llm",consent=True))
    assert sent==[("example/"+agent+":free","fictional-chat-"+agent+"-key") for agent in agents]
    assert {item["agent"] for item in chat.snapshot()["items"]}==set(agents)
    assert llm.snapshot()["requestsToday"]==5
    for agent in agents:
        key="fictional-chat-"+agent+"-key"
        assert key not in json.dumps(state.snapshot())
        assert key.encode() not in (tmp_path/"research.db").read_bytes()


def test_chat_cannot_borrow_another_agents_connection_and_python_still_works(tmp_path):
    state=ready(tmp_path);chat=LocalChat(state)
    LocalLLM(state).connect({"agent":"gekko","key":"fictional-gekko-only-key","model":"example/model:free","freeConfirmed":True})
    with pytest.raises(DeskBlocked):
        chat.ask(request(agent="owl",engine="llm",consent=True),lambda _:pytest.fail("Owl has no key"))
    chat.ask(request("owl-python",agent="owl"),lambda _:pytest.fail("Python does not need a model"))
    assert chat.snapshot()["items"][0]["engine"]=="python"
    assert LocalLLM(state).snapshot()["requestsToday"]==0


def test_rotating_a_different_agent_does_not_discard_a_valid_chat_answer(tmp_path):
    state=ready(tmp_path);connect(state);chat=LocalChat(state)
    def transport(_):
        LocalLLM(state).connect({"agent":"owl","key":"fictional-owl-replacement","model":"example/owl:free","freeConfirmed":True})
        return response()
    chat.ask(request(engine="llm",consent=True),transport)
    assert chat.snapshot()["items"][0]["agent"]=="gekko"
    assert chat.snapshot()["items"][0]["model"]=="example/model:free"


def test_five_keys_share_one_daily_budget_and_restart_cannot_reset_it(tmp_path):
    state=ready(tmp_path);chat=LocalChat(state);llm=LocalLLM(state)
    agents=("gekko","hawk","owl","beaver","octopus")
    for agent in agents:
        llm.connect({"agent":agent,"key":"fictional-budget-"+agent+"-key","model":"example/model:free","freeConfirmed":True})
    now=datetime.now(timezone.utc).replace(hour=12,minute=0,second=0,microsecond=0)
    class FixedClock(datetime):
        @classmethod
        def now(cls,tz=None):
            return now.astimezone(tz) if tz else now.replace(tzinfo=None)
    for n in range(39):
        state.events.append("local-llm-attempts","EXPLANATION_RESERVED",{"id":"old-"+str(n)},"old-budget:"+str(n),occurred_at=now-timedelta(minutes=2))
    with patch("gekko2.local_chat.datetime",FixedClock):
        chat.ask(request("last-free",engine="llm",consent=True),lambda _:response())
        for agent in agents:
            with pytest.raises(DeskBlocked,match="budget"):
                chat.ask(request("blocked-"+agent,agent=agent,engine="llm",consent=True),lambda _:pytest.fail("Another key must not bypass the budget"))
        restored=PaperWorkspace(tmp_path/"research.db")
        connect(restored)
        with pytest.raises(DeskBlocked,match="budget"):
            LocalChat(restored).ask(request("blocked-restart",engine="llm",consent=True),lambda _:pytest.fail("Restart must retain reserved attempts"))
    assert llm.snapshot()["requestsToday"]==40


def test_revoking_the_selected_chat_key_discards_response_and_retains_attempt(tmp_path):
    state=ready(tmp_path);connect(state);chat=LocalChat(state)
    def revoke(_):
        LocalLLM(state).connect({"agent":"gekko","key":"","model":"","freeConfirmed":False})
        return response()
    with pytest.raises(DeskBlocked,match="changed"):
        chat.ask(request(engine="llm",consent=True),revoke)
    assert not chat.snapshot()["items"] and LocalLLM(state).snapshot()["requestsToday"]==1
    connect(state)
    with pytest.raises(DeskBlocked,match="already counted"):
        chat.ask(request(engine="llm",consent=True),lambda _:pytest.fail("Revoked requests must not retry"))
