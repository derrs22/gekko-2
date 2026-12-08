# Paper recovery correction — 2026-10-09

This checkpoint covers local paper recovery. It preserves the accepted interface,
the original project and the instruction to keep the PC on. It does not enable
broker access, real execution or automatic strategy changes.

## Corrected behavior

Restarting a modern event database no longer fills in missing audit hashes.
Previously, clearing a stored hash could make a damaged entry appear valid after
restart. Modern missing or mismatched hashes remain invalid, and the paper desk
blocks submission when the review ledger fails its audit.

Initial hashes are assigned only when migrating a schema that did not contain
the hash column. Schema changes and legacy hash assignment now commit together;
invalid legacy JSON rolls back the migration. Canonical JSON and timestamps are
used consistently. Initial legacy hashes cannot establish that the old records
were historically untampered.

Reconciliation now resets accumulated fill notional to the reconciled quantity
and average price. For example, a reconciled four shares averaging $110 followed
by one share at $120 now produces five shares averaging $112, including after
restart. The prior implementation could report $64 when two earlier fills at
$100 were known, or $24 when no earlier fills were known.

Backups use a new destination and refuse to overwrite an earlier snapshot or the
working database. Failed new backups are removed after both database handles
close. Backup inside an active write transaction is rejected immediately instead
of waiting indefinitely on that transaction.

The [recovery guide](BACKUP_RECOVERY.md) now checks paths, generates a unique
backup name, verifies a separate working copy and serves the dashboard during
recovery. Copy failure cannot start an empty recovery workspace. The restored
database argument must be retained on later restarts. The original snapshot is
kept private and unchanged during verification.

## Verification

| Check | Recorded result |
| --- | --- |
| Supported Python suite | 328 passed across 29 files; zero failures or skips |
| Recovery/storage/desk focused checks | 36 passed before the added desk audit integration case; that case also passed |
| Reconciliation/execution/recovery/analytics checks | 36 passed |
| Recovery guide's copy controls | Four disposable-file cases passed: success, existing destination, missing source and disappearance during copying |
| Restored startup arguments | Correct database/dashboard paths and interrupt cleanup verified with mocked services |

The regression checks failed before correction: modern hashes were repaired,
legacy canonical hashes did not verify, malformed legacy data was accepted,
existing snapshots were overwritten and reconciled prices were wrong. The active
transaction backup reproduction did not return within five seconds and was
terminated in a disposable test process; the corrected call rejects it immediately.

Tests used disposable databases and an empty user home. The full suite allowed
196 connections and 30 binds to disposable loopback services; it blocked provider
traffic and both access/binds to the owner's ports, with zero guard violations.
No fictional limits, orders or records were added to the owner's workspace.
PowerShell recovery-copy checks preserved the source hash and refused existing
destinations. Real recovery startup was replaced by a marker in those checks;
actual local-server startup/stop behavior is covered by the supported suite.

No frontend source or dependency changes were made, so the preceding frontend
build and visual checks were not repeated as evidence for this backend correction.
This is Windows-host verification; another computer and Linux remain unverified.
The source-review handoff is `gekko2-source-review-20261009-recovery-final.zip`.

## Remaining release gates

The existing [dependency checkpoint](DEPENDENCY_CHECK_20261009.md) remains valid
for its dated dependency inventory; this correction adds no dependency. The
unpatched frontend development advisory, real user-owned provider/model
acceptance, another computer and maintainer publication inputs remain open.
The prepared workflow has not run on GitHub. No publication or deployment is
performed by this pass.
