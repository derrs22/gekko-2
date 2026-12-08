# Analysis workspace

Open **Analysis** in the main navigation. It brings the existing read-only
performance, technical and news evidence together; opening it makes no model,
news-provider or brokerage request.

- **Performance:** the existing audited local paper ledger, FIFO cost basis,
  simulated fees, net return, realized/open P&L, event-sampled equity, observed
  drawdown and exit-fill win rate. Calculation timestamp and incomplete mark
  coverage remain visible. This is not evenly sampled daily performance or a
  strategy backtest. Markets links here instead of repeating the portfolio.
- **Technical:** the latest saved run, its timeframe, creation/expiry times,
  indicator values and missing-calculation reasons, source and last completed
  bar timestamps, plus recorded technique checks. Expiry or a change to history,
  agent choices, account settings, strategy library or configuration marks it
  historical. Research and Analysis reuse the same indicator renderer and
  freshness guard. Rule checks and optional AI explanations still run explicitly
  in the existing research desk. SMA/EMA are the available chart overlays.
- **News:** source-linked saved titles/excerpts, publication/retrieval times and
  six-hour recall expiry. Other sources, an unavailable selected source, future
  or invalid timestamps and expired retrievals cannot be labelled available for
  Owl. The same feed renders in Connections. This is not full-article analysis,
  an automatic sentiment score or a macro/FOMC pipeline. Configure and explicitly
  fetch evidence in Connections; AI explanations require the existing consent.

Connection errors show that displayed records are from the last successful
refresh. The existing orbital button rail supplies keyboard navigation, ordinary
click/Enter/Space selection, and a stacked small-screen layout. All colors use
the existing theme tokens. No execution, risk, permissions or provider adapter
changes are part of this correction.

Verification is recorded after implementation. Browser access was unavailable
at the start of this pass; desktop/mobile visual inspection is not implied by
automated component or production-build checks.

## Verification at this checkpoint

- All 72 frontend tests pass, including the four new Analysis/evidence checks.
- Scoped frontend lint passes; the public-only production export compiles and
  passes TypeScript validation using the existing installed dependencies.
- 27 source-packaging and paper-accounting tests pass with disposable data.
- The public dashboard output was refreshed, and a dashboard-only preview starts
  on `http://127.0.0.1:3006/#analysis`. It does not run the paired paper bridge.
- Browser automation reported no available browser, including after requesting
  the app preview. No screenshot, desktop/mobile visual pass, or actual browser
  interaction is claimed for this checkpoint. These remain to be inspected.
- A restricted initial test run hit temporary-directory working-directory
  permissions; the contained unsandboxed run passes without weakening tests.
  The isolated production build likewise needed filesystem permission for its
  generated chunks. No owner credential, model call or news retrieval was used.

Older review ZIPs remain immutable snapshots of their own checkpoint; this
source change does not update or approve an earlier archive for release.
