# On-demand Python paper research

The supported path is local US-equity daily, weekly or monthly research using your own daily CSV, bounded user-configured
rules and the existing simulator. It does not forecast returns, optimize settings,
submit automatic orders or produce a performance backtest. Optional retrieved news
titles/excerpts provide source-labelled context, not verified full articles or
execution prices. Local scanning runs research checks only; selected AI stages
require explicit consented explanation requests.

## Run your team

1. Pair the local bridge in Connections and save paper limits.
2. Choose Momentum, Mean reversion, Breakout or Relative strength in Strategies. Save Daily, Weekly or Monthly under Research and chart timeframe; this controls charts, techniques, indicator evidence and agent filters together.
3. In My team or Journal > Research, import completed daily sessions. Use the exact
   header `timestamp,close,volume` or `timestamp,open,high,low,close,volume`; timestamps must include a timezone. Supply
   20–400 rows in increasing order, each 18 hours to seven days apart, at most
   64,000 UTF-8 bytes. Default trend requires 200 completed bars in the selected timeframe; default breakout requires 21. Aggregation does not shorten these requirements.
4. Name the source and attest that sessions are complete and consistently adjusted
   for splits. This remains user-imported data: the app cannot verify its source,
   corporate actions or exchange calendar. Up to ten symbols are supported;
   importing an existing symbol replaces its active window while preserving history.
   Remove a symbol with the explicit confirmation to free a slot. Removal keeps
   prior source data and records, invalidates existing runs and unfilled research
   drafts, and does not close or change open positions. Reimport restores a symbol
   to the active watchlist.
5. Add fresh observations in Paper desk. A matching signal needs a quote no older
   than five minutes, within 2% of the last close, and daily history ending within
   96 hours. Fresh marks are also required for every open position.
6. Set shares to evaluate and a planned stop distance, then run Python research.
   Python stages run deterministic checks. Selected AI stages await explicit consented explanations through each selected agent's own configured free or explicitly approved paid connection before promotion; no model supplies the underlying rule or risk authority. Any Manual engine pauses the pipeline and records waiting stages; the manual proposal flow remains available.
7. Inspect each rule, data check and risk result. Candidates are alternatives,
   not a jointly sized portfolio. Choose Prepare from signal and confirm the draft.
8. Open Paper desk for separate research approval and separate local simulation.
   No run or draft creates an order. Submission rechecks evidence and shared risk.

## Default rules

| UI preset | Backend ID | Condition |
| --- | --- | --- |
| Momentum | trend | Last close > SMA(50) > SMA(200) |
| Mean reversion | mean_reversion | Latest 20-bar population z-score < -2 |
| Breakout | breakout | Last close > highest prior 20 closes and volume >= 1.5 times prior 20 average volume |
| Relative strength | rotation | Positive 60-bar return, ranked in the top five of the aligned imported watchlist |

Relative strength ranks the imported watchlist by 60-bar return (61 closes). It requires at least two symbols, identical UTC session dates over that window and the same provenance type. Only positive returns ranked in the top five match; ties use symbol order. Insufficient or misaligned histories produce explanatory no-signal results for the entire rotation comparison. This is not a market-wide ranking or automatic portfolio rotation. Other unsupported selections are explicitly skipped.
Indicator selection saves to the paired workspace and adds calculated evidence; it does not change these entry rules.
Ranking uses a rule score, not an expected return. The entered stop distance is a
planning assumption; it is not a guaranteed loss limit or an automatic stop order.

## Evidence and recovery

Octopus evaluates saved rules, Hawk ranks checks, Owl checks timestamp and quote
provenance, Beaver uses the same deterministic account-risk service as manual
proposals, and Gekko presents the result. When matching, fresh research headlines
have been explicitly retrieved, Owl also records their available titles/excerpts.
It does not verify full articles or filings, and news cannot replace price evidence.
All five stages are recorded in the separate durable paper journal.

Run IDs are idempotent: identical retries recover the same result, while changed
inputs using the same ID conflict. A candidate can produce only one draft per run.
Draft creation and its journal/review records share one transaction. Run inputs
freeze history, agent, strategy, limits and configuration versions. Runs expire
in ten minutes, and changed inputs block new promotion. Promotion rechecks quotes
and cannot increase the risk-approved quantity. Generated drafts also reject
changed history or agent choices before submission.

SQLite preserves source windows, runs, promotions and attribution across restart.
The UI shows the latest run and retains the ten latest runs in the authenticated
snapshot. Source rows and raw run requests are omitted from that snapshot.
Back up the complete database as described in BACKUP_RECOVERY.md.

