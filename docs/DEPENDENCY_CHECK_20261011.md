# Development dependency check — 11 October 2026

This pass investigated compatible remediation and refreshed the two npm audits.
No dependency, lockfile, lint rule, stylesheet or product implementation changed.
The accepted interface and paper authority are preserved.

## Current result

| Check | Result |
| --- | --- |
| Complete npm audit | Seven high development entries; failing exit status 1 |
| Runtime-only npm audit | Zero known findings; exit status 0 |
| Lockfile | Unchanged; SHA-256 `6655506f796133a0b6d9aed16db09b23aad5b3be308f4b74774f6920074b1c6d` |
| Advisory | GHSA-vfj7-8cjw-p6xm; affected braces through 3.0.3; no patched version listed |
| Public registry | braces 3.0.3, micromatch 4.0.8 and fast-glob 3.3.3 remain the latest releases in those paths |
| Latest Next lint packages | 16.4.0 still depends on fast-glob 3.3.1; it does not remove the affected path |
| Latest Tailwind | 4.3.3 removes Tailwind's own old path; the Next lint path would remain |

The installed Next/Tailwind versions remain 16.3.8/3.4.13. Updating one chain
alone would not clear the complete audit. No incompatible downgrade, custom
dependency alias, local package fork, ignored advisory or disabled lint check was
introduced. A compatible upstream fix or separately validated tooling replacement
is still required to close this gate. The prepared CI retains the full audit and
will continue failing while this advisory is present.

The registry/audit record is in [dependency status](DEPENDENCY_STATUS_20261011.json)
and the refreshed complete report is in [the audit](DEPENDENCY_AUDIT.json).
Audits used isolated empty npm configuration, the public registry, no automatic
fixes and no exceptions. Their UTC timestamp is recorded in the status file;
the heading uses the user's 11 October date in Asia/Kuala_Lumpur.

These are development dependency findings, not a demonstrated provider-facing
exploit or a security certification. The static dashboard is served by Python;
the configured Tailwind/lint inputs do not take trading-user glob patterns.
Zero runtime findings do not clear the build-tooling warning.

## Previous research checkpoint

The patched optional python-dotenv pin, SDK-free core and separate strict
research audit remain described in [the 9 October checkpoint](DEPENDENCY_CHECK_20261009.md).
That research audit was not repeated here. Runtime/package files are unchanged
from the [latest installation check](RELEASE_READINESS.md); no trading/AI provider
request, paid call or original-project access occurred.

Primary references: [upstream advisory](https://github.com/advisories/GHSA-vfj7-8cjw-p6xm),
[Next lint package metadata](https://registry.npmjs.org/@next%2feslint-plugin-next/latest),
[braces metadata](https://registry.npmjs.org/braces/latest) and
[Tailwind migration guidance](https://tailwindcss.com/docs/upgrade-guide).
