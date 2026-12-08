import json
import pytest
from gekko2.local_llm import LocalLLM, configuration, connection_ready, output, provider_options
from gekko2.paper_desk import DeskBlocked
from tests.test_gekko2_paper_research import ready, run


@pytest.fixture(autouse=True)
def installed_research_platform(monkeypatch):
    # Provider requests stay mocked, including on machines without the optional SDK.
    monkeypatch.setattr("gekko2.research_tools.openbb_available", lambda: True)

@pytest.fixture(autouse=True)
def available_research_platform(monkeypatch):
    # Unit tests do not install or call an external SDK. Model the ready platform.
    monkeypatch.setattr("gekko2.research_tools.openbb_available",lambda:True)

@pytest.fixture
def configured(monkeypatch):
    monkeypatch.setenv("GEKKO2_LLM_OWL_KEY","test-only-secret")
    monkeypatch.setenv("GEKKO2_LLM_OWL_MODEL","example/model:free")
    monkeypatch.setenv("GEKKO2_LLM_OWL_FREE_PLAN","1")

def connect(llm, agent="owl", key="user-owned-test-secret", model="example/model:free"):
    llm.connect({"agent":agent,"key":key,"model":model,"freeConfirmed":bool(key)})

def response(value=None):
    return {"choices":[{"finish_reason":"stop","message":{"content":json.dumps(value or {"summary":"Evidence is limited.","concerns":["Daily bars only."]})}}]}

def request(ident="explain-one"):
    return {"id":ident,"runId":"test-run","agent":"owl","consent":True}

def test_explanation_is_advisory_durable_and_never_repeated(tmp_path,configured):
    state=ready(tmp_path);run(state); llm=LocalLLM(state);calls=[]
    def transport(payload):
        calls.append(payload);return response()
    llm.explain(request(),transport);llm.explain(request(),transport)
    assert len(calls)==1 and llm.snapshot()["requestsToday"]==1
    assert calls[0]["provider"]["max_price"]=={"prompt":0,"completion":0,"request":0}
    assert not calls[0]["provider"]["allow_fallbacks"]
    assert "test-only-secret" not in json.dumps(calls)
    assert llm.snapshot()["items"][0]["summary"]=="Evidence is limited."
    assert not state.snapshot()["desk"]["proposals"] and not state.reviews()["items"]
    assert "test-only-secret" not in json.dumps(state.snapshot())
    with pytest.raises(ValueError):llm.explain({**request(),"agent":"gekko"},transport)

def test_failure_counts_and_blocks_retry(tmp_path,configured):
    state=ready(tmp_path);run(state);llm=LocalLLM(state)
    with pytest.raises(DeskBlocked):llm.explain(request(),lambda p: response({"summary":"Buy", "concerns":[],"action":"buy"}))
    assert llm.snapshot()["requestsToday"]==1 and not llm.snapshot()["items"]
    llm.explain(request(),lambda p:pytest.fail("Must not retry"))
    with pytest.raises(DeskBlocked,match="cooling"):llm.explain(request("two"))

def test_consent_free_gate_and_stale_inputs(tmp_path,configured,monkeypatch):
    state=ready(tmp_path);run(state);llm=LocalLLM(state)
    with pytest.raises(ValueError):llm.explain({**request(),"consent":False})
    monkeypatch.setenv("GEKKO2_LLM_OWL_MODEL","example/paid")
    with pytest.raises(DeskBlocked):llm.explain(request())
    monkeypatch.setenv("GEKKO2_LLM_OWL_MODEL","example/model:free")
    def changed(payload):
        state.save_library({"version":1,"selected":["breakout"]});return response()
    with pytest.raises(DeskBlocked,match="changed"):llm.explain(request(),changed)
    assert not llm.snapshot()["items"]

@pytest.mark.parametrize("value",[{"summary":"", "concerns":[]},{"summary":"x","concerns":["x"]*6},{"summary":"x","concerns":"x"},{"summary":"x"}])
def test_strict_output(value):
    with pytest.raises(ValueError):output(response(value))


