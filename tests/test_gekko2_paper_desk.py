from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import sqlite3
import json
from unittest.mock import patch

import pytest

from gekko2.access_control import ActorContext, AuthorizationError, WorkspaceRole
from gekko2.event_store import StreamVersionConflict
from gekko2.local_api import PaperWorkspace
from gekko2.paper_desk import DeskBlocked, PaperDesk


def ready(tmp_path, **limits):
    state = PaperWorkspace(tmp_path / "desk.db")
    state.desk_action("configure", {"version": 0, "capital": "10000", "tradeRisk": "1",
                     "portfolioRisk": "5", "exposure": "100", "feeBps": "10", **limits})
    state.save_library({"version": 0, "selected": ["trend"]})
    observe(state)
    return state


def observe(state, symbol="AAPL", price="100"):
    return state.desk_action("observe", {"symbol": symbol, "price": price,
                           "effectiveAt": datetime.now(timezone.utc).isoformat()})


def propose(state, quantity="10", symbol="AAPL", stop="95", side="buy"):
    data = state.desk_action("prepare", {"strategyId": "trend", "symbol": symbol, "side": side,
                            "quantity": quantity, "stopPrice": stop, "summary": "Manual research for a simulated entry.",
                            "settingsVersion": state.snapshot()["desk"]["settings"]["version"],
                            "libraryVersion": state.library()["version"]})
    return data["desk"]["proposals"][0]["id"]


def approve(state, ident):
    state.decide_review({"id": ident, "version": state.reviews()["version"], "decision": "approved"})


def test_fill_fees_restart_and_duplicate_submission(tmp_path):
    state = ready(tmp_path)
    ident = propose(state)
    with pytest.raises(DeskBlocked, match="approval"):
        state.desk_action("execute", {"id": ident})
    approve(state, ident)
    result = state.desk_action("execute", {"id": ident})
    account = result["desk"]["account"]
    assert Decimal(account["cash"]) == Decimal("8999")
    assert Decimal(account["fees"]) == Decimal("1")
    assert Decimal(account["equity"]) == Decimal("9999")
    assert result["desk"]["proposals"][0]["orderStatus"] == "filled"
    restored = PaperWorkspace(tmp_path / "desk.db")
    journal_count = len(restored.snapshot()["journal"])
    assert restored.desk_action("execute", {"id": ident})["desk"]["account"] == account
    assert len(restored.snapshot()["journal"]) == journal_count
    assert {e["kind"] for e in restored.snapshot()["journal"]} >= {"strategy", "candidate", "research", "risk", "approval", "order", "fill", "fee"}


def test_stale_evidence_price_drift_and_changed_limits_block(tmp_path):
    state = ready(tmp_path)
    ident = propose(state)
    approve(state, ident)
    with patch("gekko2.paper_desk.datetime") as clock:
        clock.now.return_value = datetime.now(timezone.utc) + timedelta(minutes=6)
        clock.fromisoformat.side_effect = datetime.fromisoformat
        with pytest.raises(DeskBlocked, match="stale"):
            state.desk_action("execute", {"id": ident})
    observe(state, price="105")
    with pytest.raises(DeskBlocked, match="2 percent"):
        state.desk_action("execute", {"id": ident})
    observe(state)
    state.desk_action("configure", {"version": 1, "capital": "10000", "tradeRisk": "2",
                     "portfolioRisk": "5", "exposure": "100", "feeBps": "10"})
    with pytest.raises(DeskBlocked, match="Configuration changed"):
        state.desk_action("execute", {"id": ident})
    assert not state.snapshot()["journal"]


