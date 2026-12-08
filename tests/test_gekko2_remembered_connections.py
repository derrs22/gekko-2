"""Connection lifecycle on disposable workspaces, with no external requests."""
import json
import os

import pytest

from gekko2.access_control import ActorContext, AuthorizationError, WorkspaceRole
from gekko2.local_api import PaperWorkspace
from gekko2.local_credentials import CredentialVault, VaultError
from gekko2.local_history import LocalHistory
from gekko2.local_llm import configuration, credentials
from gekko2.paper_desk import DeskBlocked
from tests.test_gekko2_local_credentials import FakeProtector


@pytest.fixture(autouse=True)
def isolated_connections(monkeypatch):
    for name in list(os.environ):
        if name.startswith("GEKKO2_"):
            monkeypatch.delenv(name)
    monkeypatch.setattr("gekko2.local_api.CredentialVault", lambda path, **kwargs:
                        CredentialVault(path, protector=FakeProtector(), **kwargs))
    monkeypatch.setattr("gekko2.research_tools.openbb_available", lambda: True)

    def no_request(*args, **kwargs):
        pytest.fail("Remembering/restoring connections must never call a provider")

    monkeypatch.setattr("gekko2.local_history.AlpacaHistoryTransport.request", no_request)
    monkeypatch.setattr("gekko2.research_tools.ResearchTransport.request", no_request)
    monkeypatch.setattr("gekko2.research_tools.OpenBBTransport.fetch", no_request)
    monkeypatch.setattr("gekko2.local_llm.send", no_request)


def ai(agent="owl", *, key=None, remember=True, paid=False):
    return {"agent": agent, "key": key if key is not None else "dummy-key-" + agent,
            "model": "example/paid-model" if paid else "example/model:free",
            "freeConfirmed": not paid, "billingMode": "paid" if paid else "free",
            "paidConfirmed": paid, "remember": remember}


def history(*, remember=True, key="dummy-alpaca-key", secret="dummy-alpaca-secret"):
    return {"key": key, "secret": secret, "freeConfirmed": bool(key), "remember": remember}


def test_restart_restores_all_five_independent_ai_and_data_configs_without_requests_or_secret_leaks(tmp_path):
    path = tmp_path / "paper.db"
    state = PaperWorkspace(path)
    for agent in ("gekko", "hawk", "owl", "beaver", "octopus"):
        state.connect_llm(ai(agent, paid=agent == "owl"))
    state.connect_history(history())
    state.tool_action("connect", {"provider": "finnhub", "key": "dummy-finnhub-key", "confirmed": True, "remember": True})
    old_revision = configuration(state, "owl")["revision"]
    reopened = PaperWorkspace(path)
    for agent in ("gekko", "hawk", "owl", "beaver", "octopus"):
        assert credentials(reopened, agent)["key"] == "dummy-key-" + agent
        assert configuration(reopened, agent)["usable"]
    assert configuration(reopened, "owl")["paidConfirmed"]
    assert configuration(reopened, "owl")["revision"] != old_revision
    assert LocalHistory(reopened).connection()["key"] == "dummy-alpaca-key"
    assert LocalHistory(reopened).snapshot()["freePlanConfirmed"]
    assert reopened.research_connections["finnhub"]["key"] == "dummy-finnhub-key"
    snapshot = reopened.snapshot()
    serialized = json.dumps(snapshot)
    for sensitive in ("dummy-key-", "dummy-alpaca-key", "dummy-alpaca-secret", "dummy-finnhub-key"):
        assert sensitive not in serialized and sensitive.encode() not in path.read_bytes()
        assert sensitive.encode() not in reopened.credential_vault.path.read_bytes()
    assert not snapshot["credentialStorage"]["restoreError"]
    assert len(snapshot["credentialStorage"]["rememberedSlots"]) == 7
    assert snapshot["llm"]["requestsToday"] == 0
    assert not reopened.events.load("local-alpaca-history-attempts")
    assert not reopened.events.load("local-research-tool-attempts")


def test_session_only_remains_available_and_does_not_restore(tmp_path):
    path = tmp_path / "paper.db"
    state = PaperWorkspace(path)
    state.connect_llm(ai(remember=False))
    state.connect_history(history(remember=False))
    assert configuration(state, "owl")["usable"] and LocalHistory(state).snapshot()["configured"]
    assert not state.credential_vault.path.exists()
    reopened = PaperWorkspace(path)
    assert not configuration(reopened, "owl")["configured"]
    assert not LocalHistory(reopened).snapshot()["configured"]


