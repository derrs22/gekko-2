"""Authorization tests for future public multi-user deployments."""
import pytest

from gekko2.access_control import (
    ActorContext,
    AuthorizationError,
    MembershipConflict,
    SQLiteMembershipStore,
    WorkspacePermission,
    WorkspaceRole,
)


def test_owner_bootstrap_is_idempotent_and_cross_workspace_access_is_denied(tmp_path):
    store = SQLiteMembershipStore(tmp_path / "access.db")
    alice = ActorContext("alice")
    bob = ActorContext("bob")
    store.create_workspace("alice-workspace", alice)
    store.create_workspace("alice-workspace", alice)
    assert store.require(alice, "alice-workspace", WorkspacePermission.ACTIVATE_LIVE) is WorkspaceRole.OWNER
    with pytest.raises(AuthorizationError):
        store.require(bob, "alice-workspace", WorkspacePermission.VIEW)


def test_roles_are_least_privilege_and_only_owner_manages_connections(tmp_path):
    store = SQLiteMembershipStore(tmp_path / "access.db")
    owner = ActorContext("owner")
    editor = ActorContext("editor")
    viewer = ActorContext("viewer")
    store.create_workspace("workspace", owner)
    store.grant(owner, "workspace", editor.user_id, WorkspaceRole.EDITOR)
    store.grant(owner, "workspace", viewer.user_id, WorkspaceRole.VIEWER)
    assert store.require(editor, "workspace", WorkspacePermission.APPROVE_PAPER) is WorkspaceRole.EDITOR
    assert store.require(viewer, "workspace", WorkspacePermission.VIEW) is WorkspaceRole.VIEWER
    with pytest.raises(AuthorizationError):
        store.require(editor, "workspace", WorkspacePermission.MANAGE_CONNECTIONS)
    with pytest.raises(AuthorizationError):
        store.require(viewer, "workspace", WorkspacePermission.PROPOSE)


def test_editor_cannot_change_membership(tmp_path):
    store = SQLiteMembershipStore(tmp_path / "access.db")
    owner = ActorContext("owner")
    editor = ActorContext("editor")
    store.create_workspace("workspace", owner)
    store.grant(owner, "workspace", editor.user_id, WorkspaceRole.EDITOR)
    with pytest.raises(AuthorizationError):
        store.grant(editor, "workspace", "intruder", WorkspaceRole.OWNER)


def test_last_owner_cannot_be_removed(tmp_path):
    store = SQLiteMembershipStore(tmp_path / "access.db")
    owner = ActorContext("owner")
    store.create_workspace("workspace", owner)
    with pytest.raises(MembershipConflict, match="retain an owner"):
        store.remove(owner, "workspace", owner.user_id)
    assert store.role_for(owner, "workspace") is WorkspaceRole.OWNER


def test_last_owner_cannot_be_downgraded(tmp_path):
    store = SQLiteMembershipStore(tmp_path / "access.db")
    owner = ActorContext("owner")
    store.create_workspace("workspace", owner)
    with pytest.raises(MembershipConflict, match="retain an owner"):
        store.grant(owner, "workspace", owner.user_id, WorkspaceRole.EDITOR)
    assert store.role_for(owner, "workspace") is WorkspaceRole.OWNER


def test_second_owner_allows_first_owner_to_leave(tmp_path):
    store = SQLiteMembershipStore(tmp_path / "access.db")
    first = ActorContext("first")
    second = ActorContext("second")
    store.create_workspace("workspace", first)
    store.grant(first, "workspace", second.user_id, WorkspaceRole.OWNER)
    store.remove(first, "workspace", first.user_id)
    assert store.role_for(first, "workspace") is None
    assert store.role_for(second, "workspace") is WorkspaceRole.OWNER
