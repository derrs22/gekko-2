# Automatic daily saved-history updates

Implemented in the 12 October 2026 checkout. This is an opt-in local data update,
not live streaming, an AI task, a stock recommendation or automatic execution.

## Use it

1. Start `.venv\Scripts\python.exe -m gekko2.local_api` and pair the local bridge in Connections.
2. In **Connections → Your chart data**, connect your own Alpaca key and secret and confirm free IEX entitlement. See [research setup](PAPER_RESEARCH.md) for optional advanced environment setup. Company-news credentials are separate.
3. In My team, open **Fetch daily history from Alpaca** and fetch at least one US stock/ETF symbol.
4. Open **Automatic daily updates**, enable the checkbox and choose **Save daily updates**.
5. Keep the bridge and computer running. You may close the browser. Reopen Markets to use the saved bars; a paired visible tab refreshes its workspace snapshot every minute.

Daily updates run after **00:30 UTC / 08:30 Malaysia time**. If the bridge missed
that check, it attempts the current day's update when credentials are available.
Session keys clear on restart: reconnect in Connections, or use the optional
environment setup for unattended restarts. Waiting for credentials does not use
the daily reservation. It fetches the
bounded current history window rather than replaying every missed day. This is a
UTC completion schedule, not a certified exchange calendar or exact market-close
schedule. Weekend/holiday requests can return unchanged bars.

## What updates

Only active history windows whose recorded provenance is `alpaca:iex` qualify.
CSV windows are preserved. Removing or replacing a symbol with CSV removes it
from the automatic list. Add another symbol with the existing explicit fetch.
The watchlist remains limited to ten symbols.

The existing provider request stays one page of split-adjusted IEX daily bars,
20–400 records, excluding the current UTC date. IEX is one exchange, not the
consolidated market. The complete bounded window allows changed adjustments to
be recorded. [Alpaca's official bars reference](https://docs.alpaca.markets/us/reference/stockbars)
describes daily timeframes, split adjustment, feeds and pagination; an incomplete
page is rejected here rather than silently issuing extra requests.

Saved daily inputs power Daily, Weekly and Monthly views and research. Chart
history is reloaded when its history version changes. Minute/hourly charts,
continuous prices, automatic execution-price fetching, exchange-calendar
certification and corporate-action verification remain unavailable.

## Limits and recovery

- Disabled by default. Enabling requires configuration/proposal authority, a confirmed free data connection and at least one eligible symbol. Actor identity is saved locally; authority is rechecked for each fetch and before saving.
- Uses the existing worker, audited event store, provider limiter and failure circuit. No new dependency, AI request, draft, approval, order, OS scheduled task or cloud automation is added.
- Each symbol reserves one automatic attempt per UTC day. Claims survive restarts and toggle changes. Overlapping workers do not duplicate the request. Global local-history limits remain 40/day and 12/minute per database across its workspaces; failed provider requests consume budget.
- Failed/interrupted attempts wait for the next UTC day. Correct the issue and explicitly fetch manually if you need another check sooner. There is no automatic retry, pagination or paid feed fallback.
- Stopping, revoking permissions or changing inputs during the request discards the response. Older provider history cannot replace newer saved history.
- Unchanged rows keep the existing history version, preserving still-valid research. Changed history invalidates earlier research and unfilled drafts through existing version checks. Fresh observations and separate paper approval remain necessary.
- The UI shows each eligible symbol's latest attempt and last successful automatic check. An unfinished reservation becomes **incomplete** after one minute; it is not reported as a successful fetch.
- Browser polling reads the local saved snapshot only. Hidden/unpaired tabs do not poll. A poll never starts while another workspace request is pending; a user action supersedes an earlier poll. Errors pause polling until an explicit refresh. Late responses cannot undo newer settings, disconnect or authentication rejection.

## Verification

- 410 Gekko 2 Python regression cases passed, including 45 focused history/sync/scanner/API cases. All data/provider tests used disposable databases and mocked transports.
- 62 frontend checks passed, including daily enable/stop, prerequisites, status, visible-tab polling, late responses and authentication rejection; scoped lint passed.
- Production export and TypeScript passed. The existing localhost preview served HTTP 200/no-store, all 14 referenced export assets and the new daily-control bundle.
- Final rendered browser inspection completed in the later [fictional fixture acceptance](ROTARY_DAILY_ACCEPTANCE_20261012.md): prerequisites, enable, unchanged status, keyboard stop after credential removal, saved settings and dark/light desktop/mobile. Real user-key/entitlement acceptance remains a separate release gate.

No owner database, credentials, agent selection, account limits or original-project
files were changed. The owner bridge was not started and the feature was not
activated for the owner's workspace. No source archive or publication was made.
The PC stays on. The later acceptance/source-review archive is recorded in
[release readiness](RELEASE_READINESS.md); the preceding counts above describe
this implementation checkpoint.
