# First-run and recovery review - 19 October 2026

This pass continues the self-hosted paper beta. It does not expand trading
authority, enable a scheduler, connect a real provider or publish the project.

## Corrections

- Markets and detailed research use one explicit saved shares/stop setting.
  Previously the detailed run used its form values while Markets reverted to
  the scanner defaults. The shared editor uses the existing audited settings,
  preserves automatic research enablement and cadence, and explains that saved
  assumptions apply to scheduled research too. Account limits remain separate.
- Prepared research drafts become visibly outdated when their bound history or
  agent settings change, matching the bridge's existing rejection. Guidance and
  paper-desk controls must not lead users into a known stale approval/simulation.
  Manual drafts retain their separate provenance and checks.
- README, security policy and current acceptance criteria describe automatic
  startup/reopening, bounded browser restoration, optional encrypted credentials
  and the dated dependency evidence consistently. Historical reports remain intact.

## Dependency evidence

The original MIT notice for **@types/json5 0.0.29** is preserved with its unchanged
definition. All published definition bytes match DefinitelyTyped commit
`337587de8c13868283993bfacdcdd1a0f3291e7f`; the original license explicitly
attributes copyright to the contributors named in definition headers. The npm
archive integrity matches the lockfile and official registry. Sources, original
hashes and the unavailable old branch limitation are retained in
[the versioned supplement](UPSTREAM_NOTICE_SOURCES.json).

The offline frontend inventory now preserves notices for **422 of 426** installed
locations. Four remain: @humanfs/types, client-only, language-subtag-registry and
language-tags. The latter two reviewed candidates are not merged: a JSON-only CC0
declaration and an author's current-year license page do not establish pinned
historical coverage for all shipped code. Optional Python remains **58 of 59**,
with sgmllib3k unresolved. Original notices are evidence, not redistribution clearance.

[Official npm metadata](ESLINT_COMPATIBILITY_20261019.json) was refreshed without
installing or executing packages. The latest stable React, Import and JSX
accessibility plugins still exclude ESLint 10. The installed parser, Hooks and
eslint-utils are compatible. Keep the existing reviewed 62-rule configuration;
no forced peers, disabled rules or opportunistic dependency upgrade is applied.
ESLint 9's unsupported status remains a release gate; see
[official support information](https://eslint.org/version-support/).

## Verification and handoff

The complete supported backend suite passes **631 tests**; the frontend passes
**131 tests**, scoped ESLint, TypeScript and the isolated public production build.
New frontend cases exercise shared saved values, preserving scanner state/cadence,
failed-save retry and duplicate guards, generated versus manual draft provenance,
changed history/agents/AI completion and already-open confirmation callbacks.
The notice collector and package checks preserve original text/hash evidence.

The rendered flow ran in a fresh standard-library-only Python environment on this
Windows computer, without pytest, OpenBB or provider SDKs. Markets saved five
shares and a 5% planned stop with automatic research still off at its unchanged
15-minute cadence. Both Markets and the detailed run recorded exactly those
inputs. Reload restored pairing and the saved values. One fictional paper draft
was prepared; changing Owl to Manual then showed Outdated, the specific reason,
a fresh-research recovery link and a disabled approval action. No approval or
simulation was submitted. One mocked current-price request, zero external
provider/model requests and zero orders were recorded.

Dark/light desktop and 390-by-844 mobile checks cover the shared native editor,
labels, keyboard navigation/focus, saved-value summary and existing chart. The
viewport was restored, the disposable session disconnected, and its services
stopped. Browser error/warning capture was empty. Earlier five-agent/WebGL checks
remain their own dated acceptance; those renderers were not changed here.

The matching private package is
`dist/gekko2-friend-test-20261019-first-run.zip`, built from the allowlisted source
and matching public-only export. The preceding local export is retained before
installing this one. Hash verification and extracted checks are retained with raw
logs/screenshots in the ignored `dist/first-run-20261019-evidence/` directory;
owner records, credentials and fixture files are excluded from the ZIP.
The package and fresh Python checks are same-computer evidence, not a second
computer, a fresh Node dependency installation or real-account acceptance.

Real user-account and independent-computer acceptance, remaining rights review,
private security contact, supported tooling and publication approval stay open.