def test_atomic_rollback_on_fill_failure(tmp_path):
    state = ready(tmp_path)
    ident = propose(state)
    approve(state, ident)
    # Analytics has a read-time mark timestamp; freeze it to compare persisted state.
    sampled_at = datetime.now(timezone.utc)
    with patch("gekko2.paper_analytics.datetime", wraps=datetime) as clock:
        clock.now.return_value = sampled_at
        before = state.snapshot()
        with patch("gekko2.paper_workflow.PaperTradingWorkflow.record_fill", side_effect=OSError("disk failed")):
            with pytest.raises(OSError):
                state.desk_action("execute", {"id": ident})
        assert state.snapshot() == before
    assert state.desk_action("execute", {"id": ident})["desk"]["proposals"][0]["orderStatus"] == "filled"


def test_concurrent_accounts_cannot_overspend(tmp_path):
    state = ready(tmp_path, tradeRisk="100", portfolioRisk="100")
    first, second = propose(state, "80"), propose(state, "80")
    approve(state, first)
    approve(state, second)
    other = PaperWorkspace(tmp_path / "desk.db")
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda args: args[0].desk_action("execute", {"id": args[1]}), [(state, first), (other, second)]))
    final = state.snapshot()["desk"]
    assert Decimal(final["account"]["cash"]) >= 0
    assert Decimal(final["account"]["exposure"]) <= Decimal("10000")
    assert sum(Decimal(p["filledQuantity"]) for p in final["proposals"]) < 100


def test_open_position_stale_other_workspace_and_permissions(tmp_path):
    state = ready(tmp_path)
    ident = propose(state)
    approve(state, ident)
    state.desk_action("execute", {"id": ident})
    other = PaperWorkspace(tmp_path / "desk.db", workspace="other")
    with pytest.raises(DeskBlocked, match="does not exist"):
        other.desk_action("execute", {"id": ident})
    assert other.snapshot()["desk"]["proposals"] == []
    state.members.grant(state.actor, state.workspace, "viewer", WorkspaceRole.VIEWER)
    state.actor = ActorContext("viewer")
    with pytest.raises(AuthorizationError):
        state.desk_action("execute", {"id": ident})
    with pytest.raises(AuthorizationError):
        state.desk_action("observe", {"symbol": "MSFT", "price": "1", "effectiveAt": datetime.now(timezone.utc).isoformat()})
    with patch("gekko2.paper_desk.datetime") as clock:
        clock.now.return_value = datetime.now(timezone.utc) + timedelta(minutes=6)
        clock.fromisoformat.side_effect = datetime.fromisoformat
        assert "stale" in state.snapshot()["desk"]["blocker"]


def test_input_validation_and_ledger_integrity(tmp_path):
    state = ready(tmp_path)
    for price in ("NaN", "Infinity", "-1", True):
        with pytest.raises(ValueError):
            observe(state, price=price)
    with pytest.raises(ValueError):
        observe(state, symbol="../../other")
    with pytest.raises(DeskBlocked, match="five minutes"):
        state.desk_action("observe", {"symbol": "AAPL", "price": "100", "effectiveAt": (datetime.now(timezone.utc) + timedelta(minutes=1)).isoformat()})
    with sqlite3.connect(tmp_path / "desk.db") as connection:
        connection.execute("UPDATE events SET payload_json = replace(payload_json, '10000', '99999') WHERE event_type = 'PAPER_LIMITS_SAVED'")
    assert "audit failed" in state.snapshot()["desk"]["blocker"]
    with pytest.raises(DeskBlocked, match="audit failed"):
        propose(state)


def test_transaction_failure_does_not_leave_partial_events(tmp_path):
    state = ready(tmp_path)
    with pytest.raises(RuntimeError):
        with state.events.transaction():
            state.events.append("sample", "FIRST", {}, "first")
            state.events.append("sample", "SECOND", {}, "second")
            raise RuntimeError("abort")
    assert state.events.load("sample") == []
    state.events.append("sample", "THIRD", {}, "third")
    assert state.events.verify_stream("sample")


