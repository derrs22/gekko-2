from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest

from gekko2.access_control import ActorContext, AuthorizationError, WorkspaceRole
from gekko2.event_store import StreamVersionConflict
from gekko2.local_api import PaperWorkspace


def prepared(tmp_path):
    state = PaperWorkspace(tmp_path / "paper.db")
    state.save_library({"version": 0, "selected": ["trend"]})
    state.request_review("idea-1", "trend", "Review this paper research hypothesis.", datetime.now(timezone.utc) + timedelta(minutes=10))
    return state


def test_library_persists_and_rejects_unknown_duplicate_and_stale(tmp_path):
    state = prepared(tmp_path)
    assert PaperWorkspace(tmp_path / "paper.db").snapshot()["library"]["selected"] == ["trend"]
    for selected in (["missing"], ["trend", "trend"], [True], [{}]):
        with pytest.raises(ValueError):
            state.save_library({"version": 1, "selected": selected})
    with pytest.raises(StreamVersionConflict):
        state.save_library({"version": 0, "selected": []})
    assert state.save_library({"version": 1, "selected": []})["library"]["selected"] == []


def test_review_decision_persists_without_submitting_an_order(tmp_path):
    state = prepared(tmp_path)
    decision = {"version": 1, "id": "idea-1", "decision": "approved"}
    assert state.decide_review(decision)["reviews"]["items"][0]["status"] == "approved"
    restored = PaperWorkspace(tmp_path / "paper.db")
    assert restored.snapshot()["reviews"]["items"][0]["status"] == "approved"
    with pytest.raises(StreamVersionConflict):
        restored.decide_review(decision)
    assert restored.snapshot()["journal"] == []  # Research approval is not an executed trade.


def test_configuration_change_invalidates_approval_but_allows_rejection(tmp_path):
    state = prepared(tmp_path)
    state.save_library({"version": 1, "selected": []})
    with pytest.raises(ValueError):
        state.decide_review({"version": 1, "id": "idea-1", "decision": "approved"})
    assert state.decide_review({"version": 1, "id": "idea-1", "decision": "rejected"})["reviews"]["items"][0]["status"] == "rejected"


def test_expired_and_other_workspace_reviews_cannot_be_approved(tmp_path):
    state = prepared(tmp_path)
    # Producer validation prevents immediately expired proposals.
    with pytest.raises(ValueError):
        state.request_review("old", "trend", "Expired", datetime.now(timezone.utc) - timedelta(seconds=1))
    with patch("gekko2.local_api.datetime") as clock:
        clock.now.return_value = datetime.now(timezone.utc) + timedelta(hours=1)
        clock.fromisoformat.side_effect = datetime.fromisoformat
        with pytest.raises(ValueError):
            state.decide_review({"version": 1, "id": "idea-1", "decision": "approved"})
    other = PaperWorkspace(tmp_path / "paper.db", workspace="other")
    assert other.snapshot()["reviews"]["items"] == []
    with pytest.raises(StreamVersionConflict):
        other.decide_review({"version": 0, "id": "idea-1", "decision": "approved"})


def test_viewer_cannot_configure_or_approve(tmp_path):
    state = prepared(tmp_path)
    state.members.grant(state.actor, state.workspace, "viewer", WorkspaceRole.VIEWER)
    state.actor = ActorContext("viewer")
    with pytest.raises(AuthorizationError):
        state.save_library({"version": 1, "selected": []})
    with pytest.raises(AuthorizationError):
        state.decide_review({"version": 1, "id": "idea-1", "decision": "approved"})
