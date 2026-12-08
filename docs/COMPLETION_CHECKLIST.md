# First release completion checklist

Updated 8 December 2026. Target: self-hosted paper trading, Apache License 2.0.
This is the current checklist. Use [capabilities](CAPABILITIES.md) for available
functions; dated reports and blueprint entries are historical evidence.

## Completed locally

- [x] 19 October first-run correction: Markets and detailed research share explicitly saved shares/stop assumptions, while preserving automatic research enablement and cadence. Prepared research drafts visibly become outdated after bound history or agent settings change; affected approval/simulation controls are blocked. Manual drafts retain separate provenance and checks. See [the current review](FIRST_RUN_REVIEW_20261019.md).
- [x] Current 19 October checkout: 631 supported backend and 131 frontend tests, scoped lint, TypeScript and the isolated public production build pass. Same-host fictional dark/light desktop/mobile checks verify shared 5-share/5-percent-stop assumptions in Markets and detailed research, automatic research remaining off, reload persistence, current quote/pending draft and changing Owl to Manual marking that draft outdated with approval disabled. Real-account and independent-device acceptance remain open. The matching private package and installed export are recorded in the current review.
- [x] Preserve the original @types/json5 0.0.29 MIT notice and credited definition with exact published/source byte matches. Offline frontend notices now cover 422/426 installed locations; optional Python remains 58/59. Refresh official ESLint peer evidence on 19 October: React, Import and JSX accessibility plugins still block ESLint 10; retain the reviewed rules without forced peers or an unsupported upgrade.
- [x] 18 October reopening/history-fit correction: safely reopen the matching running workspace; restore browser pairing with both a protected cookie and origin-specific random proof, with bounded expiry and explicit revocation; show exact completed bars and saved lookback requirements before timeframe saving and stock research. Blocked storage preserves ordinary pairing; no setting changes automatically. See [the current checkpoint](REOPEN_HISTORY_FIT_20261018.md).
- [x] 18 October checkpoint: 631 supported backend and 120 frontend tests, scoped lint, TypeScript and the isolated public production build pass with fictional credentials and disposable workspaces. Same-host dark/light desktop/mobile checks verify reload/reopen, restart expiry, Disconnect, exact counts, short-history repair and mixed-technique fit. A matching private test handoff is recorded in that checkpoint; these checks do not establish real-account or independent-device acceptance.
- [x] 17 October usability repair: optional current-user Windows DPAPI credentials for separate AI/data/news accounts, including remembering an already connected key without re-entry; restart restoration and audited disabled markers prevent revoked keys from returning. The launcher offers a one-use, two-minute automatic pairing handoff. See [the current repair](USABILITY_REPAIR_20261017.md).
- [x] A unified stock task fetches available completed history and a current IEX observation, runs deterministic research and shows the chart/findings together. News remains explicit opt-in; drafting, approval and paper execution remain separate. Recoverable provider/input errors no longer disable unrelated connection forms.
- [x] The 17 October checkpoint passed 572 supported backend and 100 frontend tests, TypeScript, scoped lint and the production build. Same-host fictional browser checks confirm automatic pairing with the ticket removed from the URL, Research NVDA with chart/findings, a pending draft with no approval/order, stale MSFT quote warnings with chart/technical evidence preserved, and remembered fake Alpaca restoration after restart. Dark/light desktop and 390-by-844 mobile layouts, motion-off, keyboard recovery and all five separate AI forms were inspected. Independent-device acceptance remains open.
- [x] Independent Gekko 2 workspace; original credentials, data and deployments excluded.
- [x] Loopback dashboard/bridge startup, temporary pairing, authenticated permissions and bounded HTTP workers.
- [x] Audited storage, concurrent writes, repeat-safe execution, restart/key rotation, integrity checks and consistent backup/recovery.
- [x] User-set paper limits, risk-sized buy/exit proposals and separate approval/simulation.
- [x] Completed daily CSV, saved watchlist/charts, four supported techniques and indicator evidence with missing-history blocks.
- [x] Shared saved Daily/Weekly/Monthly research/chart timeframe; frozen evidence and invalidation after changes.
- [x] Volume bars and selected SMA 20 / EMA 50 chart overlays; full-history warm-up, exact tables, dark/light and mobile verification. Pass 393 supported backend and 54 frontend tests, types, scoped lint and production export at the [12 October checkpoint](CHART_LAYERS_20261012.md).
- [x] Five Manual/Python/AI agents, independent optional OpenRouter connections, billing consent and bounded shared AI requests.
- [x] Per-agent numeric AND filters, reminders, reviewed memory and opt-in consented external context.
- [x] Optional keyless OpenBB news, Finnhub/Alpaca company-news connections, quote/history setup and explicit retrieval; no silent fallback.
- [x] Opt-in automatic Alpaca IEX daily-history updates with durable once-per-day claims, unchanged-data version preservation and stop/revocation guards; no AI tokens or execution. See [daily updates](DAILY_HISTORY_SYNC_20261012.md).
- [x] Opt-in all-Python research scanner and user-submitted bounded adaptation; no automatic draft, approval or order generation.
- [x] Paper journal/export, FIFO fills/fees, event-sampled portfolio analysis and honest mark/performance limitations.
- [x] Fictional beginner lesson and state-derived next-step guidance; lesson creates no account or order.
- [x] Accepted orbital dark/light/system interface, all five panels, mobile/keyboard access, motion-off, persistence and WebGL fallback.
- [x] 10 October fresh SDK-free source environment on this Windows host: 391 supported backend tests, pip check, CLI and package reconstruction.
- [x] 10 October fresh locked dashboard install from offline cache: 50 frontend tests, TypeScript, lint and production export.
- [x] Actual export resources and disposable restart/authentication smoke; source hashes, privacy exclusions and local links verified.
- [x] Apache LICENSE/NOTICE, local privacy/security/contributor guides and prepared public-only CI; no publication performed.
- [x] Refresh the complete/runtime npm audits and investigate currently published upgrade paths; record the unresolved warning without suppression.