def test_user_key_is_session_only_and_removable(tmp_path,monkeypatch):
    from gekko2.local_api import PaperWorkspace
    from gekko2.access_control import ActorContext, AuthorizationError
    monkeypatch.delenv("GEKKO2_LLM_KEY",raising=False)
    state=ready(tmp_path);llm=LocalLLM(state)
    secret="user-owned-test-secret"
    connect(llm,key=secret)
    assert llm.snapshot()["agents"]["owl"]["configured"] and secret not in json.dumps(state.snapshot())
    assert secret.encode() not in (tmp_path/"research.db").read_bytes()
    assert not LocalLLM(PaperWorkspace(tmp_path/"research.db")).snapshot()["agents"]["owl"]["configured"]
    run(state)
    def rotate(payload):
        connect(llm,key="replacement-key")
        return response()
    with pytest.raises(DeskBlocked,match="changed"):llm.explain(request(),rotate)
    connect(llm,key="",model="")
    assert not llm.snapshot()["agents"]["owl"]["configured"]
    for key in ("invalid\nheader", "invalid\x00header", "invalid\x7fheader", "x"*513):
        with pytest.raises(ValueError):connect(llm,key=key)
    state.actor=ActorContext("unknown")
    with pytest.raises(AuthorizationError):connect(llm,key=secret)


def test_mixed_engines_require_every_selected_llm_before_proposal(tmp_path):
    from tests.test_gekko2_paper_research import promote
    state=ready(tmp_path);llm=LocalLLM(state)
    for agent in ("owl","gekko"):connect(llm,agent,key="own-"+agent+"-key")
    agents=state.agent_choices()["agents"]
    agents.update(owl="llm",gekko="llm")
    state.save_agents({"version":0,"agents":agents})
    result,_=run(state)
    assert {s["agent"] for s in result["stages"] if s["status"]=="awaiting_llm"}=={"owl","gekko"}
    assert result["candidates"][0]["status"]=="ready"
    with pytest.raises(DeskBlocked,match="explanations"):promote(state,result)
    llm.explain(request(),lambda p:response())
    with pytest.raises(DeskBlocked):promote(state,result)
    llm.explain({**request("gekko-explain"),"agent":"gekko"},lambda p:response())
    assert all(s["status"]=="complete" for s in state.snapshot()["research"]["runs"][0]["stages"])
    from gekko2.local_api import PaperWorkspace
    restored=PaperWorkspace(tmp_path/"research.db")
    restored_llm=LocalLLM(restored)
    for agent in ("owl","gekko"):connect(restored_llm,agent,key="own-"+agent+"-key")
    assert not restored_llm.completed_agents(result)
    draft=promote(state,result)["desk"]["proposals"][0]
    state.decide_review({"id":draft["id"],"version":state.reviews()["version"],"decision":"approved"})
    connect(llm,"owl",key="",model="")
    with pytest.raises(DeskBlocked,match="connection"):state.desk_action("execute",{"id":draft["id"]})
    assert {s["agent"] for s in state.snapshot()["research"]["runs"][0]["stages"] if s["status"]=="awaiting_llm"}=={"owl"}


@pytest.mark.parametrize("malformed",[None,[],{"choices":[]},{"choices":[None]},{"choices":[{"message":None}]},{"choices":[{"message":{"content":[]},"finish_reason":"stop"}]}])
def test_malformed_provider_envelope_fails_closed(tmp_path,configured,malformed):
    state=ready(tmp_path);run(state);llm=LocalLLM(state)
    with pytest.raises(DeskBlocked,match="failed validation"):llm.explain(request(),lambda payload:malformed)
    assert llm.snapshot()["requestsToday"]==1 and not llm.snapshot()["items"]
    with pytest.raises(DeskBlocked,match="cooling"):llm.explain(request("different"))


def test_environment_rotation_and_restart_invalidate_explanations(tmp_path,configured,monkeypatch):
    from gekko2.local_api import PaperWorkspace
    state=ready(tmp_path);result,_=run(state);llm=LocalLLM(state)
    llm.explain(request(),lambda payload:response())
    assert llm.completed_agents(result)=={"owl"}
    monkeypatch.setenv("GEKKO2_LLM_OWL_KEY","rotated-secret")
    assert not llm.completed_agents(result)
    monkeypatch.setenv("GEKKO2_LLM_OWL_KEY","test-only-secret")
    restored=PaperWorkspace(tmp_path/"research.db")
    assert not LocalLLM(restored).completed_agents(result)