## HTTP contract

Authenticated loopback PUT endpoints are `/research/history`, `/research/run` and
`/research/proposal`, plus `/research/history/remove` with a current history
version and symbol. The history JSON limit is 68,000 bytes, including encoding
overhead; other action bodies retain their 4,096-byte limit. Existing exact
Origin/Host checks, ephemeral pairing and workspace permissions apply. Quote/history/model requests are separate optional explicit actions; these import/run/proposal endpoints never activate a provider or broker. Automatic orders, paid fallback and live submission are unavailable.

## Optional Alpaca IEX history

The research desk can fetch one US-equity symbol from your own Alpaca data account.
After pairing, open **Connections → Your chart data**, enter your key and secret,
confirm your free IEX entitlement and choose **Connect chart account**. Connecting
makes no provider request. Both password fields clear on submission; credentials
stay only in bridge memory, never the journal or browser storage. Restart clears
them. Saved history remains available, but daily updates wait for reconnection.
**Remove chart connection** stops use of that account and discards an in-flight
history response; it does not remove saved bars. News and AI accounts are separate.

For optional advanced unattended setup, in the bridge's process environment supply
`GEKKO2_ALPACA_DATA_KEY` and `GEKKO2_ALPACA_DATA_SECRET`, and explicitly set
`GEKKO2_ALPACA_DATA_FREE_PLAN=1` only after checking your free-plan entitlement.
Restart the bridge and pair again. A session account overrides environment setup;
removal masks environment credentials for that bridge session only. To remove
environment setup permanently, clear those variables before restarting. Never
commit keys or reuse private-project credentials. This adapter requires the
confirmed free IEX feed; it does not enable paid history subscriptions. Missing
setup disables the control and blocks the backend request.

In Journal > Research, open Fetch daily history from Alpaca, enter one symbol,
confirm the feed limitations and fetch. The code pins `feed=iex`, `timeframe=1Day`
and `adjustment=split` on the stock-bars data endpoint. No broker endpoint is
reachable through this transport. The query covers 480 calendar days, ends before
the current UTC date and accepts one complete page of 20-400 ordered bars. Current
or future bars, symbol mismatches, malformed numbers and nonempty page tokens
block import. Each provider session-start timestamp becomes the end of its UTC
date only after that date has elapsed. This conservative completion policy does
not independently validate an exchange calendar or corporate-action adjustments.

