"""Concurrent first opens must not lose journal entries or skip initialization."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sqlite3
from threading import Barrier, Event

import pytest

import gekko2.event_store as storage
from gekko2.event_store import SQLiteEventStore


def test_simultaneous_first_opens_preserve_each_writer(tmp_path):
    # Repeated fresh files exercise schema creation and competing first writers.
    with ThreadPoolExecutor(max_workers=4) as pool:
        for number in range(20):
            path = tmp_path / f"first-open-{number}.db"
            gate = Barrier(4)

            def record(worker):
                gate.wait(timeout=5)
                store = SQLiteEventStore(path)
                return store.append("orders", "RECORDED", {"worker": worker},
                                    f"writer-{worker}").stream_version

            assert sorted(pool.map(record, range(4))) == [1, 2, 3, 4]
            restarted = SQLiteEventStore(path)
            assert {event.payload["worker"] for event in restarted.load("orders")} == set(range(4))
            assert restarted.verify_stream("orders")


def test_existing_wal_converts_without_losing_committed_events(tmp_path, monkeypatch):
    path = tmp_path / "existing-wal.db"
    store = SQLiteEventStore(path)
    first = store.append("orders", "RECORDED", {"quantity": 2}, "first")
    original_connect = sqlite3.connect
    peer = original_connect(path)
    peer.row_factory = sqlite3.Row
    assert peer.execute("PRAGMA journal_mode = WAL").fetchone()[0] == "wal"
    payload = json.dumps({"quantity": 3}, sort_keys=True, separators=(",", ":"))
    occurred_at = first.occurred_at.isoformat()
    second_hash = store._digest(first.event_hash, "orders", 2, "RECORDED", occurred_at,
                                "second", payload)
    peer.execute("""INSERT INTO events(stream_id, stream_version, event_type, occurred_at,
                    idempotency_key, payload_json, previous_hash, event_hash)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                 ("orders", 2, "RECORDED", occurred_at, "second", payload, first.event_hash, second_hash))
    peer.commit()
    expected = store._row(peer.execute("SELECT * FROM events WHERE idempotency_key = 'second'").fetchone())
    assert Path(str(path) + "-wal").stat().st_size > 32
    blocked = Event()

    class Connection(sqlite3.Connection):
        def execute(self, sql, *args, **kwargs):
            try:
                return super().execute(sql, *args, **kwargs)
            except sqlite3.OperationalError as error:
                if sql == "PRAGMA journal_mode = DELETE" and error.sqlite_errorcode == sqlite3.SQLITE_BUSY:
                    blocked.set()
                raise

    def connect(*args, **kwargs):
        return original_connect(*args, **kwargs, factory=Connection)

    monkeypatch.setattr(sqlite3, "connect", connect)
    with ThreadPoolExecutor(max_workers=1) as pool:
        pending = pool.submit(SQLiteEventStore, path)
        try:
            assert blocked.wait(timeout=5), "The existing WAL connection must block conversion"
        finally:
            peer.close()
        restarted = pending.result(timeout=12)
    assert restarted.load("orders") == [first, expected]
    assert restarted.verify_stream("orders")
    with restarted._connect() as connection:
        assert connection.execute("PRAGMA journal_mode").fetchone()[0] == "delete"
        assert connection.execute("PRAGMA busy_timeout").fetchone()[0] == 10000


@pytest.mark.parametrize("code", [sqlite3.SQLITE_BUSY, sqlite3.SQLITE_IOERR])
def test_journal_setup_failure_is_bounded_and_closes_connection(tmp_path, monkeypatch, code):
    original_connect = sqlite3.connect
    opened = []
    attempts = []
    error = sqlite3.OperationalError("Injected journal setup failure")
    error.sqlite_errorcode = code

    class Connection(sqlite3.Connection):
        def execute(self, sql, *args, **kwargs):
            if sql == "PRAGMA journal_mode = DELETE":
                attempts.append(sql)
                raise error
            return super().execute(sql, *args, **kwargs)

    def connect(*args, **kwargs):
        connection = original_connect(*args, **kwargs, factory=Connection)
        opened.append(connection)
        return connection

    ticks = iter((0, 11))
    monkeypatch.setattr(sqlite3, "connect", connect)
    monkeypatch.setattr(storage, "monotonic", lambda: next(ticks))
    monkeypatch.setattr(storage, "sleep", lambda _: pytest.fail("Retry after deadline or non-BUSY failure"))
    with pytest.raises(sqlite3.OperationalError, match="journal setup failure") as raised:
        SQLiteEventStore(tmp_path / "setup-failure.db")
    assert raised.value is error
    assert len(attempts) == 1
    assert len(opened) == 1
    with pytest.raises(sqlite3.ProgrammingError, match="closed"):
        opened[0].execute("SELECT 1")


def test_refused_rollback_journal_closes_connection(tmp_path, monkeypatch):
    original_connect = sqlite3.connect
    opened = []

    class Connection(sqlite3.Connection):
        def execute(self, sql, *args, **kwargs):
            if sql == "PRAGMA journal_mode = DELETE":
                return super().execute("SELECT 'wal'")
            return super().execute(sql, *args, **kwargs)

    def connect(*args, **kwargs):
        connection = original_connect(*args, **kwargs, factory=Connection)
        opened.append(connection)
        return connection

    monkeypatch.setattr(sqlite3, "connect", connect)
    with pytest.raises(sqlite3.DatabaseError, match="rollback journal"):
        SQLiteEventStore(tmp_path / "unsupported.db")
    assert len(opened) == 1
    with pytest.raises(sqlite3.ProgrammingError, match="closed"):
        opened[0].execute("SELECT 1")