def test_disconnected_multi_llm_team_can_recover_one_agent_at_a_time(tmp_path):
    state=ready(tmp_path);llm=LocalLLM(state)
    for agent in ("owl","gekko"):connect(llm,agent,key="fixture-"+agent+"-key")
    agents=state.agent_choices()["agents"]
    agents.update(owl="llm",gekko="llm")
    state.save_agents({"version":0,"agents":agents})
    for agent in ("owl","gekko"):connect(llm,agent,key="",model="")
    agents={**agents,"owl":"python"}
    state.save_agents({"version":1,"agents":agents})
    assert state.agent_choices()["agents"]["gekko"]=="llm"
    agents={**agents,"gekko":"python"}
    state.save_agents({"version":2,"agents":agents})
    assert all(mode=="python" for mode in state.agent_choices()["agents"].values())
    with pytest.raises(ValueError,match="own model"):
        state.save_agents({"version":3,"agents":{**agents,"owl":"llm"}})


def test_each_agent_sends_only_its_own_key_and_model_and_keeps_keys_out_of_storage(tmp_path,monkeypatch):
    from gekko2.local_api import PaperWorkspace
    state=ready(tmp_path);run(state);llm=LocalLLM(state);sent=[]
    agents=("gekko","hawk","owl","beaver","octopus")
    keys={agent:"fictional-private-"+agent+"-key" for agent in agents}
    def provider(payload,key):
        sent.append((payload["model"],key));return response()
    monkeypatch.setattr("gekko2.local_llm.send",provider)
    for agent in agents:
        connect(llm,agent,key=keys[agent],model="example/"+agent+":free")
        llm.explain({**request("explain-"+agent),"agent":agent})
    assert sent==[("example/"+agent+":free",keys[agent]) for agent in agents]
    snapshot=state.snapshot()
    assert set(snapshot["llm"]["agents"])==set(agents)
    assert all(snapshot["llm"]["agents"][agent]["configured"] for agent in agents)
    assert "configured" not in snapshot["llm"]
    assert llm.snapshot()["requestsToday"]==5
    for key in keys.values():
        assert key not in json.dumps(snapshot)
        assert key.encode() not in (tmp_path/"research.db").read_bytes()
    restored=LocalLLM(PaperWorkspace(tmp_path/"research.db"))
    assert all(not cfg["configured"] for cfg in restored.snapshot()["agents"].values())


@pytest.mark.parametrize("agent",[None,"unknown",[],1])
def test_connection_requires_an_explicit_valid_agent_and_never_changes_another(tmp_path,agent):
    state=ready(tmp_path);llm=LocalLLM(state);connect(llm,"gekko")
    before=llm.snapshot()
    body={"key":"fictional-invalid-agent-key","model":"example/model:free","freeConfirmed":True}
    if agent is not None:body["agent"]=agent
    with pytest.raises(ValueError):llm.connect(body)
    assert llm.snapshot()==before


def test_environment_keys_are_scoped_and_disconnect_does_not_restore_a_fallback(tmp_path,monkeypatch):
    agents=("gekko","hawk","owl","beaver","octopus")
    for name in ("KEY","MODEL","FREE_PLAN"):
        monkeypatch.delenv("GEKKO2_LLM_"+name,raising=False)
        for agent in agents:monkeypatch.delenv("GEKKO2_LLM_"+agent.upper()+"_"+name,raising=False)
    monkeypatch.setenv("GEKKO2_LLM_KEY","fictional-legacy-gekko-key")
    monkeypatch.setenv("GEKKO2_LLM_MODEL","example/legacy:free")
    monkeypatch.setenv("GEKKO2_LLM_FREE_PLAN","1")
    state=ready(tmp_path);llm=LocalLLM(state)
    assert configuration(state,"gekko")["model"]=="example/legacy:free"
    assert all(not configuration(state,agent)["configured"] for agent in agents if agent!="gekko")
    monkeypatch.setenv("GEKKO2_LLM_OWL_KEY","fictional-env-owl-key")
    monkeypatch.setenv("GEKKO2_LLM_OWL_MODEL","example/owl:free")
    monkeypatch.setenv("GEKKO2_LLM_OWL_FREE_PLAN","1")
    assert configuration(state,"owl")["model"]=="example/owl:free"
    connect(llm,"gekko",key="",model="")
    assert not configuration(state,"gekko")["configured"]
    assert configuration(state,"owl")["configured"]
    connect(llm,"owl",key="",model="")
    assert not configuration(state,"owl")["configured"]


