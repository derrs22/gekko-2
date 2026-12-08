# Your universe, your rules

This checkpoint describes implemented features in the working checkout. It is
not a strategy validation, live-provider acceptance report or approval to publish.
Previously built source-review ZIPs remain snapshots of their earlier code.

## Market evidence

Markets displays your saved research watchlist, up to ten US stock or ETF symbols.
Add history through the research desk: import your own completed daily CSV or make
an explicit request with your own configured free Alpaca data account. The chart
endpoint only reads authenticated, audited local history. Changing symbols or
ranges makes no market-provider request and uses no fictional ticker prices.

Daily candles require open, high, low and close for every displayed session.
Close-only history renders a closing-price line. The ranges show up to 21 sessions
(1M), 63 sessions (3M), or all sessions in the saved chart window. Source and
provenance stay visible, with an accessible exact-value table. These are historical
daily prices, not fresh execution quotes or a continuous real-time feed.

Only daily US stocks and ETFs are selectable now. Crypto, Asian markets and
intraday choices are visibly unavailable; a menu label does not activate a market.
User CSV source, split adjustment and exchange-calendar attestations are not
independently verified. Alpaca IEX covers one exchange rather than consolidated
market volume. See [paper research](PAPER_RESEARCH.md).

## Agent rules

Each of Gekko, Hawk, Owl, Beaver and Octopus has **My rules**. You can save up to
five numeric conditions and 500 characters of notes per agent. Supported measures
are daily close, daily volume, 20/50/200-session close averages, RSI(14) and the
20-session percentage return. Comparisons are greater than, at least, less than
and at most a finite numeric threshold.

All saved conditions across all five agents are shared AND filters on generated
preset research: every condition must pass for a candidate to qualify. An empty
list adds no filter. A failing condition produces no signal; missing required
history blocks the candidate. The run records individual actual values and
reasons, including missing evidence, rather than hiding the first failure.

Notes are reminders or checklists. They are never evaluated as Python, JavaScript,
natural-language trading commands or risk policy. Notes may be included as
untrusted context in a consented model request, with no additional authority.
Saving notes or conditions changes the agent version; previously frozen research
and research-backed drafts must be refreshed before promotion or submission.
Existing fills, positions and audit records remain intact. Manual drafts are a
separate path and do not automatically run these research filters; they remain
subject to approval, current observations, position checks and account risk.

There is no arbitrary script execution, OR expression editor, indicator crossover
language or model-created rule execution in this version. Supported presets keep
their own bounded lookback/threshold settings. **Manual** engine still pauses the
research pipeline. Choosing Python does not make a broker trade automatically.

## Ask your team

The **Python guide** needs no API. It uses fixed explanations of saved workspace
facts and the paper workflow; it is not a language model or market prediction.
The agent selector chooses a perspective. AI may use a separately configured
key/model for each agent; shared workspace inputs and role prompts still do not
create independent verified forecasts or external research feeds.

Optional **AI** uses the selected agent's own OpenRouter key and explicitly
confirmed free model. Open My team > agent > AI, connect that agent's key/model,
then save its engine. Connections are independent and never automatically copied
between agents. Python and Manual remain usable without a key. Session keys stay
in bridge memory until removal or restart. Every send requires consent
to transmit the question, selected workspace evidence and recent conversation to
the external provider. Chat and research explanations share the existing durable
40 requests per UTC day and 12 per minute budget across all five agents and local
workspaces in the same database. Separate keys do not multiply these limits. Failed attempts count; validation/provider failures trigger a
five-minute circuit. There is no automatic retry, paid fallback or quota bypass.
Provider allowances may be lower than these local ceilings.

Answers are recorded locally and bound to the evidence as it existed then. A
changed workspace or the selected agent's changed model connection discards an
in-flight AI answer. The model
has no tools, order authority, settings authority, news fetch or guaranteed return
forecast. Do not paste credentials or account secrets into questions or notes.
See [privacy](PRIVACY.md) and [the quickstart](QUICKSTART.md).

## Portfolio and paper decisions

Portfolio metrics replay audited simulator fills, fee assumptions and observed
quotes with Decimal arithmetic. FIFO cost basis includes entry fees; realized
P&L allocates entry fees to sold shares and includes exit fees. Open P&L uses the
remaining cost basis. Settled cash does not subtract unfilled-order reservations.
Exit-fill win rate counts profitable sell fills, including partial exits; it is
not an AI win rate or a strategy-quality score.

The equity curve samples recorded account/price events in ingestion order using
only marks available at that event. A later quote never reprices an earlier point.
Missing or stale position marks omit affected historical samples and make current
equity/P&L unavailable. The coverage message reports omissions. This is not a
daily backtest; observed drawdown can understate losses between events. Corrupt
or unknown-order accounting shows its recovery blocker instead of a zero balance.

Buy and exit controls route to the existing paper draft with symbol and side.
They create no proposal or order merely by opening the form. Users complete the
draft, review its risk-sized quantity, approve research and separately confirm
simulation. Sells require available holdings and do not open shorts. Current
evidence, fees and account limits are checked again. A chart, conversation or
agent note cannot override them. No live broker, borrowing, automatic stop order,
benchmark return comparison or suitability assessment is provided here.

## Chart attribution

The market chart uses TradingView Lightweight Charts 4.2.3 under Apache 2.0.
The visible chart creator notice and link are preserved in the interface, and the
upstream notice is retained in [third-party notices](THIRD_PARTY_NOTICES.txt).
TradingView is the chart-library creator; this does not connect a TradingView
account or enable a broker integration.

## Current verification

Checkout verification: 475 backend tests and 35 frontend tests pass, together with
the declared frontend lint scope, TypeScript and production export. Backend tests
cover rule bounds/versioning, missing-history blocks, FIFO fees and partial exits,
no future repricing, authenticated history reads, local chat persistence, consent,
shared request budgets, validation failures and concurrent duplicate requests.
The frontend tests execute the shipped handlers for rule saves, chat submission,
history reads and paper draft handoff. A repeated chat submit is guarded before
React reports busy. The rollback test freezes the analytics read-time timestamp
so it still compares all persisted state after an injected disk failure.

Browser inspection used a separate disposable fictional $500 workspace with
200-session OHLC and close-only imports, three simulated fills and no real keys.
Verified chart types and 21/63/all-session ranges, exact tables, portfolio figures,
buy/sell draft prefill without writes, Python chat, disabled unconfigured AI,
all five rule panels, saved RSI filtering yielding no signal, light/dark layouts,
mobile keyboard focus and Escape return. Checked 390px, 320px, 701px and desktop;
the sixth navigation item now fits narrow screens. Theme/motion preferences persist
across reload while pairing must be repeated. Screenshots and the local finish
record live in docs/design and are excluded from source distribution.

These are local fixture checks. No real model/provider request, broker action,
live order, deployment or publication was performed. Prior scene/WebGL checks
remain historical evidence; this pass did not repeat every earlier failure mode.
Real user-owned provider/LLM and another-computer checks remain release inputs.