IEX covers one exchange; its prices and volume differ from consolidated data.
That matters especially for the volume-breakout rule. Keep feed provenance when
comparing research, and do not treat IEX volume as total market volume. See
[Alpaca's feed explanation](https://docs.alpaca.markets/us/docs/market-data-faq)
and [stock-bars reference](https://docs.alpaca.markets/us/reference/stockbarsingle-1).

The bridge enforces 40 requests per UTC day and 12 per minute across workspaces
sharing this database. Each request consumes budget before network IO, including
failures or changed-input conflicts. A 429 blocks requests for at least five
minutes; other failures block for at least one minute. Later failures cannot
shorten an existing cooldown. There is no automatic retry, pagination, paid feed
or alternate provider fallback. These are local application limits, not a claim
about your provider entitlement. Independent databases do not share quota state.

`PUT /research/history-connection` accepts exactly `key`, `secret` and
`freeConfirmed`, with owner connection-management permission. Supplying both
empty strings and `false` removes the session connection. Only configured status
is audited. `PUT /research/fetch` accepts exactly `version`, `symbol` and `confirmed`.
Permissions and frozen research versions are checked before and after network IO.
Imported history uses the same watchlist, removal, research and draft protections
as CSV data. The source remains Alpaca IEX in the pending proposal. A historical
bar is never installed as a fresh quote; add a fresh observation separately.

Verification used injected transports and a fictional browser workspace. It
covered disabled setup, fetch, five Python stages and a pending attributed draft.
No real provider request or account-entitlement smoke test has been performed.
The inherited OpenBB price-history adapter remains outside this supported history
path. The current, separately installed OpenBB Nasdaq news adapter is implemented
and has a public keyless smoke check; see [smart agents and tools](SMART_AGENTS_20261007.md).

Complete OHLC prices are preserved for full-candle CSVs and Alpaca history. Prices must be positive and finite, with open and close inside the low/high range. Legacy close-only imports remain supported; missing candle fields are never fabricated. Existing fixed rules still use close and volume. This does not activate Kronos or change order permissions.

## Customize strategy settings

### One saved timeframe

In Strategies, save **Daily**, **Weekly** or **Monthly** under **Research and chart timeframe**. This is a workspace setting, not a browser-only preview. It survives restart and controls Markets, strategy lookbacks, selected indicator calculations and every agent's numeric research filters. Strategy/indicator selection and later parameter saves preserve the timeframe. Existing workspaces default to Daily. Intraday inputs and other asset classes remain unsupported.

Weekly bars combine supplied sessions in Monday–Sunday UTC periods; monthly bars use UTC calendar months. Open periods and any leading period that starts before the first supplied session date are excluded. This conservative rule can also discard a leading period that began on a market holiday. Closed calendar periods are not a certification of complete exchange-session coverage. Values are never interpolated. Volume is summed, and full candles use first open, highest high, lowest low and last close only when every constituent session supplies OHLC; close-only imports stay close-only.

The original 20–400 daily-row import limit is unchanged. Long lookbacks may need more weekly/monthly bars than those daily inputs can provide. Research reports insufficient history without shortening parameters or falling back to Daily. Lookback numbers count selected-frame bars. Adaptation compares the same bars available at its source run timestamp, including across calendar rollover.

Saving a different timeframe increments the strategy-library version and invalidates older research, approvals and unfilled proposals. Each run, candidate and indicator record freezes its timeframe and bar count. Charts reject responses for older settings. Optional AI context identifies the saved timeframe and source daily inputs; prior chat context from older library settings is not replayed. Fresh execution observations still use the existing five-minute limit and comparison to the latest raw daily close; raw daily history still needs to end within 96 hours.

See [the trading-settings checkpoint](TRADING_SETTINGS_20261010.md) for verification and remaining limits.

In Strategies, open Customize research settings on a card after pairing the bridge. Save lookbacks and thresholds before running fresh research. These are explicit user changes, not automatic adaptation. Defaults match the table above. Trend fast/slow ranges are 5–100 and 20–300 bars, with fast shorter than slow. Mean reversion supports 5–200 bars and 0.5–5 deviation (0.1 steps). Breakout supports 5–200 bars and 1–5 volume multiple (0.1 steps). Relative strength supports 5–200 bars and a 1–10 rank limit; it requires lookback + 1 aligned closes from at least two symbols.

Settings persist in the audited strategy library, survive restart and remain intact when toggling strategies. Saving changes the library version and invalidates earlier research, approvals and unfilled proposals. Every candidate freezes its parameter values. Account limits, permissions, fees and approval requirements cannot be changed through these controls. Insufficient history produces an explanatory no-signal result. Selected indicators produce separate frozen evidence; they do not change entry conditions.

## Automatic local research

Expand Automatic research in the research desk. Save an explicit enable confirmation, 15–1440 minute interval, shares and planned stop distance. The standard local bridge CLI runs the worker while the PC and bridge are running; closing the browser does not stop it. PC-off operation is not provided. Stop automatic research disables further checks. Settings survive restart, so an explicitly enabled scanner resumes when the bridge restarts.

The worker uses existing imported history and observations only: it never fetches a provider, calls an LLM, prepares a draft, approves anything or submits an order. It checks the enabling user's current permissions, all five Python stages, audited records and shared risk. Manual stages pause it, and missing/stale data prevents ready signals. Unchanged evidence records a check without another research run. It does not replay missed intervals after downtime. Refresh research to see the latest result. Every proposal and simulation remains an explicit separate action.

## Selected indicator evidence

Choose indicators in Strategies > Indicators after pairing the bridge. Selection persists with the audited strategy-library version; changing it invalidates older runs and unfilled proposals. Run research to record values for each imported symbol alongside its history ID, source timestamp and default calculation parameters. Values are context, not new entry filters or order authority. No additional data provider, LLM, package or chart is needed.

Selected-frame evidence supports SMA(20), EMA(50), RSI(14), MACD(12/26/9), population Bollinger bands(20/2), ATR(14), ADX(14), fast Stochastic(14/3), OBV, ROC(12), volume SMA(20), Supertrend(10/3) and Ichimoku(9/26/52). Full OHLC is required for ATR, ADX, Stochastic, Supertrend and Ichimoku. Session VWAP is explicitly unavailable because daily bars cannot reproduce intraday execution prices. Short histories give a warm-up explanation rather than fabricated values.

EMA uses an SMA seed; RSI/ATR/directional movement use Wilder smoothing. Flat RSI is 0. OBV starts at zero and covers the imported window. Stochastic is fast K with a three-bar mean D (not a slow double-smoothed variant); flat ranges are 0. Ichimoku reports current conversion/base and spans projected 26 bars ahead, not the visible current cloud. Supertrend carries both bands, starts upward at the first ATR observation, and reports +1/-1. These seeded calculations can differ from platforms that use another start history or convention.

Formula references: [TA-Lib functions](https://ta-lib.org/functions/), [ADX](https://ta-lib.org/functions/adx.html), [Supertrend](https://ta-lib.org/functions/supertrend.html). Formulas were implemented independently; no third-party library source was copied. The OpenAlgo skill assumes a different Python/dependency environment and was not adopted for this Python 3.11 standard-library core.

## Optional AI explanations

After pairing, open **My team**, click an agent and choose **AI**. Enter that
agent's own OpenRouter API key and supported model ID. Choose Free with
`provider/model:free` and free-plan confirmation, or Paid with explicit
acknowledgement of provider charges. Choose **Connect my key**, then save the
engine to the workspace.
Each of the five agents has a separate key/model connection. The app never
automatically borrows another agent's credential. Python and Manual need no API.
The password field clears on submit. Session keys stay only in bridge memory
until removal or restart, never in the workspace database or browser storage.

Optional environment setup uses `GEKKO2_LLM_<AGENT>_KEY`,
`GEKKO2_LLM_<AGENT>_MODEL` and `GEKKO2_LLM_<AGENT>_FREE_PLAN=1`, using uppercase
agent names. The legacy `GEKKO2_LLM_KEY`, `GEKKO2_LLM_MODEL` and
`GEKKO2_LLM_FREE_PLAN` configure Gekko only. Internal engine IDs remain `llm`;
the interface says **AI**. For a paid environment connection, use
`GEKKO2_LLM_<AGENT>_BILLING_MODE=paid` and `_PAID_PLAN=1` instead of the free
confirmation. Environment credentials remain the user's responsibility.

Choose the required agent in the optional explanation form and explicitly
consent to sending frozen research evidence to its configured OpenRouter model.
The request checkbox names the destination and covers the shared profile, approved
agent memories and retrieved source context. These persistent context fields are
excluded from backend requests without `contextConsent:true`. Pending lessons
cannot enter recall until reviewed. Owl's online AI requires a ready research
platform; a model connection alone provides no market data.
No automatic calls, tools, signals, parameter changes, drafts or orders are
authorized by entering credentials. AI stages keep deterministic signal/risk
checks and require current explanations for every selected AI agent before a
proposal can be prepared. Removing or changing an agent's connection invalidates
that agent's explanations and blocks an unfilled research proposal requiring
them. Manual still pauses the whole run. The scanner runs Python-only; mixed AI
runs stay foreground and consented. Model output never changes trade parameters
or approvals. Distinct models do not make the five stages independent verified
forecasts.

Requests use a fixed HTTPS endpoint, disable redirects and provider fallback, and
require JSON support. Free connections impose zero-price routing limits; paid
connections require the user's own explicit billing approval. One durable model
budget is shared across all five agents and chat/explanations, defaulting to
40/day UTC and 12/minute. Connections allows 1–10,000/day and 1–120/minute without
resetting counted attempts; five keys do not multiply the budget. These caps count
requests, not dollar spending. Failures consume budget and cause five minutes of
cooldown; repeating an ID never retries it, including uncertain requests. A fresh
explicit request is needed after cooldown. Explanations are discarded if relevant
inputs, memory, research context or configuration change in flight. Outputs are
plain text, bounded and strictly validated. Model unavailability is an error,
never an automatic paid replacement. Historical explanations retain their original
run ID and versions. No real user-key model request has been verified.

Provider references: [OpenRouter provider selection](https://openrouter.ai/docs/guides/routing/provider-selection), [free model variants](https://openrouter.ai/docs/guides/routing/model-variants/free).

## User-bounded parameter adaptation

Each supported strategy has an adaptation panel under its research settings. Approve narrower minimum/maximum ranges within the preset limits and select automatic application or review. Default ranges are empty, so no adaptation is authorized until you save boundaries. Submit changes with a reason and a current research run. The audit records current/proposed rules, their signal comparisons on the same imported history, source IDs, author and frozen versions. Automatic mode applies a submitted valid change atomically; review mode waits for an authorized configuration decision. It does not generate or optimize parameters autonomously, and signal comparisons are not backtests or evidence of improved returns.

Changes must remain within user ranges, supported parameter steps and cross-parameter constraints. Expired/changed research or changed policy blocks application. Applying creates a new strategy-library version, invalidating earlier research and unfilled proposals. Account risk, capital, permissions, approval settings, provider connections and orders cannot be changed here. Repeated proposal/decision IDs never apply twice. Pending proposals survive restart; journaled applied/rejected decisions stay visible.