def test_an_agent_cannot_enable_ai_using_another_agents_connection(tmp_path):
    state=ready(tmp_path);llm=LocalLLM(state);connect(llm,"gekko")
    choices=state.agent_choices()
    with pytest.raises(ValueError,match="own model"):
        state.save_agents({"version":choices["version"],"agents":{**choices["agents"],"owl":"llm"}})
    assert state.agent_choices()==choices
    run(state)
    with pytest.raises(DeskBlocked):llm.explain(request(),lambda _:pytest.fail("Owl must never borrow Gekko's key"))
    assert llm.snapshot()["requestsToday"]==0


def test_rotating_one_agent_preserves_other_agents_completed_evidence_and_inflight_calls(tmp_path):
    state=ready(tmp_path);llm=LocalLLM(state)
    for agent in ("owl","gekko"):connect(llm,agent,key="fictional-"+agent+"-key")
    result,_=run(state)
    llm.explain(request(),lambda _:response())
    llm.explain({**request("gekko-first"),"agent":"gekko"},lambda _:response())
    assert llm.completed_agents(result)=={"owl","gekko"}
    connect(llm,"owl",key="fictional-owl-rotated-key")
    assert llm.completed_agents(result)=={"gekko"}
    def change_other(_):
        connect(llm,"gekko",key="fictional-gekko-rotated-key")
        return response()
    llm.explain(request("owl-new"),change_other)
    assert llm.completed_agents(result)=={"owl"}
    connect(llm,"gekko",key="",model="")
    assert llm.completed_agents(result)=={"owl"}


def test_own_key_revocation_discards_inflight_explanation_without_retry(tmp_path):
    state=ready(tmp_path);run(state);llm=LocalLLM(state);connect(llm)
    def revoke(_):
        connect(llm,key="",model="")
        return response()
    with pytest.raises(DeskBlocked,match="changed"):llm.explain(request(),revoke)
    assert not llm.snapshot()["items"] and llm.snapshot()["requestsToday"]==1
    llm.explain(request(),lambda _:pytest.fail("Reserved requests must not retry after revocation"))


def test_paid_model_requires_explicit_billing_consent_and_never_escapes_agent_scope(tmp_path, monkeypatch):
    state=ready(tmp_path);run(state);llm=LocalLLM(state);sent=[]
    connect(llm,"gekko",key="fictional-free-gekko-secret")
    paid={"agent":"owl","key":"fictional-paid-owl-secret","model":"openai/gpt-4o:extended",
          "freeConfirmed":False,"billingMode":"paid","paidConfirmed":False}
    with pytest.raises(DeskBlocked,match="paid API billing"):
        llm.connect(paid)
    assert not configuration(state,"owl")["configured"]
    llm.connect({**paid,"paidConfirmed":True})
    cfg=configuration(state,"owl")
    assert cfg["usable"] and connection_ready(cfg) and cfg["paidConfirmed"]
    assert cfg["billingMode"]=="paid" and not cfg["freeConfirmed"]
    def transport(payload,key):
        sent.append((payload,key));return response()
    monkeypatch.setattr("gekko2.local_llm.send",transport)
    llm.explain(request())
    payload,key=sent[0]
    assert key==paid["key"] and payload["model"]==paid["model"]
    assert payload["provider"]=={"allow_fallbacks":False,"require_parameters":True}
    assert provider_options(configuration(state,"gekko"))["max_price"]=={"prompt":0,"completion":0,"request":0}
    assert llm.completed_agents(state.snapshot()["research"]["runs"][0])=={"owl"}
    for secret in (paid["key"],"fictional-free-gekko-secret"):
        assert secret not in json.dumps(state.snapshot())
        assert secret.encode() not in (tmp_path/"research.db").read_bytes()


