# Security review — 2026-10-04

Scope: Gekko 2 local paper bridge, current cosmos workspace, outbound quote/history/model transports, SQLite audit/recovery controls and public source packaging. Static review plus 67 passing focused authentication, LLM, quota, history, paper-account, recovery and real-loopback HTTP tests. No real credentials, broker requests, load attack or browser penetration test. Original Gekko 1 was not inspected or modified.

## Findings

1. **Medium project priority; high upstream severity — vulnerable development dependency chain.** Current npm audit reports seven high-severity package entries from a single braces advisory (GHSA-vfj7-8cjw-p6xm, CVE-2026-93687), propagated through micromatch, fast-glob, chokidar, Tailwind and Next ESLint. Production-only npm audit (`--omit=dev`) reports zero known advisories. The inspected paper HTTP path does not pass research/user inputs into this Node glob parser. This is build/lint supply-chain exposure, not demonstrated remote browser or trading execution. The upstream advisory lists no patched braces version. npm suggests incompatible major upgrades/downgrades, so do not apply `npm audit fix --force` blindly. Restrict build/config inputs to reviewed source and validate a compatible dependency remediation separately. The refreshed raw report is DEPENDENCY_AUDIT.json; earlier zero-advisory snapshots are historical.

Primary advisory: https://github.com/advisories/GHSA-vfj7-8cjw-p6xm

2. **Low in loopback-only scope — HTTP connections lack a timeout before authentication.** `make_server` creates a ThreadingHTTPServer; Handler inherits setup without an initial socket timeout. The five-second timeout is only set after headers, authentication and body-length checks for PUT. A local process can keep incomplete-header connections open and consume handler threads before authentication. No exploit load was run. Set a timeout in Handler.setup before header parsing; consider a connection cap if the supported threat model includes hostile local processes. Do not expose this server externally.

3. **Low — threat model does not describe the current implementation.** THREAT_MODEL.md still describes LLM activation as future work and Google Fonts as an external request. The actual code supports consented OpenRouter explanations and bundled local fonts. It should include external research disclosure, session key removal/rotation and prompt-injection controls as current boundaries. PRIVACY.md and SECURITY.md are more current. A private security-reporting destination remains unset and must be established before publication.

## Controls confirmed

- Loopback bind; exact browser Origin/Host; random process-lifetime bearer key and constant-time comparison. Client-supplied tenant or role does not select workspace authority.
- Workspace permissions and paper-only mode enforced server-side. Separate approval, fresh evidence and deterministic account/risk checks; repeated execution and restart recovery do not duplicate fills.
- Session-only LLM keys are excluded from snapshots, browser persistence and database events. Rotation/restart invalidate prior explanations. Model output is bounded structured text without tool or order authority.
- Explicit outbound model consent; free-model gates, durable quotas and cooldown; fixed HTTPS endpoints and redirect rejection. Finnhub uses the default system proxy behavior, unlike history/model transports; this is an OS trust/configuration limitation, not a demonstrated credential leak.
- SQLite parameter binding and transactional writes; ledger corruption blocks audited operations. Hashes cannot protect against a local administrator rewriting the entire database and hash chain.
- React renders research/model strings as text; no eval or dangerouslySetInnerHTML found in the cosmos components. Source-review bundle allowlists exclude runtime databases, logs and private references.

## Limits and recommendation

No critical issue or authentication/approval bypass was found in this review. This is not proof of absence. Local database files are not encrypted; local malware, browser extensions and administrators remain outside the isolation guarantee. No latest-browser penetration test, real-provider credential test, original cloud/Firebase deployment audit or hosted/live security certification was performed. Continue only within the supported local paper scope; resolve the development advisory plan, initial socket timeout and stale threat model before calling the release security review complete.

## Remediation update — 2026-10-05

Finding 2 is addressed: Handler.setup applies a five-second socket inactivity
timeout before parsing headers/authentication, and a bounded semaphore caps active
connection workers at 16. Focused regression checks cover an incomplete unauthenticated
request expiring without a write and an excess connection closing without a write.
This does not prove resistance to sustained hostile local traffic.

Finding 3's stale implementation description is corrected in THREAT_MODEL.md:
current consented model disclosure, session-key invalidation, bundled fonts and
local-only authority are documented. A private reporting destination still needs
maintainer input before publication.

Finding 1 remains open. npm metadata still lists braces 3.0.3 as latest and the
audit still lists seven high package entries from the same advisory. No compatible
patched version was found in this check. No forced major dependency change was
applied and no remediation claim is made. Browser, real-provider and hosted/live
security claims remain outside this pass.

## Advisory follow-up — 2026-10-06

Fresh npm audits report **zero runtime findings** (`--omit=dev`) and **seven high
package entries in the full audit**, all tracing to one advisory. The
[official braces advisory](https://github.com/advisories/GHSA-vfj7-8cjw-p6xm),
checked today, affects versions through 3.0.3 and lists **no patched version**.

Two independent development dependency roots remain:

- `tailwindcss@3.4.13` → `chokidar@3.6.0` → `braces@3.0.3`, plus its
  `fast-glob@3.3.3`/`micromatch@4.0.8` paths to the same braces package.
- `eslint-config-next@16.3.8` → `@next/eslint-plugin-next@16.3.8` →
  `fast-glob@3.3.1` → `micromatch@4.0.8` → `braces@3.0.3`.

Latest supported Next lint metadata still retains this glob dependency. Tailwind
4 removes its separate chain but requires a CSS compatibility migration and
cannot clear the Next root. No small supported migration preserving the current
Next/React-hook checks and styling was found; no package/config change, forced
upgrade/downgrade or dependency override was applied.

Tailwind's source globs are fixed repository literals; the Next lint configuration
does not supply a custom `settings.next.rootDir` glob. No dashboard input path
into these parsers was found. This supports local source-build/lint availability
exposure, not demonstrated remote paper-service exploitation. Keep build/config
inputs reviewed, bound and isolate build jobs, and serve the exported `out`
directory for paper operation. These controls do not fix the dependency;
**the upstream blocker and finding 1 remain open**.
