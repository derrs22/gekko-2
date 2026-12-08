"""Recovery must preserve damaged ledgers and earlier backup snapshots."""
import json
import sqlite3

import pytest

from gekko2.event_store import SQLiteEventStore


@pytest.mark.parametrize("changed_payload", [False, True])
def test_restart_does_not_repair_a_blank_modern_event_hash(tmp_path, changed_payload):
    path = tmp_path / "events.db"
    store = SQLiteEventStore(path)
    store.append("orders", "RECORDED", {"quantity": 2}, "first")
    store.append("orders", "RECORDED", {"quantity": 3}, "second")
    with sqlite3.connect(path) as connection:
        if changed_payload:
            connection.execute("UPDATE events SET payload_json = ? WHERE idempotency_key = ?",
                               ('{"quantity":999}', "second"))
        connection.execute("UPDATE events SET event_hash = '' WHERE idempotency_key = ?", ("second",))
    assert not store.verify_stream("orders")
    restarted = SQLiteEventStore(path)
    assert not restarted.verify_stream("orders")
    assert restarted.find("second").event_hash == ""


def legacy_database(path, payload='{"z": 1, "a": 2}'):
    with sqlite3.connect(path) as connection:
        connection.execute("""CREATE TABLE events (
            sequence INTEGER PRIMARY KEY AUTOINCREMENT, stream_id TEXT NOT NULL,
            stream_version INTEGER NOT NULL, event_type TEXT NOT NULL,
            occurred_at TEXT NOT NULL, idempotency_key TEXT NOT NULL UNIQUE,
            payload_json TEXT NOT NULL, UNIQUE(stream_id, stream_version))""")
        for number in (1, 2):
            connection.execute("INSERT INTO events VALUES (?, ?, ?, ?, ?, ?, ?)",
                               (number, "legacy", number, "RECORDED", "2026-09-28T12:00:00Z",
                                f"legacy-{number}", payload))


def test_actual_legacy_schema_migrates_once_with_canonical_hashes(tmp_path):
    path = tmp_path / "legacy.db"
    legacy_database(path)
    store = SQLiteEventStore(path)
    assert store.verify_stream("legacy")
    events = store.load("legacy")
    assert events[1].previous_hash == events[0].event_hash
    assert SQLiteEventStore(path).load("legacy") == events


def test_failed_legacy_migration_leaves_schema_and_records_unchanged(tmp_path):
    path = tmp_path / "legacy.db"
    legacy_database(path, "invalid-json")
    with pytest.raises(json.JSONDecodeError):
        SQLiteEventStore(path)
    with sqlite3.connect(path) as connection:
        columns = {row[1] for row in connection.execute("PRAGMA table_info(events)")}
        assert "event_hash" not in columns and "previous_hash" not in columns
        assert connection.execute("SELECT payload_json FROM events").fetchall() == [("invalid-json",)] * 2


def test_backup_refuses_to_replace_an_existing_snapshot(tmp_path):
    source, destination = tmp_path / "source.db", tmp_path / "backup.db"
    store = SQLiteEventStore(source)
    store.append("orders", "RECORDED", {"quantity": 2}, "first")
    store.backup_to(destination)
    original = destination.read_bytes()
    store.append("orders", "RECORDED", {"quantity": 3}, "second")
    with pytest.raises(FileExistsError):
        store.backup_to(destination)
    assert destination.read_bytes() == original
    assert len(SQLiteEventStore(destination).load("orders")) == 1
    with pytest.raises(FileExistsError):
        store.backup_to(source)
    assert len(store.load("orders")) == 2


def test_backup_inside_a_transaction_fails_without_creating_a_file(tmp_path):
    store = SQLiteEventStore(tmp_path / "source.db")
    destination = tmp_path / "backup.db"
    with store.transaction():
        store.append("orders", "RECORDED", {"quantity": 2}, "first")
        with pytest.raises(RuntimeError, match="transaction"):
            store.backup_to(destination)
    assert not destination.exists()
    assert store.find("first") is not None