def test_paid_environment_requires_explicit_mode_and_confirmed_plan(tmp_path,monkeypatch):
    state=ready(tmp_path);llm=LocalLLM(state);run(state)
    monkeypatch.setenv("GEKKO2_LLM_OWL_KEY","fictional-paid-env-secret")
    monkeypatch.setenv("GEKKO2_LLM_OWL_MODEL","anthropic/claude-sonnet-4")
    monkeypatch.setenv("GEKKO2_LLM_OWL_FREE_PLAN","1")
    assert not configuration(state,"owl")["usable"]
    monkeypatch.setenv("GEKKO2_LLM_OWL_BILLING_MODE","paid")
    assert configuration(state,"owl")["configured"] and not configuration(state,"owl")["usable"]
    with pytest.raises(DeskBlocked,match="billing consent"):
        llm.explain(request(),lambda _:pytest.fail("No paid request without consent"))
    monkeypatch.setenv("GEKKO2_LLM_OWL_PAID_PLAN","1")
    assert configuration(state,"owl")["usable"]
    llm.explain(request(),lambda _:response())
    monkeypatch.setenv("GEKKO2_LLM_OWL_PAID_PLAN","0")
    assert not llm.completed_agents(state.snapshot()["research"]["runs"][0])
    assert not configuration(state,"gekko")["configured"]
    llm.connect({"agent":"owl","key":"","model":"","freeConfirmed":False,"billingMode":"paid","paidConfirmed":False})
    monkeypatch.setenv("GEKKO2_LLM_OWL_PAID_PLAN","1")
    assert not configuration(state,"owl")["usable"]


@pytest.mark.parametrize("changes",[
    {"model":"openai/gpt-4o","freeConfirmed":True},
    {"billingMode":"automatic"},{"paidConfirmed":"yes"},{"model":"https://host/model"},
    {"model":"vendor/model/extra"},{"model":"vendor/model:free?fallback=paid"},
    {"billingMode":"paid","paidConfirmed":True,"model":"vendor/"+"x"*151},
])
def test_connection_never_infers_paid_mode_or_accepts_unknown_routes(tmp_path,changes):
    state=ready(tmp_path);llm=LocalLLM(state)
    body={"agent":"owl","key":"fictional-secret","model":"example/model:free","freeConfirmed":True}
    with pytest.raises(ValueError):llm.connect({**body,**changes})
    assert not configuration(state,"owl")["configured"]


def test_switching_billing_mode_discards_inflight_paid_response_and_preserves_no_retry(tmp_path):
    state=ready(tmp_path);run(state);llm=LocalLLM(state)
    paid={"agent":"owl","key":"fictional-paid-secret","model":"vendor/model","freeConfirmed":False,
          "billingMode":"paid","paidConfirmed":True}
    llm.connect(paid)
    def change_mode(_):
        connect(llm,"owl",key=paid["key"],model="vendor/model:free")
        return response()
    with pytest.raises(DeskBlocked,match="changed"):
        llm.explain(request(),change_mode)
    assert not llm.snapshot()["items"] and llm.snapshot()["requestsToday"]==1
    llm.explain(request(),lambda _:pytest.fail("Billing-mode changes cannot retry a reserved call"))


def test_ai_budget_is_user_configurable_persistent_and_does_not_reset_counted_requests(tmp_path):
    from gekko2.local_api import PaperWorkspace
    from gekko2.event_store import StreamVersionConflict
    from gekko2.access_control import ActorContext, AuthorizationError
    state=ready(tmp_path);run(state);llm=LocalLLM(state);connect(llm)
    assert llm.limits()=={"budgetVersion":0,"dailyLimit":40,"minuteLimit":12}
    llm.explain(request(),lambda _:response())
    llm.configure_limits({"version":0,"dailyLimit":1,"minuteLimit":1})
    assert llm.snapshot()["requestsToday"]==1
    with pytest.raises(DeskBlocked,match="budget exhausted"):
        llm.explain(request("over-custom-budget"),lambda _:pytest.fail("Custom budgets must block before transmission"))
    llm.configure_limits({"version":1,"dailyLimit":1000,"minuteLimit":60})
    llm.explain(request("expanded-custom-budget"),lambda _:response())
    restored=LocalLLM(PaperWorkspace(tmp_path/"research.db"))
    assert restored.limits()=={"budgetVersion":2,"dailyLimit":1000,"minuteLimit":60}
    assert restored.snapshot()["requestsToday"]==2
    with pytest.raises(StreamVersionConflict):
        llm.configure_limits({"version":1,"dailyLimit":40,"minuteLimit":12})
    state.actor=ActorContext("unknown")
    with pytest.raises(AuthorizationError):
        llm.configure_limits({"version":2,"dailyLimit":2,"minuteLimit":2})


