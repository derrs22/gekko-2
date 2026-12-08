"""Tests for versioned configuration, safe journal and secret boundaries."""
from datetime import datetime, timezone

import pytest

from gekko2.config_store import ConfigVersionConflict, SQLiteConfigStore
from gekko2.event_store import SQLiteEventStore
from gekko2.journal import ExecutionJournal
from gekko2.models import (
    JournalEvent,
    ProviderCapability,
    ReconciliationResult,
    RuntimeMode,
    SecretReference,
    WorkspaceConfig,
)
from gekko2.secrets import EnvironmentSecretResolver


NOW = datetime(2026, 9, 28, tzinfo=timezone.utc)


def config(version: int, provider: str = "finnhub") -> WorkspaceConfig:
    return WorkspaceConfig(
        workspace_id="workspace-1",
        version=version,
        mode=RuntimeMode.LOCAL_PAPER,
        provider_priority=(provider,),
        secret_references=(SecretReference(provider, "FINNHUB_API_KEY"),),
        created_at=NOW,
    )


def test_configuration_versions_are_immutable_and_sequential(tmp_path):
    store = SQLiteConfigStore(tmp_path / "config.db")
    first = config(1)
    assert store.save(first) == first
    assert store.save(first) == first
    assert store.latest("workspace-1") == first

    with pytest.raises(ConfigVersionConflict, match="immutable"):
        store.save(config(1, provider="alpaca"))
    with pytest.raises(ConfigVersionConflict, match="expected"):
        store.save(config(3))

    second = config(2, provider="alpaca")
    store.save(second)
    assert store.get("workspace-1", 1) == first
    assert store.latest("workspace-1") == second


def test_journal_is_idempotent_and_never_accepts_secret_fields(tmp_path):
    journal = ExecutionJournal(SQLiteEventStore(tmp_path / "events.db"))
    event = JournalEvent(
        event_id="decision-1",
        workspace_id="workspace-1",
        kind="decision",
        source="python:hawk",
        config_version=1,
        references=("obs-1", "strategy-1"),
        payload={"action": "no_trade", "reason": "risk limit"},
        occurred_at=NOW,
    )
    first = journal.record(event, "journal-key-1")
    replay = journal.record(event, "journal-key-1")
    assert replay.replayed
    assert replay.sequence == first.sequence
    assert journal.entries("workspace-1")[0].payload["references"] == [
        "obs-1",
        "strategy-1",
    ]

    unsafe = JournalEvent(
        event_id="decision-2",
        workspace_id="workspace-1",
        kind="decision",
        source="manual",
        config_version=1,
        references=(),
        payload={"provider": {"api_key": "must-not-be-recorded"}},
        occurred_at=NOW,
    )
    with pytest.raises(ValueError, match="forbidden"):
        journal.record(unsafe, "journal-key-2")


def test_environment_secret_values_are_redacted(monkeypatch):
    monkeypatch.setenv("FINNHUB_API_KEY", "top-secret")
    value = EnvironmentSecretResolver().resolve(
        SecretReference("finnhub", "FINNHUB_API_KEY")
    )
    assert value.reveal() == "top-secret"
    assert "top-secret" not in str(value)
    assert "top-secret" not in repr(value)


def test_provider_capability_and_reconciliation_contracts():
    provider = ProviderCapability(
        provider_id="openbb",
        asset_classes=frozenset({"equity", "crypto"}),
        regions=frozenset({"US", "MY"}),
        historical_data=True,
        delayed=True,
    )
    assert provider.historical_data
    assert provider.delayed

    matched = ReconciliationResult(
        account_id="paper-us",
        matched=True,
        checked_at=NOW,
    )
    assert matched.differences == ()
    mismatch = ReconciliationResult(
        account_id="paper-us",
        matched=False,
        checked_at=NOW,
        differences=("cash differs",),
    )
    assert not mismatch.matched
    with pytest.raises(ValueError):
        ReconciliationResult(
            account_id="paper-us",
            matched=False,
            checked_at=NOW,
        )
