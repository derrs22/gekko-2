"""SQLite append-only event store with versions, idempotency and hash-chain audit."""
from __future__ import annotations

from contextlib import closing, contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
from time import monotonic, sleep
from typing import Any


class IdempotencyConflict(ValueError):
    pass


class StreamVersionConflict(ValueError):
    pass


@dataclass(frozen=True)
class StoredEvent:
    sequence: int
    stream_id: str
    stream_version: int
    event_type: str
    occurred_at: datetime
    idempotency_key: str
    payload: dict[str, Any]
    previous_hash: str
    event_hash: str
    replayed: bool = False


class SQLiteEventStore:
    def __init__(self, path: str | Path) -> None:
        self.path = str(path)
        self._transaction = ContextVar(f"event_transaction_{id(self)}", default=None)
        self._initialize()

    @contextmanager
    def _connect(self):
        active = self._transaction.get()
        if active is not None:
            yield active
            return
        connection = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        try:
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA foreign_keys = ON")
            # Rollback journals avoid the WAL-reset bug in older supported SQLite runtimes.
            # Mode transitions can return BUSY without invoking SQLite's busy timeout.
            deadline = monotonic() + 10
            while True:
                try:
                    mode = connection.execute("PRAGMA journal_mode = DELETE").fetchone()[0]
                    if mode != "delete":
                        raise sqlite3.DatabaseError("Persistent event storage requires a rollback journal")
                    break
                except sqlite3.OperationalError as error:
                    remaining = deadline - monotonic()
                    if getattr(error, "sqlite_errorcode", None) != sqlite3.SQLITE_BUSY or remaining <= 0:
                        raise
                    sleep(min(0.01, remaining))
                    # Keep subsequent native waits inside the original setup budget.
                    connection.execute(f"PRAGMA busy_timeout = {max(0, int((deadline - monotonic()) * 1000))}")
            connection.execute("PRAGMA busy_timeout = 10000")
            yield connection
        finally:
            connection.close()

    @contextmanager
    def transaction(self):
        """Serialize a complete local decision, reservation and fill atomically."""
        if self._transaction.get() is not None:
            yield
            return
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            token = self._transaction.set(connection)
            try:
                yield
                connection.commit()
            except BaseException:
                connection.rollback()
                raise
            finally:
                self._transaction.reset(token)

    def _initialize(self) -> None:
        with self._connect() as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS events (
                    sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                    stream_id TEXT NOT NULL,
                    stream_version INTEGER NOT NULL,
                    event_type TEXT NOT NULL,
                    occurred_at TEXT NOT NULL,
                    idempotency_key TEXT NOT NULL UNIQUE,
                    payload_json TEXT NOT NULL,
                    previous_hash TEXT NOT NULL DEFAULT '',
                    event_hash TEXT NOT NULL DEFAULT '',
                    UNIQUE(stream_id, stream_version)
                )
                """
            )
            columns = {
                row["name"] for row in connection.execute("PRAGMA table_info(events)")
            }
            legacy_hashes = "event_hash" not in columns
            if "previous_hash" not in columns:
                connection.execute(
                    "ALTER TABLE events ADD COLUMN previous_hash TEXT NOT NULL DEFAULT ''"
                )
            if "event_hash" not in columns:
                connection.execute(
                    "ALTER TABLE events ADD COLUMN event_hash TEXT NOT NULL DEFAULT ''"
                )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS events_stream_idx ON events(stream_id, stream_version)"
            )
            # Only a genuine schema migration may assign hashes to old events.
            # Blank hashes in the current schema are corruption, including after restart.
            if legacy_hashes:
                self._backfill_hashes(connection)

    @staticmethod
    def _digest(
        previous_hash: str,
        stream_id: str,
        stream_version: int,
        event_type: str,
        occurred_at: str,
        idempotency_key: str,
        payload_json: str,
    ) -> str:
        canonical = "".join(
            (
                previous_hash,
                stream_id,
                str(stream_version),
                event_type,
                occurred_at,
                idempotency_key,
                payload_json,
            )
        )
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def _backfill_hashes(self, connection: sqlite3.Connection) -> None:
        previous_by_stream: dict[str, str] = {}
        rows = connection.execute("SELECT * FROM events ORDER BY sequence").fetchall()
        for row in rows:
            stream_id = str(row["stream_id"])
            expected_previous = previous_by_stream.get(stream_id, "")
            existing_hash = str(row["event_hash"] or "")
            if existing_hash:
                previous_by_stream[stream_id] = existing_hash
                continue
            event_hash = self._digest(
                expected_previous,
                stream_id,
                int(row["stream_version"]),
                str(row["event_type"]),
                datetime.fromisoformat(str(row["occurred_at"])).isoformat(),
                str(row["idempotency_key"]),
                json.dumps(json.loads(row["payload_json"]), sort_keys=True, separators=(",", ":")),
            )
            connection.execute(
                "UPDATE events SET previous_hash = ?, event_hash = ? WHERE sequence = ?",
                (expected_previous, event_hash, int(row["sequence"])),
            )
            previous_by_stream[stream_id] = event_hash

    def append(
        self,
        stream_id: str,
        event_type: str,
        payload: dict[str, Any],
        idempotency_key: str,
        expected_version: int | None = None,
        occurred_at: datetime | None = None,
    ) -> StoredEvent:
        if not all(x.strip() for x in (stream_id, event_type, idempotency_key)):
            raise ValueError("stream, event type and idempotency key are required")
        occurred_at = occurred_at or datetime.now(timezone.utc)
        if occurred_at.tzinfo is None or occurred_at.utcoffset() is None:
            raise ValueError("occurred_at must include a timezone")
        occurred_text = occurred_at.isoformat()
        payload_json = json.dumps(payload, sort_keys=True, separators=(",", ":"))

        with self._connect() as connection:
            owned = self._transaction.get() is None
            if owned:
                connection.execute("BEGIN IMMEDIATE")
            existing = connection.execute(
                "SELECT * FROM events WHERE idempotency_key = ?",
                (idempotency_key,),
            ).fetchone()
            if existing is not None:
                if (
                    existing["stream_id"] != stream_id
                    or existing["event_type"] != event_type
                    or existing["payload_json"] != payload_json
                ):
                    if owned:
                        connection.rollback()
                    raise IdempotencyConflict(
                        "idempotency key was reused with different input"
                    )
                if owned:
                    connection.commit()
                return self._row(existing, replayed=True)

            row = connection.execute(
                """
                SELECT stream_version, event_hash FROM events
                WHERE stream_id = ? ORDER BY stream_version DESC LIMIT 1
                """,
                (stream_id,),
            ).fetchone()
            current_version = 0 if row is None else int(row["stream_version"])
            previous_hash = "" if row is None else str(row["event_hash"])
            if expected_version is not None and current_version != expected_version:
                if owned:
                    connection.rollback()
                raise StreamVersionConflict(
                    f"expected stream version {expected_version}, found {current_version}"
                )
            next_version = current_version + 1
            event_hash = self._digest(
                previous_hash,
                stream_id,
                next_version,
                event_type,
                occurred_text,
                idempotency_key,
                payload_json,
            )
            cursor = connection.execute(
                """
                INSERT INTO events(
                    stream_id, stream_version, event_type, occurred_at,
                    idempotency_key, payload_json, previous_hash, event_hash
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    stream_id,
                    next_version,
                    event_type,
                    occurred_text,
                    idempotency_key,
                    payload_json,
                    previous_hash,
                    event_hash,
                ),
            )
            row = connection.execute(
                "SELECT * FROM events WHERE sequence = ?",
                (cursor.lastrowid,),
            ).fetchone()
            if owned:
                connection.commit()
            return self._row(row)

    def find(self, idempotency_key: str) -> StoredEvent | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM events WHERE idempotency_key = ?",
                (idempotency_key,),
            ).fetchone()
        return None if row is None else self._row(row)

    def load(self, stream_id: str) -> list[StoredEvent]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM events WHERE stream_id = ? ORDER BY stream_version",
                (stream_id,),
            ).fetchall()
        return [self._row(row) for row in rows]

    def verify_stream(self, stream_id: str) -> bool:
        previous_hash = ""
        for event in self.load(stream_id):
            payload_json = json.dumps(
                event.payload, sort_keys=True, separators=(",", ":")
            )
            expected = self._digest(
                previous_hash,
                event.stream_id,
                event.stream_version,
                event.event_type,
                event.occurred_at.isoformat(),
                event.idempotency_key,
                payload_json,
            )
            if event.previous_hash != previous_hash or event.event_hash != expected:
                return False
            previous_hash = event.event_hash
        return True

    def backup_to(self, destination: str | Path) -> None:
        """Create a new snapshot without replacing an earlier backup or source."""
        if self._transaction.get() is not None:
            raise RuntimeError("Create a backup outside an active event transaction")
        destination = Path(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("xb"):
            pass
        try:
            with self._connect() as source, closing(sqlite3.connect(destination)) as target, target:
                source.backup(target)
        except BaseException:
            destination.unlink(missing_ok=True)
            raise

    def streams_with_latest_type(self, event_types: set[str]) -> list[str]:
        if not event_types:
            return []
        placeholders = ",".join("?" for _ in event_types)
        query = f"""
            SELECT e.stream_id
            FROM events e
            JOIN (
                SELECT stream_id, MAX(stream_version) AS version
                FROM events GROUP BY stream_id
            ) latest
            ON latest.stream_id = e.stream_id AND latest.version = e.stream_version
            WHERE e.event_type IN ({placeholders})
            ORDER BY e.stream_id
        """
        with self._connect() as connection:
            rows = connection.execute(query, tuple(sorted(event_types))).fetchall()
        return [str(row["stream_id"]) for row in rows]

    @staticmethod
    def _row(row: sqlite3.Row, replayed: bool = False) -> StoredEvent:
        return StoredEvent(
            sequence=int(row["sequence"]),
            stream_id=str(row["stream_id"]),
            stream_version=int(row["stream_version"]),
            event_type=str(row["event_type"]),
            occurred_at=datetime.fromisoformat(str(row["occurred_at"])),
            idempotency_key=str(row["idempotency_key"]),
            payload=json.loads(str(row["payload_json"])),
            previous_hash=str(row["previous_hash"]),
            event_hash=str(row["event_hash"]),
            replayed=replayed,
        )
