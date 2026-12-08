# Chart setup for each self-hosted user

Verified locally on 13 October 2026. Source review only; real-account and
another-computer acceptance remain open.

## Setup

1. Start your local bridge and pair in **Connections** with its temporary key.
2. In **Your chart data**, enter your own Alpaca key and secret, confirm free IEX
   entitlement and choose **Connect chart account**.
3. In **My team → Fetch daily history from Alpaca**, fetch a US stock/ETF symbol.
4. Open **Markets & charts**. Full OHLC history shows candles and volume. Select
   SMA/EMA in Strategies for their overlays; save Daily/Weekly/Monthly for charts
   and agent research together.
5. Optionally enable **My team → Automatic daily updates**. Keep the bridge and
   PC running. Python performs this data work without AI tokens. Minute/hourly
   candles and streaming remain unavailable.

Users do not need an owner-prepared CSV or terminal credential commands. CSV
remains an account-free import option. Connecting an account makes no provider
request and does not verify entitlement; the explicit fetch validates the response.

## Credential lifecycle

Both password fields clear before sending. Chart credentials live only in the
local bridge's memory; snapshots and audit records contain status, not keys.
Only an authenticated owner can change them. News and per-agent AI credentials
are separate. Invalid or partial input preserves the previous connection.

Removal preserves stored bars, masks any environment fallback for that session
and rejects an in-flight response. A revision also rejects removal followed by
reconnection of the same keys. Restart clears session keys; opted-in daily
updates wait without reserving the day until the user reconnects. Optional
environment setup remains available for unattended restarts; remove its variables
before restart to revoke that separate setup. See [research setup](PAPER_RESEARCH.md).

## Verification

- 433 supported backend cases passed using disposable databases, mocked
  transports and isolated SDK-free test tools on this Windows host. Twelve new
  cases cover privacy, authentication/owner authority, invalid input, separate
  news accounts, removal, in-flight replacement and restart/reconnection.
- 64 frontend checks passed, including two chart form cases for clearing keys
  before a failed request, busy/duplicate submission and connection-only removal.
  Scoped lint, TypeScript and production export passed.
- Browser acceptance started with empty history and a fresh fictional $500
  workspace: paired, connected fake chart keys without a request, explicitly
  fetched 200 generated OHLC sessions, and rendered candles, volume, SMA 20 and
  EMA 50. Weekly produced 40 bars and monthly eight; insufficient moving-average
  history showed warm-up notices. Daily/Weekly/Monthly and 21/63/All ranges worked.
- Connection form and chart inspected in dark/light desktop and 390×844 mobile.
  Password fields were empty after connection, keyboard focus reached the form,
  mobile had no horizontal overflow, and the console showed no errors/warnings.
  Motion remained off. Theme and viewport were restored after inspection.
- Opt-in daily update returned unchanged history. Removing chart credentials
  retained the chart and showed the reconnection notice; Stop still worked.
  The fixture made exactly two mocked requests, zero external provider/model
  requests and no proposals/orders. It was unpaired and stopped afterward.

Screenshots and test records are retained privately under
`dist/chart-connection-20261013`, outside the source allowlist. Images show
generated test prices, not a real Alpaca response. A sandbox initially denied
temporary test-server sockets; the isolated loopback rerun passed all 433 cases.

## Review handoff

The dated chart-connection source-review archive includes these changes and
guides. Its extracted package checks, manifest hashes, privacy exclusions,
local links and identical reconstruction are verified separately. Prior archives
remain immutable. This is not a new dependency audit, independent installation,
provider-account smoke test, profitability result or public-release approval.

Real user credentials/entitlements, a friend's independent installation,
development advisory remediation, redistribution review, security contact and
publication approval remain in [the release checklist](COMPLETION_CHECKLIST.md).
Original Gekko and owner settings/data were untouched. No publication or shutdown.
