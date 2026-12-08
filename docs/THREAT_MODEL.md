# Local paper workspace threat model

Current extensions: [paid/free models, reviewed memory and research tools](SMART_AGENTS_20261007.md).
Saved preferences and retrieved news remain untrusted data. Only reviewed lessons
enter future memory context; lessons cannot modify risk or execution settings.
External personal-memory transmission requires explicit context consent. Model
connections have separate per-agent session credentials and paid billing consent.
Earlier personalized chat replies follow the same consent boundary and are
excluded after memory/profile changes or source expiry; legacy replies stay local.
OpenBB uses an isolated keyless SDK process; other research tools use fixed HTTPS
endpoints. No model output chooses an endpoint, runs code or submits a broker order.

Current source-review scope: one computer, daily US equity/ETF research in USD,
local simulated fills and required human approval. Assets include the process
pairing key, per-agent session model keys, workspace membership, source data, account limits,
configuration, research, decisions and journal. Trust boundaries are browser ->
loopback bridge -> SQLite, with optional explicitly requested Finnhub quotes,
Alpaca IEX history and consented OpenRouter explanations. No external broker is active.

| Threat | Implemented control | Residual boundary |
|---|---|---|
| Browser-session theft / replay | Runtime-only hashed eight-hour sessions, HttpOnly cookie plus dashboard-origin proof, exact Origin/Host, connect epochs and logout revocation | Same-origin malicious scripts/extensions or OS malware remain trusted-computer risks; no hosted authentication claim |
| Cross-origin requests / DNS rebinding | Exact Origin/Host, random bearer pairing and loopback bind | No hosted authentication or network-exposure guarantee |
| Incomplete HTTP requests / worker exhaustion | Five-second socket inactivity timeout before header/auth parsing; at most 16 active connection workers; excess connections closed | A hostile local process can still temporarily occupy all slots; no internet-service DoS claim |
| Cross-workspace access | Server-owned identity and persistent permission checks | Hosted identity/session isolation unimplemented |
| Replayed order / concurrent spending | Proposal identity, deterministic shared risk and atomic SQLite transaction | Real broker reconciliation and realistic fills unimplemented |
| Forged/stale/future evidence | Source labels, timestamp validation, frozen versions and freshness checks | Manual CSV provenance, exchange calendar and corporate actions are not independently verified |
| Provider quota exhaustion | Shared model budget across all agents reserved durably before network IO; cooldown, bounded requests and no paid fallback | User must verify current free entitlement; real-key smoke tests pending |
| Credential leakage | Per-agent model keys in bridge memory or explicit current-user Windows DPAPI vault, excluded from snapshots/browser storage/journal; no automatic cross-agent credential reuse; quote/history keys in server environment | Local malware, extensions and administrators are outside the guarantee; no encrypted hosted vault |
| Research disclosure | Explicit model transmission consent; frozen summaries and evidence only; no requests merely from selecting an agent or entering a key | OpenRouter/routed-provider retention and terms remain external; source descriptions may contain private text |
| Prompt injection / model authority | Bounded structured text, current-version and connection checks; no model tools, permission, risk or order authority | Five agents may use different OpenRouter keys/models but share evidence and are not independent verified forecasts; model accuracy is unverified |
| Stale model explanations | Agent connection rotation/removal invalidates that agent's explanations; restart invalidates all session connections; required missing evidence blocks operational use | Previously saved explanations remain in the local append-only journal |
| UI/script injection | React renders text; CSV export neutralizes formulas | Latest browser review and hosted CSP/deployment gates pending |
| Partial write / crash | Atomic fill/fee/journal writes, idempotent recovery and tested backup restoration | External-broker crash/reconciliation tests required before any activation |
| Ledger tampering | Audit hash chain blocks corrupted operations | An administrator can rewrite data and all hashes; this is not immutable storage |
| Build dependency compromise | Reviewed local source/config inputs; dependency audit recorded | Unpatched braces development advisory remains open; do not process untrusted build/config inputs |
| Lesson mistaken for executable data | Fictional teaching values isolated in the browser; no bridge, key, storage, import or order calls | Lessons do not establish suitability, performance, or readiness of real data |

Fonts and artwork are bundled locally; there is no automatic Google Fonts request.
Provider endpoints are fixed HTTPS routes with redirects rejected. History/model
transports ignore proxy environment variables; Finnhub follows system proxy
configuration, so its proxy trust is an operating-system boundary.

The October 6 custom-workspace additions preserve these boundaries: history chart
reads require pairing and VIEW permission, exact bounded query fields and audited
imported symbols. Numeric agent conditions accept only supported measurements,
finite bounded thresholds and fixed comparisons; notes and scripts are never
executed. Changed rules invalidate research-derived promotion. Manual drafts
remain subject to universal account risk and separate human approval.

Read-only AI chat requires per-submission transmission consent, PROPOSE permission,
the user-owned free-model configuration and the shared durable request/cooldown
ledger. Reservations precede network IO without holding a database transaction;
duplicate in-flight IDs cannot make another provider request. Changed model or
workspace evidence discards the response. Structured text validation rejects tools
and action fields, and responses have no execution authority. Historical model
knowledge and response accuracy remain unverified. Python chat is a deterministic
local guide; it is not a free substitute for contextual model reasoning.

A pairing key grants the local owner's authority for that bridge process. Browser
Disconnect forgets the key in that tab; it does not revoke a copied key. Restart
the bridge to rotate pairing credentials and clear session model credentials;
review/remove environment credentials separately. Do not share keys, enable
tunnels or expose ports 8766/3002. Records and backups are not encrypted. See
[privacy](PRIVACY.md), [security](../SECURITY.md) and the historical
[security review](SECURITY_REVIEW_20261004.md) for remaining gates.