def test_selecting_session_only_removes_previously_remembered_key(tmp_path):
    path = tmp_path / "paper.db"
    state = PaperWorkspace(path)
    state.connect_llm(ai(key="old-remembered-key"))
    state.connect_history(history())
    state.connect_llm(ai(key="new-session-key", remember=False))
    state.connect_history(history(key="new-session-alpaca", remember=False))
    assert credentials(state, "owl")["key"] == "new-session-key"
    assert not state.credential_vault.path.exists()
    reopened = PaperWorkspace(path)
    assert not configuration(reopened, "owl")["configured"]
    assert not LocalHistory(reopened).snapshot()["configured"]


def test_revoking_one_agent_removes_saved_key_without_changing_other_agents(tmp_path):
    path = tmp_path / "paper.db"
    state = PaperWorkspace(path)
    state.connect_llm(ai("owl"))
    state.connect_llm(ai("hawk"))
    state.connect_history(history())
    state.connect_llm({**ai("owl", key=""), "model": "", "freeConfirmed": False})
    state.connect_history(history(key="", secret=""))
    reopened = PaperWorkspace(path)
    assert not configuration(reopened, "owl")["configured"]
    assert configuration(reopened, "hawk")["usable"]
    assert not LocalHistory(reopened).snapshot()["configured"]
    assert reopened.credential_vault.status()["rememberedSlots"] == ["ai:hawk"]


def test_forget_all_and_restart_do_not_restore_ai_or_alpaca(tmp_path):
    path = tmp_path / "paper.db"
    state = PaperWorkspace(path)
    state.connect_llm(ai())
    state.connect_history(history())
    state.tool_action("connect", {"provider": "alpaca", "key": "dummy-news-key", "secret": "dummy-news-secret", "confirmed": True, "remember": True})
    result = state.forget_connections({"confirm": True})
    assert not result["credentialStorage"]["rememberedSlots"]
    assert not configuration(state, "owl")["configured"] and not LocalHistory(state).snapshot()["configured"]
    assert not state.credential_vault.path.exists()
    reopened = PaperWorkspace(path)
    assert not configuration(reopened, "owl")["configured"] and not LocalHistory(reopened).snapshot()["configured"]
    assert not reopened.snapshot()["researchTools"]["connections"]["alpaca"]["configured"]


def test_forget_does_not_silently_borrow_environment_credentials(tmp_path, monkeypatch):
    path = tmp_path / "paper.db"
    monkeypatch.setenv("GEKKO2_LLM_OWL_KEY", "environment-owl-key")
    monkeypatch.setenv("GEKKO2_LLM_OWL_MODEL", "example/model:free")
    monkeypatch.setenv("GEKKO2_LLM_OWL_FREE_PLAN", "1")
    monkeypatch.setenv("GEKKO2_ALPACA_DATA_KEY", "environment-alpaca-key")
    monkeypatch.setenv("GEKKO2_ALPACA_DATA_SECRET", "environment-alpaca-secret")
    monkeypatch.setenv("GEKKO2_ALPACA_DATA_FREE_PLAN", "1")
    state = PaperWorkspace(path)
    state.connect_llm(ai())
    state.connect_history(history())
    state.forget_connections({"confirm": True})
    assert not configuration(state, "owl")["configured"]
    assert not LocalHistory(state).snapshot()["configured"]
    reopened = PaperWorkspace(path)
    assert not configuration(reopened, "owl")["configured"]
    assert not LocalHistory(reopened).snapshot()["configured"]


@pytest.mark.parametrize("body", [
    {**ai(), "remember": "true"}, {**ai(), "remember": 1},
    {**ai(), "freeConfirmed": False}, {**ai(paid=True), "paidConfirmed": False},
    {**ai(), "freeConfirmed": 1},
], ids=["remember-string", "remember-number", "free-unconfirmed", "paid-unconfirmed", "consent-number"])
def test_ai_remember_requires_valid_consent_and_boolean_opt_in(tmp_path, body):
    state = PaperWorkspace(tmp_path / "paper.db")
    with pytest.raises((ValueError, DeskBlocked)):
        state.connect_llm(body)
    assert not state.credential_vault.path.exists()
    assert not configuration(state, "owl")["configured"]


