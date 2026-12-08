"""Canonical journal stream linking evidence, decisions, orders and outcomes."""
from __future__ import annotations

from typing import Any

from .event_store import SQLiteEventStore, StoredEvent
from .models import JournalEvent


_BLOCKED_KEY_PARTS = ("secret", "token", "password", "private_key", "api_key")


def _assert_safe_payload(value: Any, path: str = "payload") -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            normalized = str(key).lower()
            if any(part in normalized for part in _BLOCKED_KEY_PARTS):
                raise ValueError(f"secret-like field is forbidden in journal: {path}.{key}")
            _assert_safe_payload(item, f"{path}.{key}")
    elif isinstance(value, (list, tuple)):
        for index, item in enumerate(value):
            _assert_safe_payload(item, f"{path}[{index}]")


class ExecutionJournal:
    def __init__(self, store: SQLiteEventStore) -> None:
        self.store = store

    def record(self, event: JournalEvent, idempotency_key: str) -> StoredEvent:
        _assert_safe_payload(event.payload)
        return self.store.append(
            stream_id=f"journal:{event.workspace_id}",
            event_type=f"JOURNAL_{event.kind.upper()}",
            payload={
                "event_id": event.event_id,
                "workspace_id": event.workspace_id,
                "kind": event.kind,
                "source": event.source,
                "config_version": event.config_version,
                "references": list(event.references),
                "payload": event.payload,
            },
            idempotency_key=idempotency_key,
            occurred_at=event.occurred_at,
        )

    def entries(self, workspace_id: str) -> list[StoredEvent]:
        return self.store.load(f"journal:{workspace_id}")
