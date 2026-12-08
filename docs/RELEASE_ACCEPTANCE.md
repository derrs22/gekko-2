# First-release acceptance checks

Use [current capabilities](CAPABILITIES.md) to establish the supported scope and
[the completion checklist](COMPLETION_CHECKLIST.md) for outstanding release
inputs. Dated checkpoints below are evidence history, not separate current
status lists.

Status: private source review. A test/build result is not a public-release approval. Record the package name, browser/OS, date and evidence for each completed check. Use disposable paper data and your own provider accounts. Never put API keys, pairing keys or private trade exports in issue reports.

## Current return-to-workspace checks - 18 October 2026

The current entry point is **Start Gekko 2.cmd** in a fully extracted prebuilt ZIP.
A new bridge startup pairs its browser with a one-use ticket; launching again
reopens only a matching running workspace. In the same browser, verify reload and
new-tab restoration while the protected session is valid. After Disconnect or a
bridge restart, the old browser session must not restore. A new startup handoff
or the current temporary terminal key can pair again; old keys and tickets fail.
Do not delete workspace data to resolve an occupied port.

For remembered Windows provider accounts, verify restoration after a supported
restart without re-entering the API key. Session-only accounts must clear.
Removal/forget must prevent old credentials from returning. Do not mistake
browser pairing for provider-key storage or real-provider entitlement.

Before saving Weekly or Monthly, inspect exact completed-bar counts and each
selected technique's saved lookback. The draft must not change chart/research
settings until Save. Insufficient CSV input must show recovery guidance; a
connected IEX source can explicitly attempt its due daily refresh without
silently retuning or guaranteeing enough history. A compatible selected technique
must remain usable alongside one that lacks enough bars. These local checks are
recorded in [reopening and history fit](REOPEN_HISTORY_FIT_20261018.md).

## Current orbital controls — 2026-10-10

The latest interface uses a draft-and-save timeframe dial, technique inspectors,
connected agent portraits, journal source controls and a connection map. Verify
that timeframe selection alone writes nothing, Save persists the shared chart and
research setting, and an outdated version cannot overwrite a newer choice.
Technique focus/opening must not select an entry rule. Arrow/Home/End exploration
must not activate journal or connection actions until Enter, Space or a click.
Keep the existing per-agent configuration, approval and simulation checks below.

Local browser checks passed in both themes on desktop/mobile, including all five
panels, keyboard focus, reload persistence, reduced motion and WebGL context loss.
The finish gate recorded 50 frontend tests, lint, types and production export.
These are same-host results; independent-machine and real-provider checks remain
separate. The first-setup guide describes the current controls.

## Current smart-agent checkpoint — 2026-10-07

The supported implementation includes five separate free/paid AI connections,
adjustable shared request caps, persistent reviewed memory and explicit external
context consent. Keyless OpenBB retrieval recorded ten public articles in the
browser. Verified local evidence is 293 supported backend tests, 43 frontend
tests, scoped lint, TypeScript and production export. This does not establish
real user-key/model acceptance or another-computer installation. Older dated
checkpoints below are historical; criteria 9–10 and 14–15 cover the current scope.

## Current orbital interface checks completed — 2026-10-05

The local browser finish gate passed in dark/light at 1440×900 and 390×844, with additional light checks at 320×740, 768×1024 and the corrected 701×900 layout. All five matching agent dialogs passed in the four theme/size combinations. Verified arrow/Home/End selection, Escape focus return, modal Tab wrapping, detached-opener route-focus fallback and persisted theme/motion preferences. Motion-off/reduced-motion CSS was stopped; reduced-motion GPU captures were byte-identical. Dialogs paused both animation layers. Actual WebGL context loss left static art and usable agents; reload restored Three.js. No new console errors or warnings appeared after the final reload; the history retains an earlier shader warning from the superseded bundle.

The fictional no-signal practice lesson finished in waiting with an original reflection and zero order/account/provider writes. Current captures are `docs/design/ui-orbital-{dark,light}-{desktop,mobile}.jpg`; full scoped evidence is in the local `docs/design/UI_VALIDATION.md`. These design files are intentionally excluded from the public source archive. This closes the orbital shell portion of check 2 below, not paired operational forms, file import/download, provider entitlements or public-release acceptance.

## Operational acceptance checkpoint — 2026-10-06

Paired paper buy/exit, actual CSV chooser, completed Edge download, restart/key
rotation, backup recovery, customization, Manual/freshness blocks, adaptation and
scanner now verified. CSV read races and retained pairing after 401 were corrected.
25 frontend tests, lint, TypeScript and production export passed. See
[current evidence](OPERATIONAL_ACCEPTANCE_20261006.md) for exact scope and limits.
Real-provider/LLM browser checks 9–10, another computer and publication inputs
remain open. Earlier dated entries are historical.

