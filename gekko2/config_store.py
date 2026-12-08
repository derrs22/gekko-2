"""Immutable SQLite workspace-configuration versions."""
from __future__ import annotations

from contextlib import closing, contextmanager
from dataclasses import asdict
from datetime import datetime
import json
from pathlib import Path
import sqlite3

from .models import RuntimeMode, SecretReference, WorkspaceConfig


class ConfigVersionConflict(ValueError):
    pass


class SQLiteConfigStore:
    def __init__(self, path: str | Path) -> None:
        self.path = str(path)
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS workspace_configs (
                    workspace_id TEXT NOT NULL,
                    version INTEGER NOT NULL,
                    created_at TEXT NOT NULL,
                    config_json TEXT NOT NULL,
                    PRIMARY KEY(workspace_id, version)
                )
                """
            )

    @contextmanager
    def _connect(self):
        with closing(sqlite3.connect(self.path, timeout=10)) as connection:
            connection.row_factory = sqlite3.Row
            with connection:
                yield connection

    def save(self, config: WorkspaceConfig) -> WorkspaceConfig:
        payload = self._encode(config)
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            existing = connection.execute(
                "SELECT config_json FROM workspace_configs WHERE workspace_id = ? AND version = ?",
                (config.workspace_id, config.version),
            ).fetchone()
            if existing is not None:
                if existing["config_json"] != payload:
                    raise ConfigVersionConflict("configuration version is immutable")
                return config
            latest = connection.execute(
                "SELECT COALESCE(MAX(version), 0) AS version FROM workspace_configs WHERE workspace_id = ?",
                (config.workspace_id,),
            ).fetchone()
            expected = int(latest["version"]) + 1
            if config.version != expected:
                raise ConfigVersionConflict(
                    f"expected configuration version {expected}, received {config.version}"
                )
            connection.execute(
                "INSERT INTO workspace_configs VALUES (?, ?, ?, ?)",
                (config.workspace_id, config.version, config.created_at.isoformat(), payload),
            )
        return config

    def get(self, workspace_id: str, version: int) -> WorkspaceConfig:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT config_json FROM workspace_configs WHERE workspace_id = ? AND version = ?",
                (workspace_id, version),
            ).fetchone()
        if row is None:
            raise KeyError(f"configuration not found: {workspace_id}:{version}")
        return self._decode(row["config_json"])

    def latest(self, workspace_id: str) -> WorkspaceConfig:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT config_json FROM workspace_configs WHERE workspace_id = ? ORDER BY version DESC LIMIT 1",
                (workspace_id,),
            ).fetchone()
        if row is None:
            raise KeyError(f"configuration not found: {workspace_id}")
        return self._decode(row["config_json"])

    @staticmethod
    def _encode(config: WorkspaceConfig) -> str:
        payload = asdict(config)
        payload["mode"] = config.mode.value
        payload["created_at"] = config.created_at.isoformat()
        payload["provider_priority"] = list(config.provider_priority)
        payload["secret_references"] = [
            {"provider_id": ref.provider_id, "key_id": ref.key_id}
            for ref in config.secret_references
        ]
        return json.dumps(payload, sort_keys=True, separators=(",", ":"))

    @staticmethod
    def _decode(payload: str) -> WorkspaceConfig:
        data = json.loads(payload)
        return WorkspaceConfig(
            workspace_id=data["workspace_id"],
            version=int(data["version"]),
            mode=RuntimeMode(data["mode"]),
            human_approval_required=bool(data["human_approval_required"]),
            provider_priority=tuple(data["provider_priority"]),
            secret_references=tuple(SecretReference(**item) for item in data["secret_references"]),
            created_at=datetime.fromisoformat(data["created_at"]),
        )