@pytest.mark.parametrize("body", [{}, {"confirm": False}, {"confirm": 1}, {"confirm": True, "extra": True}])
def test_forget_requires_exact_explicit_confirmation(tmp_path, body):
    state = PaperWorkspace(tmp_path / "paper.db")
    state.connect_llm(ai())
    with pytest.raises(ValueError):
        state.forget_connections(body)
    assert state.credential_vault.path.exists() and configuration(state, "owl")["usable"]


def test_membership_blocks_key_saving_and_forgetting(tmp_path):
    state = PaperWorkspace(tmp_path / "paper.db")
    state.connect_llm(ai())
    ciphertext = state.credential_vault.path.read_bytes()
    state.members.grant(state.actor, state.workspace, "viewer", WorkspaceRole.VIEWER)
    state.actor = ActorContext("viewer")
    for operation in (lambda: state.connect_llm(ai("hawk")), lambda: state.forget_connections({"confirm": True})):
        with pytest.raises(AuthorizationError):
            operation()
    assert state.credential_vault.path.read_bytes() == ciphertext


def test_workspace_namespaces_cannot_restore_or_forget_each_others_keys(tmp_path):
    path = tmp_path / "paper.db"
    first = PaperWorkspace(path, workspace="first")
    second = PaperWorkspace(path, workspace="second")
    first.connect_llm(ai(key="first-workspace-key"))
    second.connect_llm(ai(key="second-workspace-key"))
    first.forget_connections({"confirm": True})
    assert not configuration(PaperWorkspace(path, workspace="first"), "owl")["configured"]
    assert credentials(PaperWorkspace(path, workspace="second"), "owl")["key"] == "second-workspace-key"


def test_invalid_saved_agent_consent_does_not_restore(tmp_path):
    path = tmp_path / "paper.db"
    state = PaperWorkspace(path)
    state.connect_llm(ai())
    state.credential_vault.save("ai:owl", {key: value for key, value in ai().items() if key != "remember"} | {"freeConfirmed": False})
    reopened = PaperWorkspace(path)
    assert not configuration(reopened, "owl")["configured"]
    assert reopened.snapshot()["credentialStorage"]["restoreError"]


def test_corrupt_saved_credentials_can_be_forgotten_without_loading_them(tmp_path):
    path = tmp_path / "paper.db"
    state = PaperWorkspace(path)
    state.credential_vault.path.write_bytes(b"not valid protected data")
    reopened = PaperWorkspace(path)
    assert reopened.snapshot()["credentialStorage"]["error"]
    assert not configuration(reopened, "owl")["configured"]
    reopened.forget_connections({"confirm": True})
    assert not reopened.credential_vault.path.exists()
    assert not PaperWorkspace(path).snapshot()["credentialStorage"]["error"]


@pytest.mark.parametrize("remember", [False, True], ids=["failed-removal", "failed-replacement"])
def test_failed_persistence_does_not_resurrect_an_older_key_on_restart(tmp_path, monkeypatch, remember):
    path = tmp_path / "paper.db"
    state = PaperWorkspace(path)
    state.connect_llm(ai(key="old-saved-key"))
    previous = state.credential_vault.path.read_bytes()

    def fail(*args, **kwargs):
        raise VaultError("Simulated encrypted storage is not writable")

    monkeypatch.setattr(state.credential_vault, "save" if remember else "remove", fail)
    result = state.connect_llm(ai(key="new-session-key", remember=remember))
    assert credentials(state, "owl")["key"] == "new-session-key"
    assert result["credentialStorage"]["restoreError"]
    assert state.credential_vault.path.read_bytes() == previous
    reopened = PaperWorkspace(path)
    assert not configuration(reopened, "owl")["configured"]
    assert "old-saved-key" not in json.dumps(reopened.snapshot())


def test_forget_storage_failure_still_revokes_in_memory_and_on_restart(tmp_path, monkeypatch):
    path = tmp_path / "paper.db"
    state = PaperWorkspace(path)
    state.connect_llm(ai())
    state.connect_history(history())

    def fail():
        raise VaultError("Simulated delete failure")

    monkeypatch.setattr(state.credential_vault, "clear", fail)
    # The endpoint may return a warning or a controlled error; neither may reactivate a key.
    try:
        result = state.forget_connections({"confirm": True})
    except (VaultError, DeskBlocked):
        result = state.snapshot()
    assert not configuration(state, "owl")["configured"]
    assert not LocalHistory(state).snapshot()["configured"]
    assert result["credentialStorage"]["restoreError"]
    reopened = PaperWorkspace(path)
    assert not configuration(reopened, "owl")["configured"]
    assert not LocalHistory(reopened).snapshot()["configured"]


