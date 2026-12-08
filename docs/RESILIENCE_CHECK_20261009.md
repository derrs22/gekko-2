# Startup and provider resilience — 2026-10-09

This correction keeps the self-hosted paper scope, accepted dashboard and five
agents. No new provider, broker, paid request, deployment or publication is enabled.

## Corrected behavior

The event store now uses SQLite's DELETE rollback journal. Concurrent first opens
retain every writer and a valid audit chain. SQLite converts an existing WAL
database itself before the store can use it; committed records and hashes are
preserved. Transient SQLITE_BUSY during setup is retried using the remaining
ten-second setup budget. Ordinary connection timeout is restored afterward.
Other storage failures and refused conversion stop access and close the handle.

The tested runtime is Python 3.11.9 with SQLite 3.45.1. SQLite documents a rare
WAL-reset corruption issue in older releases under concurrent writes and
checkpointing. Using rollback journals avoids that WAL path without changing the
user's Python installation. This is a preventive change, not evidence of damaged
user records. Rollback mode trades some concurrent read/write throughput for a
simpler supported policy; performance at large multi-user scale is unverified.
See [SQLite's advisory](https://www.sqlite.org/wal.html#walresetbug).

Damaged-database startup now exits with guidance and no raw traceback, scanner,
pairing key or lingering dashboard listener. The damaged file is not repaired or
replaced automatically. Stop prior local servers before upgrading or converting
an existing workspace, and keep a private consistent backup. SQLite owns journal
conversion; never manually remove WAL or shared-memory sidecars.

Overlapping quote and research-news failures preserve the longest existing
cooldown. A late server error can no longer shorten a rate-limit cooldown. The
block survives restart and the requests still count toward the durable budget.
Finnhub nonfinite prices and unrepresentable timestamps become invalid_response,
with a recorded cooldown and no quote, automatic retry or fallback.

## Verification

| Check | Result |
| --- | --- |
| Full supported Python suite | 341 passed across 31 files; no failures or skips |
| Provider-focused checks | 72 passed, including seven new resilience cases |
| Storage/recovery/lifecycle checks | 26 passed, including five new storage cases |
| Startup checks | Seven passed, including damaged-file cleanup |
| Independent code review | No remaining concrete regression found |

The new tests failed against the earlier behavior before correction. They cover
twenty rounds of four simultaneous first writers, actual committed WAL records
and hashes retained during conversion, lock/refusal cleanup, overlapping provider
failures, malformed quote data and damaged-file startup. The original two-writer
startup race reproduced in 58 of 100 synchronized rounds before correction.

Full-suite verification used disposable databases, an empty user home and mocked
providers. Its network guard allowed 196 disposable loopback connections and 32
binds, prohibited providers and the owner's ports, and recorded zero violations.
No fictional limits, orders, credentials or research were added to the owner
workspace. Source-package integrity and focused checks are verified separately;
the source-review handoff is `gekko2-source-review-20261009-resilience-final.zip`.

Frontend source and dependencies are unchanged, so this backend correction does
not repeat the preceding frontend build or replace its visual evidence. This is
same-host Windows verification, not a fresh installation or another-machine test.
The earlier [recovery correction](RECOVERY_CHECK_20261009.md) remains covered by
the full suite. Use the [backup guide](BACKUP_RECOVERY.md) for private snapshots.

## Remaining release gates

The dated [dependency checkpoint](DEPENDENCY_CHECK_20261009.md) remains unchanged.
The frontend development advisory, real user-owned provider/model acceptance,
another-computer/Linux checks, redistribution review, private reporting contact
and repository/publication inputs remain open. The prepared GitHub workflow has
not run remotely. Keep the PC and local workspace running.
