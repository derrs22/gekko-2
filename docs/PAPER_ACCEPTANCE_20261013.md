# Packaged paper workflow acceptance - 13 October 2026

The current source package completes the fictional paper journey on this Windows
computer. Product code, dependencies, artwork and the accepted interface are
unchanged. This is process verification, not strategy or market validation, an
independent-computer test, or approval for public release.

## Installation and scope

Extracted `gekko2-source-review-20261013-browser-notices-final.zip` (SHA-256
`4f98bf455ad7de6d02611db3ace07d473b739136be43eea4b5c1799bd6633d97`).
Installed the locked frontend afresh from the offline npm cache and built its
production export. Reused the isolated SDK-free Python test environment rather
than claiming a newly installed Python environment. All 275 source-manifest
digests still matched after installation and build.

The packaged combined startup served its dashboard on port 3002 and bridge on
8766 with an explicit disposable database. Child environments contained no
inherited provider/model keys. No owner data, original-project credentials,
provider requests, AI calls, real trades or paid services were used.

## Actual dashboard journey

- Wrong pairing key rejected; valid temporary key paired an empty workspace.
- Saved $500 capital, 1% trade risk, 5% portfolio risk, 100% exposure and 10 bps
  fees. Selected Momentum and kept all five agents in Python mode.
- The actual file chooser rejected a 64,001-byte file. A malformed timestamp was
  rejected without usable history. Then imported 400 fictional OHLC/volume
  sessions labelled **Fictional acceptance fixture - not market data**.
- Daily candles and volume rendered from 400 saved bars. Saved Weekly rendered
  79 completed bars; Monthly rendered 18. Incomplete calendar buckets were
  omitted. Monthly research reported its 200-bar requirement without switching
  to Daily or creating a ready signal.
- Restored Daily and recorded a fresh fictional $50 observation. All five Python
  stages completed; ten requested shares became 4.7619 under the $5 planned-risk
  budget. Research itself created no proposal or order. The chart's buy shortcut
  only opened a draft.
- Preparing from the signal created a pending proposal. An actual HTTP execution
  attempt before approval returned 422 and preserved the account and journal.
  Separate dashboard approval and simulation confirmations produced the buy.
- On bridge downtime, the dashboard displayed the connection failure and
  disabled preparing a new proposal. A new startup rejected the old key and
  cleared the tab's paired state. Re-pairing recovered the filled proposal.
  The now-stale observation blocked valuation until refreshed.
- The exit shortcut prefilled the existing position. A separately prepared,
  approved and confirmed exit closed it at the same fictional price.
- Selected SMA and EMA in Strategies; the chart displayed SMA 20 and EMA 50
  alongside candles, volume and the crosshair values.

| Fictional account | After buy | After exit |
| --- | ---: | ---: |
| Cash | $261.666905 | $499.523810 |
| Equity | $499.761905 | $499.523810 |
| Shares held | 4.7619 | 0 |
| Total simulated fees | $0.238095 | $0.476190 |

These are observation-price fills. Spread, slippage, gaps and automatic stops
are not modeled; planned risk cannot guarantee a maximum loss.

## Recovery and actual export

Repeated buy and exit requests added no fill or fee. A consistent active SQLite
backup was copied to a separate working database. Its account and journal
matched; the retained verified backup's hash stayed unchanged. Restored and
final databases passed SQLite integrity and all 12 event-stream hash checks.
A second restart preserved the closed account, both fills, 26 journal rows,
Daily timeframe, SMA/EMA selections and all 400 input sessions. Its former key
was rejected again.

The in-app browser actually downloaded `gekko2-paper-events (4).csv`. All 26
parsed event rows and every field matched the authenticated journal. Neither
pairing key appeared in the file. The download observer call returned unusually
slowly (approximately 109 minutes), so this closes file-content/completion
verification without certifying download latency or diagnosing its cause.

The temporary operational bridge was stopped. The dashboard-only preview on
port 3006 was restored; pairing and operational startup use port 3002 as described
in [Quickstart](QUICKSTART.md). Owner workspaces remain untouched. No shutdown
or publication occurred. Local raw captures/runtime evidence stay outside the
source archive under `dist/paper-journey-20261013` and a disposable temp directory.

## Automated checks and remaining gates

- All **434 packaged backend tests** passed with local loopback available.
  The initial restricted run had 413 passes and 21 socket-permission failures;
  both logs are retained. No tests were skipped or weakened.
- Fresh offline locked frontend installation, all **68 frontend tests**, scoped
  lint and the production build with TypeScript validation passed.
- Final report/package checks and manifest verification accompany the new
  `gekko2-source-review-20261013-paper-acceptance-final.zip`; earlier ZIPs are
  immutable.

This paired dark-desktop check complements the preceding [dark/light/mobile,
keyboard and WebGL verification](RELEASE_FOLLOWUP_20261013.md). It does not claim
new paired mobile/theme coverage or real account validation. Real user-owned
provider/model entitlement checks, another computer, rights/security-contact
review, supported ESLint migration and publication approval remain open in the
[completion checklist](COMPLETION_CHECKLIST.md).
