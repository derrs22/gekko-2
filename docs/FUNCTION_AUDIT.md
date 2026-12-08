# Functional audit — 2026-10-01

Historical checkpoint. Later passes completed file import/download, independent
agent AI configuration and explicitly enabled Python scanning. Earlier pending
items below describe this date only. Use [current capabilities](CAPABILITIES.md),
[the completion checklist](COMPLETION_CHECKLIST.md) and
[release readiness](RELEASE_READINESS.md) for current status.

Status: implemented local paper functions pass the scoped checks below. This is
not a claim that every planned integration is implemented or live-ready.
Only Gekko 2 changed; browser checks used a disposable fictional workspace.

## Results

| Function | Evidence | Status |
| --- | --- | --- |
| Local pairing, Origin/Host checks, workspace permissions | HTTP and cross-workspace tests; reload requires pairing again | Passed |
| Account setup and versioned risk limits | Validation, capital lock, conflict and risk-sizing tests | Passed |
| Strategy choices | Durable selection, conflicts and preset-mapping checks | Passed |
| Python daily research | Three rule calculations, 20–400-row CSV validation, five-stage journal, fresh/moved data and input-version tests; browser signal to draft | Passed |
| Manual/Python engine choices | Browser Manual selection paused the pipeline; restored Python; persistence tests | Passed |
| Five agent panels | Opened all five team panels, keyboard Escape dismissal; LLM save disabled | Passed |
| Proposal promotion | Duplicate/concurrent promotion, expiry, version changes and rollback tests | Passed |
| Research approval/rejection | Browser separate approval; expired proposal rejection; permission and conflict tests | Passed |
| Paper buys and sells | Browser one-share buy then exit at fictional $199.50; fee totals, zero exposure and zero open risk after exit | Passed |
| Execution protection and recovery | Stale data, duplicate submit, overspend, changed positions, restart and backup tests | Passed |
| Audit integrity | Corrupt approval, agent, strategy, journal, provider selection, quota and cooldown streams block operations; rollback leaves no order | Passed |
| Durable journal and attribution | Python buy research vs manual exit research; fills/fees displayed; browser reload recovered records | Passed |
| Preview journal filters | Browser Gekko source returned AAPL; NVDA search returned imported record; Live showed no paper records | Passed |
| Preview record validation and CSV escaping | Existing frontend tests including dates, nonfinite numbers and spreadsheet formula handling | Passed |
| Appearance/responsiveness/motion/WebGL fallback | Prior 2026-10-01 UI proof remains in UI_VALIDATION.md; no scene/layout change in this audit | Prior scoped evidence |
| Pasted CSV import | Previous browser import and parser/HTTP regression tests | Passed |
| File-picker CSV import | Automation stopped because extension file access is disabled; application code was not reached | Needs manual browser confirmation |
| CSV file download | Serialization and export control exercised; download observer timed out; browser policy blocked download-manager inspection | Needs manual browser confirmation |
| Optional Finnhub quote path | Injected transports cover provenance, key/free-plan gates, stale data, 429 cooldown and budgets | Passed with injected transport only |
| OpenBB, Alpaca, Moomoo, TradingView | Domain/adapter contracts tested; provider cards remain descriptive connection previews | Not activated |
| LLM execution, automatic scanners, adaptation | Not activated in the local bridge | Pending |
| Crypto/intraday/Asia preferences | Browser preferences only; current research/execution remains daily US equities | Preview only |
| Hosted accounts, live trading, public release | Outstanding security, license, provider and publication gates | Pending |

## Fixes made

1. Verify workspace authority/journal and provider quota/cooldown hash chains before
   relying on them. Corruption now fails closed and paper transactions roll back.
2. Keep paper-export object URLs alive briefly after the download click, matching
   the existing preview exporter, instead of revoking immediately.
3. Keep a rejected expired proposal labelled rejected, rather than overriding its
   final decision with the expired label.

## Verification

- Full checkout Python suite: **364 passed**.
- Frontend data tests: **4 passed**; scoped lint and production export passed.
- Browser buy and exit ended at exact $9,999.6010 equity/cash, $0 exposure,
  $0 planned open risk and $0.3990 combined simulated fees. UI rounds to cents.