## Acceptance criteria and remaining external checks

1. Start the packaged dashboard and bridge using QUICKSTART.md. Verify the automatic handoff, safe reopening, protected reload restoration and revocation behavior above. When manual recovery is needed, a wrong or previous-runtime key must fail and the current temporary key must pair. Restart rotates the key; a new startup handoff can pair without typing it.
2. Inspect desktop and narrow mobile layouts in dark/light/system themes. Text, form labels, errors and keyboard focus must be readable; dialogs must open/close by keyboard and return focus. Reload must retain theme. Motion-off and a WebGL-unavailable browser must retain usable controls.
3. Follow Your next paper step through Connections, Strategies and Journal. Journal must default to Paper desk; Fictional preview must be separate. Configure paper capital, trade/portfolio risk, exposure and fees. Invalid or impossible limits must be rejected without changing saved values. Preview/example records must remain distinguishable from durable paper records.
4. Import a valid completed daily CSV via the file picker, then remove its watchlist symbol. The removal must invalidate research, preserve audit history and leave existing positions intact. Try a malformed or oversized file; it must show an error without overwriting history.
5. Select presets and indicators. Save a bounded parameter change; reload must retain it. Daily VWAP must explain that intraday data is required, and OHLC indicators must show unavailable when fields are missing.
6. Run deterministic research with recent history and a fresh observation. It must create no proposal or order automatically. A Manual agent must pause the run. A stale run or moved quote must prevent proposal preparation.
7. Prepare a candidate, approve research, and separately confirm simulation. Verify risk-sized quantity, position, cash and fees. Repeat the action: no duplicate fill. Refresh all required observations, then use Prepare exit to inspect the prefilled position symbol/quantity and simulate an exit with separate approval. The shortcut itself must create no draft or order. Restart must recover records.
8. Enable the local scanner deliberately. It must create research only, not fetch provider data, create drafts or trade. Disable it and confirm no further due scans. LLM/Manual choices must pause automatic scanning.
9. Open an agent in My team and choose AI. Test Free with that agent's own OpenRouter key, `provider/model:free` and free-plan confirmation. A user-owned Paid connection requires explicit acknowledgement of charges; no paid development request is required. Connecting must make no model request and must clear the password field; neither browser storage nor downloaded records may contain the key. Save the engine and repeat with different keys/models for other agents. No agent may silently borrow another's key. Complete explicit destination-labelled consented explanations for each selected AI stage before preparing a proposal, and verify chat uses the selected connection. Confirm shared defaults of 40/day and 12/minute and that changing caps preserves already counted attempts. Request caps must not be presented as dollar spending caps.
10. Remove/rotate one agent's model connection, or restart the bridge. The affected agent's previous explanations must not authorize an unfilled AI research proposal; unrelated agent connections must not be silently removed or borrowed. Restart clears session-only keys; explicitly remembered keys restore only in their own slots for the same Windows account and database path. Removal/forget must prevent restoration. Provider errors must not select a paid replacement or retry automatically.
11. Save adaptation ranges and test both automatic and review modes. Out-of-range/no-op changes must fail; review mode must wait for a configuration decision. Applying invalidates old research/proposals, preserves account limits and records before/after signal evidence. This is not a performance claim.
12. Export journal CSV and verify a file actually downloads and opens. Compare rows/source attribution with the workspace; include quoted/multiline notes. A rendered button or a unit serialization test alone does not satisfy this check.
13. Stop the bridge. The dashboard must show connection failure and stop operational actions; starting/pairing again must recover saved paper data. Follow BACKUP_RECOVERY.md with a disposable backup and verify account, membership and audit records.
14. In a disposable workspace, save the shared portfolio profile and different notes for two agents. Restart and verify persistence and separate recall. Enable learning deliberately, record a suggestion and verify it stays pending until approved; forgetting must remove active recall while preserving audit history. Confirm no profile or memory action changes risk, permissions or orders. An AI request must name the outside provider/model and request fresh consent when memory or research context changes. Mocked payload checks must exclude persistent context when `contextConsent` is absent or false and discard answers whose relevant context changed in flight. This is reviewed retrieval, not model-weight retraining.
15. Verify OpenBB shows not installed without the optional research packages, then becomes the default keyless news source after installation and bridge restart. Enabling or selecting a platform must not fetch news. Explicitly consent to a public symbol fetch; verify links, publication/retrieval timestamps and source attribution. Finnhub/Alpaca account setup must clear password fields, honor the session-only or explicit Windows remember choice and coexist without silent fallback; credential-dependent checks remain pending until supplied by the user. Missing, disconnected or cooling-down tools must block affected Owl online AI requests. Expired source recall must not appear as fresh research, and titles/excerpts must never be labelled verified full articles, filings or execution prices.