def test_exit_releases_cash_risk_and_prevents_short_sells(tmp_path):
    state = ready(tmp_path)
    entry = propose(state)
    approve(state, entry)
    state.desk_action("execute", {"id": entry})
    with pytest.raises(DeskBlocked, match="available"):
        propose(state, quantity="11", side="sell")
    exit_id = propose(state, quantity="10", side="sell")
    approve(state, exit_id)
    data = state.desk_action("execute", {"id": exit_id})["desk"]["account"]
    assert data["positions"] == []
    assert Decimal(data["cash"]) == Decimal("9998")
    assert Decimal(data["exposure"]) == 0
    assert Decimal(data["openRisk"]) == 0
    assert Decimal(data["fees"]) == 2


def test_exit_rechecks_position_at_submission(tmp_path):
    state = ready(tmp_path)
    entry = propose(state)
    approve(state, entry)
    state.desk_action("execute", {"id": entry})
    first, second = propose(state, side="sell"), propose(state, side="sell")
    approve(state, first)
    approve(state, second)
    state.desk_action("execute", {"id": first})
    with pytest.raises(DeskBlocked, match="position changed"):
        state.desk_action("execute", {"id": second})


def test_sqlite_backup_reconstructs_account_and_membership(tmp_path):
    state = ready(tmp_path)
    ident = propose(state)
    approve(state, ident)
    original = state.desk_action("execute", {"id": ident})
    backup = tmp_path / "backup.db"
    state.events.backup_to(backup)
    restored = PaperWorkspace(backup)
    assert restored.snapshot()["desk"]["account"] == original["desk"]["account"]
    assert restored.snapshot()["desk"]["proposals"] == original["desk"]["proposals"]
    assert restored.members.role_for(restored.actor, restored.workspace) == WorkspaceRole.OWNER
    assert restored.events.verify_stream(f"journal:{restored.workspace}")
    assert restored.desk_action("execute", {"id": ident})["desk"]["account"] == original["desk"]["account"]


def test_cleared_review_hash_still_blocks_execution_after_restart(tmp_path):
    state = ready(tmp_path)
    ident = propose(state)
    approve(state, ident)
    intent_id = PaperDesk(state).proposals()[0]["intentId"]
    with sqlite3.connect(tmp_path / "desk.db") as connection:
        connection.execute("UPDATE events SET event_hash = '' WHERE stream_id = ?",
                           (f"paper-reviews:{state.workspace}",))
    restarted = PaperWorkspace(tmp_path / "desk.db")
    with pytest.raises(DeskBlocked, match="audit failed"):
        restarted.desk_action("execute", {"id": ident})
    assert restarted.events.load(intent_id) == []


@pytest.mark.parametrize("suffix", ["paper-reviews", "agent-choices", "strategy-library", "journal", "quotes-provider"])
def test_corrupt_workspace_controls_block_execution(tmp_path, suffix):
    state = ready(tmp_path)
    ident = propose(state)
    approve(state, ident)
    if suffix == "agent-choices":
        state.save_agents({"version": 0, "agents": {a: "python" for a in ("gekko", "hawk", "owl", "beaver", "octopus")}})
    if suffix == "journal":
        state.events.append(f"journal:{state.workspace}", "JOURNAL_CHECK", {
            "event_id": "fixture", "workspace_id": state.workspace, "kind": "check",
            "source": "manual:owl", "config_version": 1, "references": [], "payload": {}}, "audit-fixture")
    if suffix == "quotes-provider":
        state.save_provider({"version": 0, "provider": "manual"})
    with sqlite3.connect(tmp_path / "desk.db") as db:
        # Valid JSON with a mismatched digest must not be trusted as authority.
        for sequence, payload in db.execute("SELECT sequence, payload_json FROM events WHERE stream_id = ?", (f"{suffix}:{state.workspace}",)).fetchall():
            modified = json.loads(payload)
            modified["audit_fixture"] = True
            db.execute("UPDATE events SET payload_json = ? WHERE sequence = ?", (json.dumps(modified), sequence))
    with pytest.raises(DeskBlocked, match="audit failed"):
        state.desk_action("execute", {"id": ident})
    assert state.events.load(PaperDesk(state).proposals()[0]["intentId"]) == []