- Existing backup/restart, shared risk, concurrency and injected-provider checks
  remain included in the automated suites.

Browser automation could not prove download persistence or the file picker. To
finish those two checks manually, choose a completed daily CSV in Research and
confirm it populates the text area, then Export paper events and confirm the saved
CSV opens with Date, Source, Event, Config version and Details columns. These are
verification gaps, not evidence of a confirmed application failure. No browser
permissions were broadened or security policies bypassed.

This audit does not establish real-market correctness, strategy profitability,
real-provider entitlement, clean-machine behavior or live execution readiness.

## Watchlist follow-up - 2026-10-01

Research symbols can now be removed after an explicit confirmation and reimported.
Removal appends an audited event and frees a slot; prior source rows remain in the
ledger. History version changes invalidate runs and unfilled generated drafts;
open positions and past execution records remain unchanged. Concurrent clicks,
viewer authority, stale versions, reimport and restart tests pass. The browser
confirmed cancel, keyboard activation, successful removal and disabled research
with an empty watchlist. Screenshot: design/research-watchlist-removal.jpg.

Verification: 366 Python tests, four frontend tests, lint and production build
passed. One initial full-suite run hit a Windows loopback connection abort during
an unauthorized HTTP request; the targeted run and full rerun passed. File-picker
and completed-download gaps above remain unchanged.

## Alpaca history follow-up - 2026-10-01

An optional server-configured IEX history path now feeds the existing local
research workflow. Browser fixture checks covered missing setup, explicit fetch,
200 imported bars, five completed stages and one pending proposal retaining IEX
provenance. The fixture used fake keys and an injected response in a separate
fictional database; it establishes local integration behavior, not real Alpaca
availability or entitlement. No order was submitted. Secrets remain server-only.

Automated checks cover malformed/current/future data, partial pages, global
budgets, corruption, durable 429 cooldowns, overlapping failures, permission gates,
in-flight changes, restart, and risk-checked draft attribution. The transport
cannot reach broker endpoints or a paid feed. See PAPER_RESEARCH.md for setup and
limitations. OpenBB v5 migration, independent calendar/split validation, other
provider activation, LLM execution and prior browser download/import gaps remain.

- Provider-history verification: 381 full checkout Python tests passed; the
  latest provenance adjustment also passed 25 targeted research/history tests.

## Relative-strength follow-up - 2026-10-02

The existing Relative strength card now runs a fixed 60-session ranking over the imported watchlist. Positive returns ranked within the top five qualify for the normal freshness/risk checks. Two or more symbols, 61 matching UTC dates and the same provenance type are required. Ranking is limited to imported symbols; it is not a full-market comparison, performance backtest or automatic rebalance. Short/misaligned/mixed-source data produce explanatory no-signal results. Updated UI descriptions match the runner. Browser verification is pending because the browser tool rejected local preview access under its URL policy; no workaround was attempted.

Relative-strength verification: 385 Python tests, four frontend tests, scoped lint and production build passed.

## Strategy parameter follow-up - 2026-10-02

Four strategy cards now expose bounded research settings when paired with the current bridge. Saved values are used in calculations, stored durably and frozen in candidate evidence. Old library records recover defaults, selection-only writes retain settings, and invalid inputs leave the version unchanged. Transaction rollback, restart, viewer denial, stale writes and old-approved-draft blocking are tested. Account risk settings remain separate. Full checkout: 388 Python tests, four frontend tests, lint and production build passed. Browser verification remains pending after the local-preview URL policy block; no alternate access was attempted.

## Opt-in automatic research - 2026-10-02

The local CLI starts a scheduler whose durable settings default to disabled. Explicit enablement runs research only; it cannot fetch data, call an LLM, create proposals, approve or submit orders. Concurrent checks serialize, unchanged evidence is deduplicated, Manual stages pause the scanner and revoked enabler permissions block research. Settings and results are audited and survive restart; corrupt/unavailable ledgers fail closed. Full suite: 393 Python tests, four frontend tests, lint and production build passed. Browser verification of the new controls remains pending under the previously recorded URL-policy block.
