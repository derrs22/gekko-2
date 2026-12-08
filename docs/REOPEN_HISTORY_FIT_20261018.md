# Reopening and history fit - 18 October 2026

The starter recognizes the same already-running dashboard and database before
creating a workspace or starting another server. Both the managed API identity
and the actual dashboard page must match. An unrelated service, different database
or mismatched build follows the normal guarded startup failure path.

Browser reconnection requires both a short-lived HttpOnly, SameSite=Strict session
cookie and a random proof stored only for the dashboard origin. A cookie disclosed
to another localhost port cannot resume without that proof. API keys and the runtime
access key stay outside browser storage. Session hashes live only in bridge memory,
last at most eight hours, and are invalid after restart or Disconnect. Disconnect
revokes pending handoff tickets and prior connection epochs; failed revocation
leaves the connection visible for retry. Disabled browser storage preserves ordinary
pairing and explains the reload limitation.

Before a timeframe is saved, and before a stock is researched, the UI shows exact
completed daily/weekly/monthly counts from saved timestamps and the selected
techniques' actual saved lookbacks. Counts do not certify an exchange calendar,
signal, freshness or relative-strength alignment. Nothing silently changes a
lookback or timeframe. Short CSV input directs the user to import more data or
change their settings. A connected IEX source can still refresh and research when
its existing history is short; this may or may not resolve the deficit.

The static dashboard server also uses at most sixteen concurrent, five-second
timeout-protected handlers. An idle browser preconnection previously blocked the
single handler and could delay JavaScript long enough to produce a chunk timeout.
The regression reproduces that case, checks overflow/recovery and retains exact
loopback Host, hidden-path and export-directory restrictions.

## Verification

- Complete supported backend suite: **631 passed**. The session tests cover expiry,
  restart, proof/cookie separation, wrong origins/hosts, bounded storage, replay,
  logout epochs, pending handoff revocation and ordinary API bearer requirements.
  Launcher tests reject a different database/build and unrelated services before
  opening a browser. Static-server tests cover idle connections and worker bounds.
- Frontend: **120 passed**, scoped public-UI ESLint, TypeScript and the isolated
  public production export. Dependency versions and the accepted cosmic artwork
  are unchanged.
- Same-host rendered checks use an isolated database and mocked transports only.
  A second tab and reload restore pairing; restarting the bridge rejects the old
  session and accepts a new one-use handoff. Disconnect survives reload, and manual
  terminal-key recovery works afterward. The ticket is removed from the URL.
- Researching fictional NVDA can repair 199 daily bars to 200, show the chart and
  current five-stage findings, without drafting, approving or simulating an order.
  The source's actual observation time remains visible. News was left off.
- Keyboard rotation shows **39 completed weekly bars**, needs 200, **161 more**,
  before Save. The compact Monthly draft shows **8 bars**, **192 more**. Saving
  stays explicit; charts/research follow the saved frame. Insufficient CSV research
  remains blocked; connected IEX history offers an explicit refresh attempt. With
  Mean reversion and Momentum selected together, the former has enough 20-bar
  history and Research remains usable while the latter's deficit stays visible.
- Dark/light desktop and 390-by-844 mobile inspected: history text, the long
  refresh/research action, focus indication, compact controls and recovery links
  remain readable. Theme and motion-off preferences survive reload. Viewport
  overrides are reset after inspection. The previous five-agent/WebGL-fallback
  acceptance remains its dated checkpoint; those renderers were not changed here.

Local screenshots and raw verification logs are retained under
`dist/reopen-history-fit-20261018-evidence/` and `dist/` in the checkout; these are
not included in the shareable package. No owner keys, data or original Gekko files
are used. Tests do not establish real-provider entitlement, another-computer
acceptance or public-release approval.

## Returning to the workspace

Use **Start Gekko 2.cmd**. It starts a new bridge or reopens the verified matching
one. Keep the original terminal open. A new startup pairs its browser automatically;
the same browser can restore a valid session while that bridge runs. After an
explicit Disconnect, an expired session or lost browser storage, use the current
temporary key in Connections. Provider credentials remembered with Windows
encryption are separate and survive the supported restart path.

Disconnect revokes browser restoration and pending handoffs. It does not rotate
the runtime bearer already held in another authenticated tab; disconnect that tab
too or restart the bridge to end its access.

The final local handoff is `dist/gekko2-friend-test-20261018-reopen-history-fit.zip`,
built from allowlisted sources and the matching public-only production export.
This remains a private paper beta. Real user-account checks, independent-computer
installation, remaining redistribution/support review and publication approval
remain open. No deployment, paid use, live broker action or shutdown is included.