16. In Connections, connect a disposable chart account under **Your chart data**.
    Password fields must clear and connecting must make no provider request. Fetch
    a symbol explicitly in My team; inspect candles, volume and selected moving
    averages in Markets with Daily/Weekly/Monthly. Enable daily updates, remove the
    chart connection and verify saved bars remain while updates wait. Restart
    clears session-only keys and preserves saved history. Explicitly remembered
    accounts can restore on the same Windows account/path; removed keys must not
    return. Reconnect resumes eligible updates without relabeling saved CSV.
    Invalid/partial credentials and non-owner connection changes must be rejected.
    No credential may appear in snapshots, journal records or browser storage.
    Removing/replacing an account during a request must discard its response,
    including reconnecting the same credentials. News/AI keys cannot fill this gap.
    Local mocked acceptance is recorded in [chart setup](CHART_CONNECTION_20261013.md);
    real-account acceptance remains separate.

## Real-provider checks — pending

Development verification uses free public sources or mocked calls. Real
user-owned acceptance still needs one confirmed-free Finnhub quote, one Alpaca
IEX history request and a consented OpenRouter explanation on the user's chosen
free or explicitly approved paid plan. The keyless OpenBB browser smoke check
already passed; Finnhub/Alpaca research-news credentials need their own acceptance.
Check timestamps, symbol/model and source attribution against the provider. Test
invalid/revoked credentials and an unavailable model without exposing secrets.
Quota/cooldown behavior is covered with injected tests; do not intentionally
exhaust a real account to produce a 429. IEX coverage, exchange calendar,
corporate actions, full-article verification and model quality are not established
by these smoke tests.

## Another-computer check — pending

Have a tester use only the source archive and QUICKSTART.md on a separate supported machine. Install, start both services, pair, complete a disposable paper cycle, restart and export CSV. Record any undocumented prerequisites. Same-host extracted builds and fresh Python environments do not count as another computer.

## Publication checks — pending

Maintainer confirms GitHub destination, private security reporting channel, dependency and generated-artwork redistribution policy, and release approval. Optional donation links are external and need no app login. No real-money, hosted multi-user, autonomous optimization, crypto/intraday or additional connector capability may be implied by the first release.

## First-session automated acceptance — 2026-10-05

The guided implementation is complete within the current paper scope. A real
loopback HTTP test starts with an empty disposable $500 workspace, saves limits
and a supported strategy, rejects malformed CSV without a write, and records a
no-signal run without a draft or position. A separate fictional qualifying
history leads to a risk-sized candidate; research creates no order. Execution
without approval and execution with a stale quote both fail without a fill.

With a $50 reference, $49 planned stop and 10 bps entry fee, the simulator caps a
requested ten shares at 4.7619 fractional shares under the $5 risk budget. Entry
cash is $261.666905 and fees are $0.238095. Restart recovers the position and rejects
the former key. A separately approved exit at the unchanged fictional price leaves
no position, $499.523810 cash and $0.476190 total fees. Repeated buy/exit requests
create no duplicate fill or fee; a second restart recovers final account state.
This is simulator/process evidence, not market or performance validation.

The teaching lesson now includes entry fees in planned risk. Its deliberate
whole-share example sizes four shares ($4.20 planned risk, $0.20 entry fee and
$299.80 remaining cash); it explains fractional simulator sizing and excludes
exit fees, gaps and slippage from that illustrative risk figure.

Seven frontend navigation regressions cover setup, manual/disconnected LLM,
missing/old/future prices, stale run versions, separate approval/simulation,
expired drafts, unknown accounts, positions/journal and valid no-trade outcomes.
Navigation reads state only and cannot submit commands. Guided actions focus the
destination heading; position exit shortcuts only prefill symbol/quantity.
Journal defaults to Paper desk with separate Paper records and Fictional preview.

Historical first-session automated verification: 427 checkout Python tests, 16
frontend tests, scoped lint and production build passed. The final orbital
revision passes 23 frontend tests, lint, TypeScript and production build; its
browser gate is recorded above. Remaining paired operational workflows, actual
file import/download, real providers and another-machine installation remain
pending. No original project access, paid service, real account, deployment or
publication occurred.