- [x] 12 October source handoff: 414 supported backend cases in an extracted copy using reused SDK-free test tools; fresh offline locked frontend install passes 62 checks, types, lint and production export. All 23 export assets and source reconstruction verified on this host.
- [x] Daily-sync guides and code included in the source package; missing local Markdown links abort packaging. Development binds to localhost and dashboard-only startup uses the contained server. See [handoff checkpoint](SOURCE_HANDOFF_20261012.md).

- [x] Recover 53 frontend and three optional Python notice gaps using five original upstream license files and exact-version provenance. Offline hash/path/version checks and all 21 focused package cases pass; remaining gaps stay explicit. See [notice recovery](UPSTREAM_NOTICE_REVIEW_20261012.md).
- [x] Final rotary click/keyboard, paired Daily/Weekly/Monthly saves and daily-update enable/status/stop checked with fictional data in dark/light desktop/mobile. Correct motion-off scrolling and mobile focus clearance; 62 frontend checks, types, lint, export and 21 extracted package cases pass. See [browser acceptance](ROTARY_DAILY_ACCEPTANCE_20261012.md).

- [x] Each user can connect session-only Alpaca chart keys in Connections; removal/restart safeguards and waiting daily updates verified. Pass 433 backend and 64 frontend cases, lint, types and export; fictional chart/setup flow in both themes on desktop/mobile. See [chart setup](CHART_CONNECTION_20261013.md).

- [x] 13 October additional notice recovery: original fancy-canvas 2.1.0, keyv 4.5.4 and random-user-agent 1.0.1 licenses preserved with pinned source/archive evidence; 483/491 frontend and 58/59 Python locations now have notices. All 485 frontend/84 Python texts and hashes verified; 21 focused collector/package cases pass. See [additional notices](UPSTREAM_NOTICE_REVIEW_20261013.md).

## Stable release acceptance


- [x] Complete rendered acceptance of the 18 October reopening, reload/disconnect and history-fit correction in dark/light desktop/mobile states. The reproduced static startup stall is fixed with sixteen bounded concurrent handlers. The completed 17 October fictional browser inspection remains its own checkpoint.
- [x] Development dependency-chain correction: fresh isolated npm installation, zero complete/runtime audit findings, 68 frontend cases, lint/types/export and unchanged CSS declarations/order. Exact Next lint rules and original MIT attribution preserved. See [tooling correction](TOOLING_SECURITY_20261013.md).
- [x] Post-tooling browser verification in dark/light, all five panels, keyboard access, theme/motion persistence, mobile navigation and actual WebGL context-loss fallback; one more original notice preserved. See [the follow-up](RELEASE_FOLLOWUP_20261013.md).
- [x] Latest source package: fresh offline frontend install/build, 434 backend and 68 frontend cases; actual fictional CSV import, Daily/Weekly/Monthly charts, five Python stages, separate buy/exit approval, duplicate safety, backup/restart and exact downloaded 26-row journal. Same-host dark-desktop evidence, not real-provider or another-computer acceptance. See [paper acceptance](PAPER_ACCEPTANCE_20261013.md).
- [ ] Supported ESLint migration once React/Import/JSX accessibility plugins publish compatible versions; the 19 October peer check still finds all three blocking. Preserve all 62 rules and rerun clean install/policy checks. Current ESLint 9 end-of-life warning remains explicit.
- [ ] Real user-owned Finnhub/Alpaca data and per-agent OpenRouter checks: timestamps, entitlement, consent, invalid/revoked credentials and restart. Mocked tests do not close this gate.
- [ ] Independent-computer install and a friend's first-session journey using only the source package and guide; complete a disposable paper cycle, restart and CSV export.
- [ ] Follow up on the missing original build dependency notices and optional research data rights.
- [ ] Verify GitHub CI and private vulnerability reporting after publication.

These checks apply to stable release acceptance. See [release readiness](RELEASE_READINESS.md)
for the current public beta scope.
Use [acceptance cases](RELEASE_ACCEPTANCE.md) for the remaining validation.

## Outside this first release

Hosted multi-user accounts, a public paper bridge, real-money/connected broker orders,
approval-off autonomy, crypto/Asia/intraday, general executable strategies and
profitability claims. Exchange calendars, corporate actions, realistic spread/
slippage/gaps, daily marked history and external cash-flow accounting need their
own implementation and verification before those capabilities can be claimed.

The 100-scenario assessment is conceptual; it is not an executed acceptance suite.
See [weakness history](WEAKNESS_REMEDIATION.md) for the original findings and
[current capabilities](CAPABILITIES.md) for present boundaries.