def test_explicit_reconnect_after_forget_reenables_only_that_connection(tmp_path):
    path = tmp_path / "paper.db"
    state = PaperWorkspace(path)
    state.connect_llm(ai("owl"))
    state.connect_llm(ai("hawk"))
    state.connect_history(history())
    state.forget_connections({"confirm": True})
    state.connect_llm(ai("owl", key="newly-approved-owl-key"))
    reopened = PaperWorkspace(path)
    assert credentials(reopened, "owl")["key"] == "newly-approved-owl-key"
    assert configuration(reopened, "owl")["usable"]
    assert not configuration(reopened, "hawk")["configured"]
    assert not LocalHistory(reopened).snapshot()["configured"]


def test_workspace_and_user_names_are_unambiguous_vault_namespaces(tmp_path):
    path = tmp_path / "paper.db"
    first = PaperWorkspace(path, workspace="first:second", user="owner")
    second = PaperWorkspace(path, workspace="first", user="second:owner")
    assert first.credential_vault.path != second.credential_vault.path
    first.connect_llm(ai(key="first-identity-key"))
    second.connect_llm(ai(key="second-identity-key"))
    assert credentials(PaperWorkspace(path, workspace="first:second", user="owner"), "owl")["key"] == "first-identity-key"
    assert credentials(PaperWorkspace(path, workspace="first", user="second:owner"), "owl")["key"] == "second-identity-key"


@pytest.mark.parametrize("failure", ["invalid-saved", "corrupt-saved", "session-only"])
def test_explicit_connection_never_falls_back_to_an_environment_key_on_restart(tmp_path, monkeypatch, failure):
    path = tmp_path / "paper.db"
    monkeypatch.setenv("GEKKO2_LLM_OWL_KEY", "different-environment-key")
    monkeypatch.setenv("GEKKO2_LLM_OWL_MODEL", "example/model:free")
    monkeypatch.setenv("GEKKO2_LLM_OWL_FREE_PLAN", "1")
    monkeypatch.setenv("GEKKO2_ALPACA_DATA_KEY", "different-environment-alpaca")
    monkeypatch.setenv("GEKKO2_ALPACA_DATA_SECRET", "different-environment-secret")
    monkeypatch.setenv("GEKKO2_ALPACA_DATA_FREE_PLAN", "1")
    state = PaperWorkspace(path)
    state.connect_llm(ai(remember=failure != "session-only"))
    state.connect_history(history(remember=failure != "session-only"))
    if failure == "invalid-saved":
        state.credential_vault.save("ai:owl", {key: value for key, value in ai().items() if key != "remember"} | {"freeConfirmed": False})
        state.credential_vault.save("alpaca-history", {"key": "saved-alpaca", "secret": "saved-secret", "freeConfirmed": False})
    elif failure == "corrupt-saved":
        state.credential_vault.path.write_bytes(b"invalid encrypted file")
    reopened = PaperWorkspace(path)
    assert not configuration(reopened, "owl")["configured"]
    assert not LocalHistory(reopened).snapshot()["configured"]


def test_keyless_openbb_does_not_become_disabled_by_credential_remember_logic(tmp_path):
    path = tmp_path / "paper.db"
    state = PaperWorkspace(path)
    state.tool_action("connect", {"provider": "openbb", "key": "", "confirmed": True, "remember": False})
    assert state.snapshot()["researchTools"]["connections"]["openbb"]["configured"]
    reopened = PaperWorkspace(path)
    assert reopened.snapshot()["researchTools"]["connections"]["openbb"]["configured"]
    assert not reopened.credential_vault.status()["rememberedSlots"]


