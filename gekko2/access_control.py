"""Persistent workspace authorization for a multi-user Gekko 2 service."""
from __future__ import annotations

from contextlib import closing, contextmanager
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
import sqlite3


class AuthorizationError(PermissionError):
    pass


class MembershipConflict(ValueError):
    pass


class WorkspaceRole(StrEnum):
    OWNER = "owner"
    EDITOR = "editor"
    VIEWER = "viewer"


class WorkspacePermission(StrEnum):
    VIEW = "view"
    CONFIGURE = "configure"
    PROPOSE = "propose"
    APPROVE_PAPER = "approve_paper"
    MANAGE_CONNECTIONS = "manage_connections"
    MANAGE_MEMBERS = "manage_members"
    ACTIVATE_LIVE = "activate_live"


ROLE_PERMISSIONS = {
    WorkspaceRole.OWNER: frozenset(WorkspacePermission),
    WorkspaceRole.EDITOR: frozenset({
        WorkspacePermission.VIEW,
        WorkspacePermission.CONFIGURE,
        WorkspacePermission.PROPOSE,
        WorkspacePermission.APPROVE_PAPER,
    }),
    WorkspaceRole.VIEWER: frozenset({WorkspacePermission.VIEW}),
}


@dataclass(frozen=True)
class ActorContext:
    """An identity already verified by the deployment's authentication layer."""

    user_id: str

    def __post_init__(self) -> None:
        if not self.user_id.strip():
            raise ValueError("user_id is required")


class SQLiteMembershipStore:
    def __init__(self, path: str | Path) -> None:
        self.path = str(path)
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS workspace_memberships (
                    workspace_id TEXT NOT NULL,
                    user_id TEXT NOT NULL,
                    role TEXT NOT NULL CHECK(role IN ('owner', 'editor', 'viewer')),
                    PRIMARY KEY(workspace_id, user_id)
                )
                """
            )

    @contextmanager
    def _connect(self):
        with closing(sqlite3.connect(self.path, timeout=10, isolation_level=None)) as connection:
            connection.row_factory = sqlite3.Row
            with connection:
                yield connection

    @staticmethod
    def _identity(value: str, name: str) -> str:
        clean = value.strip()
        if not clean:
            raise ValueError(f"{name} is required")
        return clean

    def create_workspace(self, workspace_id: str, owner: ActorContext) -> None:
        workspace_id = self._identity(workspace_id, "workspace_id")
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            existing = connection.execute(
                "SELECT user_id FROM workspace_memberships WHERE workspace_id = ? LIMIT 1",
                (workspace_id,),
            ).fetchone()
            if existing is not None:
                connection.rollback()
                if existing["user_id"] == owner.user_id and self.role_for(owner, workspace_id) is WorkspaceRole.OWNER:
                    return
                raise MembershipConflict("workspace already exists")
            connection.execute(
                "INSERT INTO workspace_memberships(workspace_id, user_id, role) VALUES (?, ?, ?)",
                (workspace_id, owner.user_id, WorkspaceRole.OWNER.value),
            )
            connection.commit()

    def role_for(self, actor: ActorContext, workspace_id: str) -> WorkspaceRole | None:
        workspace_id = self._identity(workspace_id, "workspace_id")
        with self._connect() as connection:
            row = connection.execute(
                "SELECT role FROM workspace_memberships WHERE workspace_id = ? AND user_id = ?",
                (workspace_id, actor.user_id),
            ).fetchone()
        return None if row is None else WorkspaceRole(row["role"])

    def require(
        self,
        actor: ActorContext,
        workspace_id: str,
        permission: WorkspacePermission,
    ) -> WorkspaceRole:
        role = self.role_for(actor, workspace_id)
        if role is None or permission not in ROLE_PERMISSIONS[role]:
            raise AuthorizationError("workspace permission denied")
        return role

    def grant(
        self,
        requester: ActorContext,
        workspace_id: str,
        user_id: str,
        role: WorkspaceRole,
    ) -> None:
        self.require(requester, workspace_id, WorkspacePermission.MANAGE_MEMBERS)
        user_id = self._identity(user_id, "user_id")
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            existing = connection.execute(
                "SELECT role FROM workspace_memberships WHERE workspace_id = ? AND user_id = ?",
                (workspace_id, user_id),
            ).fetchone()
            if (
                existing is not None
                and existing["role"] == WorkspaceRole.OWNER.value
                and role is not WorkspaceRole.OWNER
            ):
                owners = connection.execute(
                    "SELECT COUNT(*) AS count FROM workspace_memberships WHERE workspace_id = ? AND role = ?",
                    (workspace_id, WorkspaceRole.OWNER.value),
                ).fetchone()["count"]
                if owners <= 1:
                    connection.rollback()
                    raise MembershipConflict("a workspace must retain an owner")
            connection.execute(
                """
                INSERT INTO workspace_memberships(workspace_id, user_id, role)
                VALUES (?, ?, ?)
                ON CONFLICT(workspace_id, user_id) DO UPDATE SET role = excluded.role
                """,
                (workspace_id, user_id, role.value),
            )
            connection.commit()

    def remove(self, requester: ActorContext, workspace_id: str, user_id: str) -> None:
        self.require(requester, workspace_id, WorkspacePermission.MANAGE_MEMBERS)
        user_id = self._identity(user_id, "user_id")
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT role FROM workspace_memberships WHERE workspace_id = ? AND user_id = ?",
                (workspace_id, user_id),
            ).fetchone()
            if row is None:
                connection.commit()
                return
            if row["role"] == WorkspaceRole.OWNER.value:
                owners = connection.execute(
                    "SELECT COUNT(*) AS count FROM workspace_memberships WHERE workspace_id = ? AND role = ?",
                    (workspace_id, WorkspaceRole.OWNER.value),
                ).fetchone()["count"]
                if owners <= 1:
                    connection.rollback()
                    raise MembershipConflict("a workspace must retain an owner")
            connection.execute(
                "DELETE FROM workspace_memberships WHERE workspace_id = ? AND user_id = ?",
                (workspace_id, user_id),
            )
            connection.commit()
