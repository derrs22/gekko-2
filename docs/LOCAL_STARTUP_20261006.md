# Local startup and dependency correction — 2026-10-06

After the first dashboard build, one terminal command starts the exported site
and authenticated paper bridge together:

```powershell
.venv\Scripts\python.exe -m gekko2.local_api --dashboard dashboard/out
```

Run it from the project folder. Keep that terminal open; Ctrl+C stops both
services. Paper records survive restart, while the temporary pairing key rotates.
The original bridge-only command remains available for development. This does
not install background services, automatic PC startup or a shutdown task.

Both listeners bind to loopback. Startup checks the export and binds both ports
before starting the scanner or printing a key. If binding fails, acquired
listeners close and the process reports the failure. Static requests cannot list
directories, read hidden paths or resolve outside the export. GET and HEAD use
the same host/path checks. A missing export stops before database creation.
An existing bridge-port conflict can initialize a requested new database before
the bind fails; it cannot start the scanner, publish a key or execute a trade.

Startup preserves the existing explicitly enabled Python scanner schedule. It
does not opt in to scanning, fetch data or create/approve/execute orders.

## Dependency review

The lockfile now pins `source-map-js` 1.2.2 and overrides the transitive
`postcss-selector-parser` to 7.1.6. These address the newly reported
[source-map issue](https://github.com/advisories/GHSA-68fv-2mgg-jv7q) and
[selector-parser issue](https://github.com/advisories/GHSA-rj75-hqrm-r3gf).
The selector override crosses its dependency's declared major range; the
production build, frontend checks and byte-for-byte comparison of both compiled
CSS files passed with this project's current styles. Future tooling changes
must recheck that compatibility. Next/ESLint/Tailwind were not downgraded.

The fresh production-only npm audit reports zero findings. The complete audit
still reports seven high package entries from one
[unpatched braces advisory](https://github.com/advisories/GHSA-vfj7-8cjw-p6xm),
reachable through development/build dependencies. This is an open dependency
gate, not a clean full audit. No user-supplied CSS or glob expressions are sent
to these build tools by the released workspace. Audit output is preserved in
DEPENDENCY_AUDIT.json. Dependency metadata and notices were regenerated; the
collector now preserves the required upstream TradingView attribution and
requires review if its version changes.

## Verification

- 203 supported Gekko 2 Python tests passed, including actual loopback HTTP path
  containment, host checks, missing-export startup, bind-failure cleanup,
  Ctrl+C-style stop, scanner stop, key rotation and settings recovery.
- 35 frontend tests, scoped lint, TypeScript and production export passed.
- Both compiled CSS files are identical to the previous accepted build.
- The actual combined CLI reopened the dashboard and bridge against a disposable
  new database; the in-app browser loaded fonts/art/interactive universe without
  new console warnings or errors. Local capture: design/ui-startup-20261006.png.
- Same-host source-package verification is recorded in the local handoff. This
  is not another-computer installation or real-provider/LLM evidence.

Earlier 475-test checkout verification remains historical; the current focused
release suite contains 203 tests. The original Gekko project remains untouched.

Provider/LLM free-entitlement checks, another-computer installation, redistribution
review, maintainer contact and repository publication inputs remain open. These
changes do not enable live trading, a paid service or hosted multi-user access.
