# Backup and recovery

The runtime database is private. Do not add it to Git, source bundles or issue reports.
SQLite backups must include all tables (membership, configuration, events), not only journal exports.

## What the backup includes

A database backup contains your settings, downloaded data, agent choices and
memory, paper records, request counters, and nonsecret connection preferences.
It does **not** contain API keys or the separate Windows DPAPI credential file
beside the working database (`<database>.credentials.<namespace-hash>.dpapi`).
It also does not contain the bridge's runtime pairing key or a starter handoff
ticket. Do not add credentials to a backup command, CSV export or source archive.

Remembered credentials belong to the Windows user, database path and
workspace/user identity that saved them. Restoring the database under a new path
does not restore usable keys, even if you copy the protected file. Reconnect your
own accounts after recovery and choose **Remember on this computer** again.
The five AI agents have separate slots; saving one does not configure the others.
An account that is still connected in the running bridge can be remembered
without copying its API key again. Remembering an already connected account
does not rotate its active connection revision. Restoring after restart creates
new session revisions; neither action makes a provider request.

Session-only credentials disappear when the bridge stops. Remembered credentials
can restore automatically on an ordinary restart at the original path under the
same Windows user. API keys are not saved in plaintext, browser storage or SQLite;
secure remembering has no plaintext fallback. If Windows cannot decrypt the
protected file, reconnect or explicitly forget the saved connections.

Forgetting saved connections writes disabled markers to the database before
attempting encrypted-file deletion. The markers prevent saved or environment
credentials from silently returning after a failed deletion. Keep the current
database if deletion failed and resolve the reported file-permission problem;
the encrypted file can still exist. Restoring an older database also restores its
older connection preferences, so verify the connection state again. Local forget
does not revoke keys at their providers or delete older backup copies.

## Create a consistent backup

From the project root, with the bridge running or stopped:

```powershell
if (-not (Test-Path -LiteralPath 'workspace-data/paper.sqlite3' -PathType Leaf)) { throw 'Working database not found; check the selected database path.' }
$backupName = 'paper-' + (Get-Date -Format 'yyyyMMdd-HHmmss-fffffff') + '.sqlite3'
$backupPath = Join-Path 'workspace-data/backups' $backupName
.venv\Scripts\python.exe -c "import sys; from gekko2.event_store import SQLiteEventStore; SQLiteEventStore(sys.argv[1]).backup_to(sys.argv[2])" 'workspace-data/paper.sqlite3' $backupPath
if ($LASTEXITCODE -ne 0) { throw 'Backup failed; keep the working database and earlier backups.' }
```

If the workspace uses an explicit `--database` path, substitute that source path
in both the existence check and command. A wrong missing source must not become
a new empty workspace. Store another copy privately. The SQLite backup API
creates a consistent database snapshot, including active WAL content. Existing
destinations are refused, including the source itself. A failed new backup is
removed; earlier snapshots remain unchanged. Do not call backup inside an active
event transaction.

When upgrading an older WAL workspace, stop its prior bridge before using the
new code. The event store converts to a rollback journal through SQLite; existing
records are preserved and a blocked conversion fails closed. Never manually
remove WAL/shared-memory files or copy only an active database's main file.

## Verify without replacing the working database

Stop the combined workspace with Ctrl+C. Keep the original working database and
backup. Choose the actual backup filename below; the placeholder must be replaced.
Copy it to a new private working file, then serve both the restored workspace and
dashboard. Do not start directly on the backup: startup and an already enabled
scanner can write records.

```powershell
$backupPath = 'workspace-data/backups/REPLACE-WITH-YOUR-BACKUP.sqlite3'
$recoveredPath = 'workspace-data/paper-restored.sqlite3'
if (-not (Test-Path -LiteralPath $backupPath -PathType Leaf)) { throw 'Backup not found; choose an existing snapshot.' }
if (Test-Path -LiteralPath $recoveredPath) { throw 'Recovery destination already exists; choose a new working filename.' }
try {
    [System.IO.File]::Copy((Resolve-Path -LiteralPath $backupPath).Path, (Join-Path (Get-Location).Path $recoveredPath), $false)
    .venv\Scripts\python.exe -m gekko2.local_api --database $recoveredPath --dashboard dashboard/out
} catch {
    throw 'Recovery copy failed; keep the original database and backup. Do not start on a missing file.'
}
```

Open `http://127.0.0.1:3002/#connections` and pair with the newly printed key.
The Windows starter's `--open-browser` flow can instead pair automatically using
a one-use ticket that expires after two minutes; the browser removes the ticket
from the URL before exchanging it. Every bridge restart creates a new runtime
access key, regardless of remembered provider accounts. Do not share that key or
the ticket.

Because this recovery uses a new database path, reconnect AI/provider accounts
and optionally remember them again. Existing free/paid model confirmations must
be reviewed when reconnecting; a database backup is not permission to silently
choose another provider or paid model. Check that limits,
account balances, positions, proposals and journal match the expected snapshot.
The copy is now a working workspace; saved scanner settings may resume and add
events. Stop it if the records do not match. Do not replace the good backup or
create new paper submissions until recovery is verified.

After successful verification, continue using the restored working file. On every
later restart, keep its explicit database argument; the default startup command
would otherwise reopen `workspace-data/paper.sqlite3`:

```powershell
.venv\Scripts\python.exe -m gekko2.local_api --database workspace-data/paper-restored.sqlite3 --dashboard dashboard/out
```

Hash-chain failures or unknown order states must block new submissions, including
after restart. Modern missing hashes remain invalid; startup does not repair them.
Actual legacy schema migration assigns initial hashes atomically, which cannot
prove that the legacy records were historically untampered. Refresh observations
before continuing. Do not manually edit order events to silence a blocker.

For a real provider, startup must reconcile external positions, cash and open orders
before new work; that gate is not fulfilled by this local simulator.