def test_unavailable_protection_rejects_remembering_without_blocking_session_use(tmp_path, monkeypatch):
    def unavailable(path, **kwargs):
        result = CredentialVault(path, protector=FakeProtector(), **kwargs)
        result._protector = None
        return result

    monkeypatch.setattr("gekko2.local_api.CredentialVault", unavailable)
    state = PaperWorkspace(tmp_path / "paper.db")
    with pytest.raises(DeskBlocked, match="storage is unavailable"):
        state.connect_llm(ai())
    assert not configuration(state, "owl")["configured"]
    result = state.connect_llm(ai(remember=False))
    assert configuration(state, "owl")["usable"]
    assert not result["credentialStorage"]["available"]
    assert not state.credential_vault.path.exists()


def test_remember_current_session_accounts_requires_no_key_reentry_or_revision_change(tmp_path):
    from gekko2.research_tools import ResearchTools

    path = tmp_path / "paper.db"
    state = PaperWorkspace(path)
    state.connect_llm(ai("owl", remember=False, paid=True))
    state.connect_history(history(remember=False))
    state.tool_action("connect", {"provider": "finnhub", "key": "dummy-news-key", "confirmed": True, "remember": False})
    before = (configuration(state, "owl")["revision"], LocalHistory(state).connection()["revision"], ResearchTools(state).snapshot()["revision"])
    for slot in ("ai:owl", "alpaca-history", "research:finnhub"):
        result = state.remember_connection({"slot": slot})
        assert slot in result["credentialStorage"]["rememberedSlots"]
        assert "dummy-" not in json.dumps(result)
    after = (configuration(state, "owl")["revision"], LocalHistory(state).connection()["revision"], ResearchTools(state).snapshot()["revision"])
    assert after == before
    assert not state.events.load("local-alpaca-history-attempts")
    assert not state.events.load("local-research-tool-attempts")
    assert not state.events.load("local-llm-attempts")
    reopened = PaperWorkspace(path)
    assert credentials(reopened, "owl")["key"] == "dummy-key-owl"
    assert configuration(reopened, "owl")["paidConfirmed"]
    assert LocalHistory(reopened).connection()["key"] == "dummy-alpaca-key"
    assert reopened.research_connections["finnhub"]["key"] == "dummy-news-key"


@pytest.mark.parametrize("body", [None, {}, {"slot": []}, {"slot": "../file"}, {"slot": "ai:unknown"},
                                  {"slot": "research:openbb"}, {"slot": "ai:owl", "key": "must-not-accept-key"}])
def test_remember_current_rejects_invalid_slot_or_payload(tmp_path, body):
    state = PaperWorkspace(tmp_path / "paper.db")
    with pytest.raises(ValueError):
        state.remember_connection(body)
    assert not state.credential_vault.path.exists()


def test_remember_current_requires_a_connected_consented_account_and_preserves_individual_scope(tmp_path):
    state = PaperWorkspace(tmp_path / "paper.db")
    for slot in ("ai:owl", "alpaca-history", "research:alpaca", "research:finnhub"):
        with pytest.raises(DeskBlocked):
            state.remember_connection({"slot": slot})
    state.connect_llm(ai("owl", remember=False))
    state.remember_connection({"slot": "ai:owl"})
    assert state.credential_vault.status()["rememberedSlots"] == ["ai:owl"]
    with pytest.raises(DeskBlocked):
        state.remember_connection({"slot": "ai:hawk"})
    state.forget_connections({"confirm": True})
    with pytest.raises(DeskBlocked):
        state.remember_connection({"slot": "ai:owl"})
    assert not state.credential_vault.path.exists()


def test_remember_current_is_owner_authorized_and_protection_failure_never_exposes_key(tmp_path, monkeypatch):
    path = tmp_path / "paper.db"
    state = PaperWorkspace(path)
    state.connect_llm(ai(remember=False))
    owner = state.actor
    state.members.grant(owner, state.workspace, "viewer", WorkspaceRole.VIEWER)
    state.actor = ActorContext("viewer")
    with pytest.raises(AuthorizationError):
        state.remember_connection({"slot": "ai:owl"})
    state.actor = owner

    def fail(*args):
        raise OSError("sensitive-native-error-dummy-key-owl")

    monkeypatch.setattr(state.credential_vault._protector, "protect", fail)
    with pytest.raises(DeskBlocked, match="Encrypted saving failed") as error:
        state.remember_connection({"slot": "ai:owl"})
    assert "dummy-key-owl" not in str(error.value)
    assert configuration(state, "owl")["usable"]
    assert not state.credential_vault.path.exists()
    assert not PaperWorkspace(path).snapshot()["llm"]["agents"]["owl"]["configured"]
