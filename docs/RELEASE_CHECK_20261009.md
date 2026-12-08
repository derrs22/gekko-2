# Privacy and isolated-install check — 2026-10-09

This is a local source-review checkpoint for the self-hosted paper release. It
does not authorize publication, live orders or hosted accounts. The owner asked
to continue and explicitly cancelled shutdown: leave the PC on.

## Corrections

- AI chat now excludes earlier replies unless the request explicitly consents
  to transmitting personal context. Earlier personalized Python/AI answers can
  contain memories, so stripping only the direct memory field was insufficient.
- Consented history must match the current saved-memory version and fresh
  research-source context. Forgotten notes, cleared profiles, learning changes,
  expired sources and legacy replies without a context marker cannot re-enter
  an external request through conversation history. Local transcripts remain
  available. Forget cannot retract information already sent to a provider.
- Adding a note, approving a lesson or receiving a pending lesson preserves an
  unsaved personality form. Its inputs refresh only when the saved profile,
  learning choice or workspace actually changes.
- Configuration/membership operations and backup destinations now close their
  SQLite handles immediately after commit or rollback. Failed connection setup
  also closes its handle; nested event transactions retain the outer connection.
  The fresh Windows install exposed the earlier cleanup failure, and nine
  regressions retain raw handles to prove closure without garbage collection.
- Setup, privacy, contribution, asset and release documents now describe paid
  user-owned AI accounts, independent agent keys, bounded reviewed memory and
  the existing Markets chart accurately. The accepted dark/light design remains.

## Verified locally

| Check | Result |
| --- | --- |
| Supported backend suite | 309 passed; 279 inherited tests deselected |
| Frontend suite | 44 passed |
| TypeScript and scoped lint | Passed |
| Checkout production export | Passed with normal Windows file access |
| Runtime dependency audit | Zero findings on October 9 |
| Complete dependency audit | Seven high development-chain entries from the unpatched braces advisory |

The first sandboxed build could not create a generated Next.js directory
(`EPERM`). The same build passed with normal Windows access; no application or
dependency changes were needed for that environment restriction.

Privacy regressions cover absent/false consent, forgotten memory, cleared
profiles, changed learning choices, expired sources, legacy history and valid
same-agent follow-ups with different questions. The form regression exercises
note addition, approval and background learning before submitting the unchanged
draft, then verifies refresh after an actual saved-profile/learning change.

The development advisory has no patched release listed in the
[GitHub advisory](https://github.com/advisories/GHSA-vfj7-8cjw-p6xm). An unsupported
framework downgrade or hiding development checks is not an acceptable fix.

## Isolated installation and source handoff

The standalone frontend was installed outside both checkouts with a new npm
cache, empty npm configurations and no inherited provider variables. A fresh
`npm ci` preserved the lockfile; all 44 tests, TypeScript, scoped lint and the
production export passed. Legacy authenticated checkout routes were excluded.

The first core wheel built and installed in a fresh Python environment before
Windows temporary database cleanup exposed the handle issue corrected above.
The corrected core then built and installed in a second fresh Python 3.11
environment outside the checkout. Imports resolved from installed site packages,
the installed CLI help and `pip check` passed, and its ephemeral HTTP bridge
rejected unauthenticated requests and untrusted origins. Python chat worked with
no provider call. Missing optional OpenBB packages reported `not_installed` and
blocked the affected request. The bridge stopped and its database was removed
successfully. Same-host isolation does not count as an independent-computer check.

Browser checks verified the restarted paired workspace, all five memory/scoped
AI panels at 390px in both themes, desktop personality controls and Tab/Escape.
Dark appearance, motion and the default viewport were restored; no owner profile,
limits, engines, orders or API credentials were changed. Browser warning/error
inspection was empty. No shutdown helper was started.

The final handoff is `gekko2-source-review-20261009-privacy-final.zip`, an
allowlisted source-review archive with per-file hashes, private/runtime exclusions
and checked package-local documentation links. Its non-documentation content
matches the corrected installed core candidate, and every frontend file matches
the freshly installed/built frontend candidate. Final changes reconcile only
documentation. Earlier archives remain unchanged. Local raw check evidence is in
`dist/isolated-core-20261009-storage/` and
`dist/isolated-setup-20261009-retry/`; these are excluded from the archive.

## Remaining public-release inputs

- A real user-owned AI/model and credential-dependent data-provider acceptance
  check; development remains free or mocked. No real paid request was made.
- An independent-computer setup/paper-cycle/export check.
- Maintainer review of generated-artwork and dependency redistribution, private
  security reporting contact, GitHub destination and final publication approval.
- Resolution or explicit release review of the upstream development advisory.

The supported product remains a US-equity, USD, completed-daily-history local
paper simulator. AI explains; deterministic checks retain risk and execution
authority. Crypto, intraday, hosted multi-user accounts and live brokerage orders
remain outside this release. See [release gates](RELEASE_READINESS.md).
