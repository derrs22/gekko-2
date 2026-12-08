# Stock-workspace usability repair - 17 October 2026

The primary journey is now: start Gekko, choose a stock, research it, review its
findings and chart, then separately review a paper draft. The accepted universe
artwork and the original private project are unchanged.

## Implemented

- The starter opens Markets and pairs its own browser using a one-use, two-minute
  ticket. The ticket leaves the address bar before exchange. Reloading the tab
  still requires pairing; the terminal key remains the manual recovery path.
- On Windows, connections can be remembered with current-user DPAPI encryption.
  Each agent has its own key slot. Existing active keys can be remembered without
  entering them again. No plaintext fallback is used on unsupported systems.
- Forgetting a connection records a durable disabled marker before attempting
  file deletion. A failed deletion cannot restore the previous key on restart.
- Research a stock refreshes prior-day Alpaca IEX history at most once per
  successful UTC-day check, fetches its current IEX trade, and runs the selected
  technique and deterministic risk checks. Manual CSV history is preserved.
- A stale or closed-market quote gives a clear warning while historical research
  remains usable. Quotes retain the provider's actual timestamp; stale prices
  cannot authorize a new paper entry.
- Charts, stock findings, source status, blockers and candidate review share one
  workspace. A ready candidate can become a paper draft with the exact research
  values. Approval and simulation remain separate actions.
- Provider/news requests and paid AI explanations remain explicit. Stock research
  uses Python checks and makes no model request. It neither changes strategy or
  risk settings nor approves or executes anything.
- Recoverable connection or provider errors display task feedback instead of
  disabling unrelated forms.

## Limits

This is a local, single-computer US-equity paper workspace. IEX latest trades are
request-driven, not a continuous or full-market real-time feed. Minute/hourly
charts, connected broker orders and autonomous trading remain outside scope.
Remembering keys does not recover credentials lost before this feature existed.
Remembered keys are tied to the Windows user and computer; workspace backups do
not include the credential vault. Agent memory is bounded, reviewed recall, not
model retraining or a promise of profitable recommendations.

## Verification

- Full supported backend suite: **572 passed** with disposable databases and mocked
  providers. Windows DPAPI round-trip and credential-removal/restart cases pass.
- Frontend: **100 passed**, followed by 22 affected tests after final scoped
  spacing/feedback cleanup. Scoped ESLint, TypeScript and the isolated public-only
  production export pass. No dependency or accepted universe-art changes.
- Actual rendered browser: automatic pairing removes its ticket, NVDA research
  loads candles/volume/SMA/EMA and findings, candidate review prepares one pending
  paper draft with exact values, and no approval or simulated order occurs.
- A mocked stale MSFT trade leaves historical charts and technical findings usable
  and clearly blocks an entry. No provider cooldown is opened for that stale data.
- Remembering the active fictional Alpaca connection needs no re-entry. Restarting
  the disposable bridge restores the encrypted slot without provider calls.
- Same-session navigation retains the selected ticker. Dark/light desktop and
  390-by-844 mobile layouts, motion-off, keyboard Escape/focus recovery and all
  five independent optional AI forms were inspected. Mobile charts remain readable.
- Screenshots and private fixture evidence are in `dist/usability-20261017-evidence/`.
  These are fictional checks, not real-provider entitlement or independent-device
  acceptance. The original private Gekko workspace and owner database are untouched.

## Local handoff

The verified public-only export is copied into `dashboard/out`. Start the normal
workspace with **Start Gekko 2.cmd** after stopping an older Gekko terminal. The
current private friend-test ZIP is
`dist/gekko2-friend-test-20261017-usability-final.zip`; it contains the allowlisted source
and matching built UI, with no local database, credential vault or test fixture.
This remains a private beta, with the public-release gates in the current
completion checklist still open.
