# Gekko 2

Gekko 2 is an independent, self-hosted workspace. The current supported path is a
single-computer US-equity research and paper simulator with explicit approval.
It is free to run locally. Use the [browser demo](https://gekko2-paper.web.app)
to try the fictional practice lesson and download the paper workspace.
Provider connections and paper records belong to each local copy.

Use [current capabilities](CAPABILITIES.md) for supported functions and limits,
[the completion checklist](COMPLETION_CHECKLIST.md) for remaining release inputs,
and [release readiness](RELEASE_READINESS.md) for verified evidence.
See [the current tooling correction](TOOLING_SECURITY_20261013.md) for the
complete clean audit, preserved lint policy and native CSS maintenance. Dated reports
below describe individual checkpoints.

## Run the prebuilt package

If your ZIP includes `dashboard/out/index.html`, the dashboard is already built.
Extract the **entire ZIP** into a new writable folder, install Python 3.11 or
newer, then double-click **Start Gekko 2.cmd**. Keep its terminal window open.
The launcher uses an available Python, starts the existing local dashboard and
paper bridge, and opens Markets after both services bind. Its one-use launcher
ticket pairs that browser automatically. If the ticket expires, the browser does
not open, or browser restoration is unavailable, open `http://127.0.0.1:3002/#connections` and use
the temporary terminal key. Do not share either key or ticket. This package needs no Node
installation or build commands. It installs no software or paid service.
If Python is missing, use the [official Windows setup guide](https://docs.python.org/3/using/windows.html), then run the launcher again.
See the [usability repair](USABILITY_REPAIR_20261017.md) for the current flow and
the [friend starter verification](FRIEND_STARTER_20261014.md) for the earlier baseline.

A `127.0.0.1` link points to the computer opening it. It is not a remote shared
website. Your friend must start their own copy before opening that link.

If Python or the built dashboard is missing, the launcher shows what to fix.
Starting again reopens the matching running workspace. Startup errors remain
visible for an unrelated occupied port, a different database or a mismatched build;
it never changes ports or replaces another server. If upgrading a running version,
stop its original Gekko terminal and start the new version. Never delete your paper database to fix an occupied port.

For macOS/Linux with this prebuilt ZIP, open a terminal in the extracted folder
and run `python3 -m gekko2.local_api --dashboard dashboard/out --open-browser`.
The optional OpenBB packages and all provider/model credentials still require
your own explicit setup; the starter enables none of them.

## Requirements for a source build

Python 3.11 or newer and Node.js 24 or newer, with npm. Commands below use Windows
PowerShell. On macOS/Linux use `python3`, `.venv/bin/python` and `.venv/bin/activate`.

## First setup

From the project folder:

```powershell
python -m venv .venv
cd dashboard
npm ci
npm run build
cd ..
```

The local core uses only Python's standard library; installing the inherited
`requirements.txt` or the complete OpenBB distribution is unnecessary.
## Start the workspace

After setup, start both the dashboard and bridge from the project folder with one
command. Use this same command after restarting your computer:

```powershell
.venv\Scripts\python.exe -m gekko2.local_api --dashboard dashboard/out --open-browser
```

The starter opens the stock workspace and pairs its own browser. On first use,
save your practice balance and limits in Connections, connect your own Alpaca
chart account (or import completed CSV history), and choose a technique. On
Windows, select **Remember on this computer** to keep that connection encrypted
for your Windows account. A connected session key can also be remembered with
**Remember this connection** without entering it again. Optional AI is separate.
The terminal prints a temporary pairing key. Keep it private. Leave that terminal
open while using the workspace; Ctrl+C stops both local services. A missing build
or occupied port stops startup with guidance instead of opening a partial session.
The static server serves the export only, with no directory listings, hidden files
or paths resolving outside the export. Both services bind only to `127.0.0.1`.

Data is saved in `workspace-data/paper.sqlite3`. It survives closing the terminal
or restarting the computer. The pairing key rotates on every start and never
enters browser storage; each new bridge startup pairs its browser with a short-lived
one-use ticket. Reloads and new tabs can restore the protected browser session for
up to eight hours while the bridge runs. Disconnect, expiry, a different browser
or unavailable browser storage requires ordinary pairing. Remembered provider keys
restore on the same Windows account and database path; session-only keys do not. Use `--database` to select a
different explicit local database. Startup does not enable data updates or research. Previously enabled daily updates and Python research resume their saved schedules; daily updates can request the confirmed data source. Leave both off if you want a fully manual session.

Keep private snapshots using [backup and recovery](BACKUP_RECOVERY.md). Restore
into a separate working file and retain its explicit database path on restart.
See [the current recovery checkpoint](RECOVERY_CHECK_20261009.md) for integrity
and reconciliation corrections.
See [the startup/provider checkpoint](RESILIENCE_CHECK_20261009.md) for concurrent
startup, rollback-journal conversion and durable provider cooldown corrections.
Stop prior local servers before upgrading; keep a consistent private backup and
let SQLite handle existing journal sidecars.

See [saved trading preferences](TRADING_SETTINGS_20261010.md) for Daily/Weekly/Monthly
research and charts. The local export server disables caching so rebuilt page files
load correctly after restart.

For development, run `.venv\Scripts\python.exe -m gekko2.local_api` without the
dashboard flag and `npm run dev` in a separate dashboard terminal. Stop the
development server before building; both use `.next`. Do not run development and
the combined workspace on the same ports. No automatic PC startup is installed.

## Research a stock

1. Open **Markets & charts**, enter a ticker such as **NVDA**, and choose a
   technique if none is selected. Opening a technique inspector does not select it.
2. Press **Research NVDA**. Gekko refreshes eligible prior-day IEX history once per
   successful UTC-day check, fetches the current IEX trade, and applies your saved
   Python rules and risk checks. Manual CSV is preserved. This makes no AI request.
3. Read the chart, findings and any blocker together. Outside trading hours the
   latest trade can be stale: historical checks still work, but a new paper entry
   waits for fresh execution evidence. A no-signal result is a valid outcome.
4. If a candidate qualifies, **Review [technique] draft**, check its values, then
   **Prepare paper draft**. Gekko carries those exact values into the paper desk.
   Approving research and simulating the paper trade remain separate actions.

The initial planning assumption is one share and a 2% stop distance, shown in the
workspace. Use detailed research to change these planning inputs. A planning stop
is not a guaranteed maximum loss or an automatic broker order.

AI explanations and news retrieval are optional and explicit. Each agent's own
AI key/model and personal-memory transmission consent remain separate. **Forget
saved connections** removes local saved keys, not your paper journal or upstream
provider account. See [privacy](PRIVACY.md) and [backup recovery](BACKUP_RECOVERY.md).

See [reopening and history fit](REOPEN_HISTORY_FIT_20261018.md) for session and compatibility limits.

## Use the orbital controls

In **Strategies**, begin with techniques and indicators. Expand **Timeframe &
market availability** to choose Daily, Weekly or Monthly on the connected dial,
then press **Save timeframe**. The history-fit readout shows each stock's actual
completed-bar count and each selected technique's saved lookback before you save. **Markets & charts → Full chart & watchlist tools** has compact orbital choices
using the same saved setting and explicit Save. Before pairing,
the choices remain a preview with a pairing link.
Minute and hourly views remain unavailable because saved inputs are daily.
Choosing a planet changes an unsaved draft; it does not
save or run research. After saving, run fresh research before preparing another
proposal. Arrow keys move between the native timeframe choices.

Technique planets open their rule inspector. **Choose** and **Remove** change
the saved technique selection; opening an inspector does not. The **Indicators**
view lets you search and select evidence for the next research run. Selecting
evidence does not add entry rules or change the fixed indicator defaults.

The five portraits in **My team** open each agent's rules, memory and engine.
Journal's source controls separate the fictional preview, research, paper desk,
execution records and reviews. Connections' map jumps to the actual setup
sections. On the technique, journal and connection rails, Arrow/Home/End explore
without activating a control; Enter or Space activates it. An agent panel closes
with Escape.

Appearance stays under the sidebar's **Customize appearance** control. Light,
Dark, System and motion-off are browser preferences. Reduced motion and a static
fallback keep the controls available when animation or WebGL is unavailable.

## Explore before setup

On Overview, choose **Help me explore**. This five-step fictional lesson needs no
bridge, key, provider account or deposit. Inspect a trend rule, switch between a
qualifying example, no signal and missing evidence, check whole-share sizing and
fees, then record why you would wait or seek further review. Changing the example
clears its earlier decision. Progress exists only while the panel is open.

Teaching values never become imported candles, research, account records or
orders. The $500/1% example explains arithmetic; it does not recommend a stock or
risk budget, assess affordability or promise returns. You still need trustworthy
completed daily history and fresh observations for your own paper workspace.
See [weakness remediation](WEAKNESS_REMEDIATION.md) for what remains unsupported.

## Continue your first session

The **Your next paper step** panel in Connections, Strategies, My team and Journal
uses the paired workspace's current state. It directs you to limits, strategy/data
setup, fresh prices, research or manual work, separate approval/simulation, then
position or journal review. It creates nothing automatically. A failed request,
unknown account state or expired draft produces recovery guidance, not permission
to trade. No signal can end the session without an order.

Journal opens on **Paper desk**. **Paper records** shows the durable execution
events; **Fictional preview** is a separate, explicitly labelled demonstration.
An open position's **Prepare exit** button prefills its symbol and available
quantity. You still enter the stop reference and reason, review the draft, approve
it and separately confirm local simulation. It never closes the position itself.

## First decision

1. Set starting capital, risk per trade, portfolio risk, exposure and fee assumptions.
2. Select a strategy in Strategies. Save Daily, Weekly or Monthly for both research and charts. Expand Customize research settings to save bounded lookbacks and thresholds; lookbacks count bars in the selected timeframe. Selection and saving do not start an automatic scanner.
3. Record a manually sourced price and its actual source timestamp, within five minutes.
4. Prepare a buy proposal with shares, stop and a research summary.
5. Inspect the risk-sized quantity and separately confirm research approval.
6. Confirm local simulation. Freshness, configuration, available cash and risk are checked again.
7. Inspect fills and fees in Paper records; use Paper desk for positions and account totals.
8. To exit, prepare a sell of an existing paper position and repeat approval/submission.

Positions, fees, decisions and fills persist across restarts. Refresh prices for
all open positions before another submission. There are no guaranteed stop losses,
automatic stop orders, realistic spread/queue modelling or live orders in this preview.

Python choices now support an on-demand research run from completed daily CSVs.
Open My team or Journal > Research; see [paper research](PAPER_RESEARCH.md). Manual
stages pause that pipeline and retain the manual proposal path. The optional automatic research scanner runs only after explicit enablement and remains Python-only. Selected AI stages run through explicit consented explanation requests using each agent's own connection, configured inside that agent's panel. The five-stage workflow records each check in the journal.
Preview examples stay separate from durable simulator records.

## Markets, portfolio and your rules

Open **Markets & charts** after pairing, choose a stock and press **Research**.
The workspace gathers eligible daily history, the current IEX trade and your saved
rule checks together. The saved watchlist supports up to ten symbols. Connect
**Connections → Your chart data → Connect chart account** with your own Alpaca
key, secret and free-IEX confirmation. Select **Remember on this computer** to
restore this connection after restart. Connecting alone makes no provider request;
Research or Refresh price checks the actual response. Session-only keys clear on
restart, while saved bars remain. You can also supply completed CSV history.

**Full chart & watchlist tools** opens the detailed history/range controls.
Charts render stored sessions; selecting a symbol or range does not request prices.
Full OHLC data renders candles; close-only data renders a line.
Volume appears below prices. Select **SMA** or **EMA** in **Strategies → Indicators**
to show SMA 20 or EMA 50 on the chart. These use the same completed-bar calculations
as agent research; they do not change entry rules. A short history shows the required
warm-up instead of an invented value. The bar-data table includes exact averages.
21 bars and 63 bars show up to that many bars in your saved timeframe; All shows the saved chart window.
Changing this range crops already-calculated averages without restarting EMA.
Read the source, provenance and bar-data table before interpreting a chart. Weekly and monthly views omit open UTC calendar periods and the leading partial period. The 400 daily-input limit can leave insufficient bars for a strategy or indicator; missing history blocks affected research rather than changing your settings.

Open **Analysis** for **Performance**, **Technical** and **News**. Performance
uses recorded paper fills and fees with FIFO cost basis. Its curve
is sampled at recorded events, not daily portfolio history. Missing or stale open
position observations make current equity and open P&L unavailable and omit
affected historical samples. Refresh position observations in Paper desk.
Observed drawdown may miss losses between events. Exit-fill win rate counts
partial exits and does not measure an AI's prediction accuracy.

Technical shows the latest saved indicator evidence, source/bar timestamps and
run expiry; changed inputs mark it historical. News shows Owl's saved source
links, publication/retrieval times and six-hour recall status. Fetching evidence
and consented AI explanations remain separate, explicit actions. See the
[Analysis workspace guide](ANALYSIS_WORKSPACE_20261014.md).

**Review a paper buy** or **Review a paper exit** opens a draft with the selected
symbol and side. Enter the remaining details, inspect the quantity and limits,
approve research and separately confirm local simulation. Chart clicks submit
nothing; a sell still requires an available paper position.

In **My team**, open any agent and expand **My rules**. Add a reminder, then choose
a daily metric, comparison and numeric threshold for each research condition.
Every saved condition across all five agents must pass together. Missing required
history blocks the check. Save, then run new research; prior research is retained
but cannot be promoted after its agent version changes. Notes are reminders, not
scripts. These extra filters govern generated research, while manual proposals
still use their own review and the deterministic account risk checks.

**Ask your team** works with the Python guide without an API key. It explains saved
portfolio, risk, watchlist and workflow facts using fixed rules. Optional AI uses
the selected agent's own OpenRouter free or paid model connection and requires transmission
consent for each message. Configure it in My team > that agent > AI. It can explain evidence, never change settings or create trades.
Chat and research explanations share defaults of 40/day and 12/minute, adjustable
in Connections. Failed attempts count, and failures trigger a cooldown with no retry or
paid fallback. Conversations are recorded locally. Never put keys in a question.

See [the custom workspace guide](CUSTOM_WORKSPACE_20261006.md) for boundaries.

## Verification

```powershell
.venv\Scripts\python.exe -m pip install -e ".[test]"
.venv\Scripts\python.exe -m pytest (Get-ChildItem tests -Filter 'test_gekko2*.py').FullName -q
cd dashboard
npm test
npm run build
```

See [paper desk](PAPER_DESK.md), [backup and recovery](BACKUP_RECOVERY.md),
[security](../SECURITY.md) and [release gates](RELEASE_READINESS.md).
Current checks and remaining inputs are in the
[privacy and installation checkpoint](RELEASE_CHECK_20261009.md) and
[contributor setup checkpoint](CONTRIBUTOR_CHECK_20261009.md).
The optional research dependency correction and current advisory limits are in
[the dependency checkpoint](DEPENDENCY_CHECK_20261009.md). Existing research
installations need the documented update and bridge restart.

Do not expose ports 8766 or 3002 to the internet. Hosted sign-in, encrypted hosted
credentials and real broker activation are outside the current scope. Real provider smoke tests and public release review remain pending. Apache 2.0 is prepared locally.

## Optional Finnhub quote source

Manual mode requires no provider account. For an explicitly free Finnhub plan,
set `GEKKO2_FINNHUB_API_KEY` privately in the server environment and
`GEKKO2_FINNHUB_FREE_PLAN=1` only after confirming your plan's terms. Restart the
bridge and pair again. Select Finnhub in Connections, then request individual
symbols in the paper desk. No key is entered in the browser or persisted to SQLite.

The local limiter permits at most 40 requests per UTC day and 12 per minute;
failed requests consume budget, and 429 responses trigger a durable five-minute
cooldown. Provider limits may be lower. There is no fallback or automatic retry.
Only fresh source timestamps can become execution evidence. This path is tested
with injected transports; real-key entitlement/smoke checks are still required.

## License and release scope

Original Gekko 2 project code uses Apache License 2.0; see LICENSE and NOTICE. Third-party dependencies keep their own licenses. The first release target is self-hosted paper trading. Hosted accounts and live orders are outside that target. Follow the current [completion checklist](COMPLETION_CHECKLIST.md) for remaining implementation and verification work.

Original upstream copyright/license texts and remaining review gaps are recorded
in [the notice recovery checkpoint](UPSTREAM_NOTICE_REVIEW_20261012.md).
The source archive remains review-only until the release checklist is complete.

## Your own AI key and bounded changes

Pair the local bridge in Connections. Open **My team**, click an agent, choose
**AI**, then enter your own OpenRouter key and a supported model ID. Choose Free
with `provider/model:free`, or Paid with explicit billing consent. Choose **Connect my key**, then
save that agent's engine to the paper workspace. Repeat for whichever agents you
want on AI: Gekko, Hawk, Owl, Beaver and Octopus each have their own key/model
connection. A key entered for one agent is never automatically reused by another.
Use Python or Manual for any agent without a key.

The password field clears on submit. Select **Remember on this computer** for
Windows-encrypted restart recovery, or keep the key session-only and re-enter it
after restart. Entering a key or choosing AI makes no model
request. Run research first, then explicitly consent to each selected AI stage's
explanation. Chat uses the chosen agent's own connection too. All agents and both
features share one adjustable request budget and circuit, defaulting to 40/day UTC
and 12/minute; five keys do not multiply these limits. Request caps are not dollar
spending caps. Provider limits may be lower. Proposal
preparation and simulation still require current evidence and separate human
approval. Removing or rotating an agent's connection invalidates that agent's
explanations; missing required AI evidence blocks an unfilled research proposal.

Optional terminal setup uses `GEKKO2_LLM_<AGENT>_KEY`,
`GEKKO2_LLM_<AGENT>_MODEL` and `GEKKO2_LLM_<AGENT>_FREE_PLAN=1`, with an uppercase
agent such as `HAWK`. Existing `GEKKO2_LLM_KEY`, `GEKKO2_LLM_MODEL` and
`GEKKO2_LLM_FREE_PLAN` apply to Gekko only; they do not configure the other four.
These environment credentials must stay private and be reviewed separately from
session key removal. Internal configuration/API engine IDs still use `llm`; the
interface labels this engine **AI**.

See [five agent AI connections](PER_AGENT_AI_20261007.md) for the setup and current
isolation, privacy and browser verification.

Each agent's **Memory & learning** panel saves your portfolio personality and
reviewed lessons locally. Learning is opt-in; suggested lessons need your approval.
To use Owl online, enable the default keyless OpenBB Nasdaq source in Connections
or connect Finnhub/Alpaca, then explicitly fetch research for a symbol. Install
the optional SDK with `.venv\Scripts\python.exe -m pip install ".[research]"`.
The AI consent step names the outside provider and covers selected personal
memory and retrieved research. See [smart agents and tools](SMART_AGENTS_20261007.md).

In each strategy’s research settings, open Adapt within my boundaries. Save allowed parameter ranges and choose automatic application or review. Submit a changed value with a reason and fresh research evidence. No background optimizer generates changes. Applying invalidates older research and unfilled proposals; it cannot change your account risk or permissions. See [privacy](PRIVACY.md) and [completion checklist](COMPLETION_CHECKLIST.md) for data handling and remaining verification.


## Automatic daily history updates

After pairing the bridge and fetching at least one symbol with your own free
Alpaca IEX history connection, open **My team → Automatic daily updates**.
Enable the checkbox and choose **Save daily updates**. Python updates eligible
saved symbols after 00:30 UTC (08:30 Malaysia time), without AI tokens. Keep the
bridge and PC running; the browser may be closed. After restarting, reconnect
session chart credentials for updates to resume. Optional advanced environment
setup supports unattended restarts. The next eligible check catches up with the
current bounded history window. CSV imports remain manual.

A paired visible tab reads saved workspace data every minute, and Markets reloads
changed chart history. This does not provide minute/hourly bars or streaming
prices. Failed automatic attempts wait until the next UTC day; correct the issue
and fetch manually if needed sooner. Use **Stop daily updates** to disable it.
See [daily-sync limits, recovery and verification](DAILY_HISTORY_SYNC_20261012.md).


For dashboard-only preview, activate Python 3.11+ and run `npm start` from
`dashboard`, or run `.venv\Scripts\python.exe -m gekko2.local_dashboard --directory dashboard/out`
from the root. This uses the same contained localhost server without starting a
trading workspace or provider worker. `npm run dev` also stays on localhost.
See [source handoff and startup](SOURCE_HANDOFF_20261012.md).