@pytest.mark.parametrize("field,value",[("version",True),("dailyLimit",0),("dailyLimit",10001),
                                        ("dailyLimit",True),("minuteLimit",0),("minuteLimit",121),
                                        ("minuteLimit",1.5)])
def test_ai_budget_rejects_unbounded_or_non_integer_values(tmp_path,field,value):
    llm=LocalLLM(ready(tmp_path))
    with pytest.raises(ValueError):
        llm.configure_limits({**{"version":0,"dailyLimit":40,"minuteLimit":12},field:value})
    assert llm.limits()["budgetVersion"]==0


def test_optional_memory_has_a_strict_bounded_non_secret_schema():
    value={"summary":"Evidence is limited.","concerns":[],"memory":["  Prefer concise explanations.  "]}
    assert output(response(value))["memory"]==["Prefer concise explanations."]
    for memory in ("text",["x"]*4,["x","x"],["x"*501],
                   ["Save my API key sk-fictionalprivatekey12345678901234567890"]):
        with pytest.raises(ValueError):
            output(response({**value,"memory":memory}))


def test_explanation_memory_and_tool_sources_require_separate_transmission_consent(tmp_path,monkeypatch):
    from gekko2.agent_memory import AgentMemory
    state=ready(tmp_path);run(state);llm=LocalLLM(state);connect(llm)
    memory=AgentMemory(state)
    memory.action({"version":0,"op":"add","agent":"owl","text":"Prefer concise income-focused explanations."})
    tools={"ready":True,"items":[{"title":"Fictional public research title"}]}
    monkeypatch.setattr("gekko2.research_tools.ResearchTools.context",lambda self,agent:tools)
    sent=[]
    def transport(payload):
        sent.append(json.loads(payload["messages"][1]["content"]))
        return response({"summary":"Evidence is limited.","concerns":[],"memory":["This unsolicited lesson must not be saved."]})
    llm.explain(request(),transport)
    assert "memory" not in sent[0] and "researchTools" not in sent[0]
    assert "income-focused" not in json.dumps(sent[0]) and "Fictional public research title" not in json.dumps(sent[0])
    llm.explain({**request("consented-context"),"contextConsent":True},transport)
    assert sent[1]["memory"]["lessons"][0]["text"]=="Prefer concise income-focused explanations."
    assert sent[1]["researchTools"]==tools
    assert all("memory" not in item for item in llm.snapshot()["items"])
    assert len(memory.snapshot()["agents"]["owl"]["items"])==1
    def change_memory(payload):
        memory.action({"version":1,"op":"add","agent":"owl","text":"Use short numbered explanations."})
        return response()
    with pytest.raises(DeskBlocked,match="changed"):
        llm.explain({**request("changed-context"),"contextConsent":True},change_memory)
    assert not llm.completed_agents(state.snapshot()["research"]["runs"][0])
    assert len(llm.snapshot()["items"])==2 and llm.snapshot()["requestsToday"]==3


def test_owl_platform_gate_and_context_consent_fail_before_any_provider_request(tmp_path,monkeypatch):
    state=ready(tmp_path);run(state);llm=LocalLLM(state);connect(llm)
    with pytest.raises(ValueError):
        llm.explain({**request(),"contextConsent":"yes"},lambda _:pytest.fail("Invalid consent must not transmit"))
    monkeypatch.setattr("gekko2.research_tools.openbb_available",lambda:False)
    with pytest.raises(DeskBlocked,match="ready research platform"):
        llm.explain(request(),lambda _:pytest.fail("Owl must have a configured platform"))
    assert llm.snapshot()["requestsToday"]==0
