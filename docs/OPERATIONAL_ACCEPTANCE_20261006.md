# Operational acceptance — 2026-10-06

Windows; production dashboard on loopback port 3002 and a disposable authenticated
`browser-acceptance` workspace on port 8766. Codex in-app browser for forms;
Microsoft Edge for completed downloads. All capital, prices, history and notes
were fictional. No private workspace, real credentials, paid requests, live orders,
deployment or publication used.

## Corrections and verification

- CSV selection clears prior contents immediately. Pending, failed, cancelled,
  superseded or oversized reads cannot submit old data or overwrite newer input.
  Actual-handler regression covers both completion orders, paste/reset/unmount,
  retry and the 64,000-byte boundary.
- Current HTTP 401 clears session key, workspace snapshot and last checked time,
  immediately restoring the pairing form. Other failures retain the last snapshot
  with an error and disabled operational actions. Stale 401 cannot invalidate a
  newer pairing; the actual-hook regression verifies this without retries.
- 25 frontend tests, scoped lint, TypeScript and production build/export passed.
  Backend execution code and accepted orbital design were unchanged.
- Five focused source-bundle/HTTP checks passed. The extracted candidate then
  passed all 148 Python tests and 25 frontend tests on this Windows host using
  existing dependencies. All 127 manifest hashes and 29 local documentation links
  passed. Final archive changes from that candidate are documentation only;
  another-computer installation remains unverified.

## Executed journey

| Check | Observed result |
|---|---|
| Pairing | Short key cannot submit; wrong key rejected; valid fixture key pairs. Reload discards session key. |
| Limits | $500 capital, 1% trade risk, 5% portfolio risk, 100% exposure, 10 bps fee saved. Impossible trade/portfolio risk rejected without saving. |
| File chooser | 64,001-byte CSV rejected and previous pasted data cleared; save disabled. Malformed timestamp rejected without import. Actual chooser then imports 200 fictional completed sessions. |
| Python research | All five stages complete; run creates no draft/order. Frozen trend evidence reduces ten requested shares to 4.7619. |
| Buy | Draft, research approval and simulation require separate confirmations. Approval alone changes no cash/position. Buy at fictional $50 leaves $261.666905 cash and $0.238095 entry fee. Filled proposal has no second simulation action. |
| Research removal | Confirmed removal invalidates research while preserving open position and earlier audit history. |
| Exit | Shortcut only prefills symbol/quantity/side. Separate draft/approval/simulation closes position: $499.523810 cash, $0.476190 total fees, exactly two fills. |
| Restart/key rotation | Durable proposals, account and records recover. Final-build old-key rejection immediately shows Disconnected and re-pair form; new key recovers records. |
| Customization | Fast average 50→40 and SMA/ATR/VWAP selections persist through reload/re-pair. SMA computes; ATR requires OHLC; VWAP explains intraday requirement. |
| Research blockers | Manual Hawk pauses other stages. Parameter change disables older-run promotion. Stale observation blocks; fresh $60 quote against $50 daily close blocks >2% divergence. |
| Adaptation | No-op/out-of-range rejected. Review 40→41 waits for approval; submitted automatic 41→42 applies inside saved 40–45 bounds. Before/after same-history evidence recorded, account limits unchanged. |
| Scanner | Manual prevents enabling. Restored Python plus explicit enable produces one actual background research check; no new drafts/fills or provider/model requests. Stop persists off; service-level future-due tick while off writes nothing. |
| Bridge unavailable | Settled request shows connection error and disabled operational actions; cached records remain labelled with error. |
| Backup | SQLite backup API copies disposable database/WAL. Bridge started against backup recovers account, owner membership, choices, research, adaptation and journal. Session LLM revision deliberately rotates. |
| Completed CSV download | Edge saves 21 attributed rows with two fills/two fees. A service-level fictional note is added only for quote/comma/newline escaping. Second Edge download matches all 42 visible workspace rows exactly, including the note. No key present. |

The download-event observer timed out in both adapters. Completed Edge files were
independently found in Downloads and parsed; completion is claimed from those
files, not the button or observer. The in-app browser did not produce a completed
download result and is not certified for export here. Existing HTTP acceptance
provides concurrent/duplicate-request and rollback evidence separately.

Light/dark CSV forms inspected at 390×844: keyboard focus visible, inputs within
viewport, 380px document width. Viewport reset and original dark theme restored.
Local screenshots: `docs/design/ui-paper-cycle-20261006.jpg`,
`docs/design/ui-paper-auth-recovery-20261006.jpg`,
`docs/design/ui-csv-{dark,light}-mobile-20261006.jpg`. Design captures, fixture
databases and downloaded records are excluded from the public source archive.
October 5 shell/dialog/motion/WebGL evidence remains applicable to the unchanged
scene; those checks were not all repeated here.

## Remaining gates

Real Finnhub/Alpaca/OpenRouter requests and LLM browser activation/revocation
require user-owned credentials and confirmed free entitlements. Another-machine
installation, exchange/corporate-action evidence, redistribution review,
repository destination, private reporting contact and publication approval remain
open. One unpatched development advisory remains open; see
[security follow-up](SECURITY_REVIEW_20261004.md). This is simulator/process evidence,
not a market backtest, performance claim or whole-product release approval.

Disposable pairing cleared, scanner off, fixture bridge stopped and temporary Edge
tab closed. Production dashboard remains on loopback port 3002. No shutdown was
requested for this continuation.
