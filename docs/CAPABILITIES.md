# What Gekko 2 currently does

Updated 8 December 2026. The [web demo](HOSTING.md) offers an interactive
dashboard and fictional practice. This guide describes the downloadable
self-hosted paper workspace. Dated audits and blueprint milestones are historical
evidence. Adapter contracts or catalog metadata do not activate a market or broker.

## Available in the workspace

| Area | Available behavior | Boundary |
| --- | --- | --- |
| Analysis | Dedicated Performance, Technical and News views reuse accounting, saved research and Owl source evidence; explicit timestamps, expiry and missing-data states | Read-only results, not a new backtest, sentiment engine or live feed; see [Analysis workspace](ANALYSIS_WORKSPACE_20261014.md) |
| Setup and storage | One local workspace, guarded reopening of the matching running workspace, one-use launcher pairing, browser-session reload restoration, user-set account limits, audited SQLite records, consistent backups and recovery | Loopback only; restoration requires both the protected session cookie and origin-specific random proof, lasts at most eight hours and ends on bridge restart; blocked browser storage preserves ordinary pairing; no hosted login or shared-account service |
| Markets and timeframe | US stocks/ETFs, saved watchlist up to ten symbols, Daily/Weekly/Monthly shared by charts and research; exact completed counts and selected-technique lookback requirements shown before saving a timeframe and researching a stock | Inputs are completed daily records, up to 400 per symbol; longer timeframes can lack enough history; counts do not prove freshness, calendar completeness, a signal or rotation alignment; settings never change automatically |
| Charts | Stored OHLC candles or close-only lines, volume bars, selected SMA 20 / EMA 50 overlays, ranges, source/provenance and exact-value tables | Moving averages use the research calculator on all saved completed bars before view cropping; other indicators remain research evidence; no provider request; open and leading partial UTC periods are excluded; exchange-calendar completeness is not certified |
| Techniques | Trend Continuation, Mean Reversion, Volume Breakout and Relative Strength Rotation; bounded editable parameters | Opening an inspector does not select a technique; selection does not run research; lookbacks count bars in the saved timeframe |
| Indicators | SMA, EMA, RSI, MACD, Bollinger bands, ATR, ADX, Stochastic, OBV, ROC, Volume SMA, Supertrend and Ichimoku evidence | Fixed indicator defaults; required fields/history must exist; VWAP is shown as unavailable for daily inputs; evidence does not add entry rules |
| Five agents | Gekko, Hawk, Owl, Beaver and Octopus; independently choose Python, Manual or AI | Manual pauses affected research; Python uses deterministic rules; AI supplies consented explanations, without order authority |
| Personal rules | Per-agent reminders and up to five numeric AND research conditions | All agents' conditions must pass; reminders are not executable code; no general script, OR or crossover builder |
| AI connections/chat | Optional separate OpenRouter key/model for each agent; free or explicitly acknowledged paid plan; local Python guide without a key | Direct non-OpenRouter provider keys are unsupported; connecting makes no model request; session-only or explicitly remembered with current-user Windows DPAPI; no plaintext fallback |
| Memory | Shared portfolio profile, separate bounded agent notes, opt-in lesson suggestions and review before acceptance | Reviewed retrieval, not model-weight training; cannot change risk, permissions or orders; external personal context requires consent |
| Research platforms | Keyless OpenBB Nasdaq when the optional SDK is installed; optional Finnhub/Alpaca company-news accounts with Windows remember opt-in; explicit source selection and fetching | News titles/excerpts and links are not verified full articles or fresh execution prices; online Owl AI needs a ready source; no silent fallback |
| Price/history sources | Manual observations and completed CSV; optional server-configured Finnhub quotes; user-entered Alpaca IEX chart account with Windows remember opt-in, request-driven latest IEX trades, optional environment setup and opt-in daily updates for saved Alpaca symbols | Local bridge/PC must remain on; session-only keys clear on restart; remembered keys restore on the same Windows account and workspace path; daily inputs are not streaming prices; CSV is preserved; quote/history credentials are separate from company-news credentials; real user-account entitlement checks remain pending |
| Research workflow | Unified stock chart/findings/review; explicit stock research refreshes eligible daily IEX data, fetches current price and runs five-stage frozen checks; qualifying candidates can become exact-value paper drafts | No model request, automatic approval or simulation; stale quotes block new entries; short CSV history directs the user to import more or change settings; a connected IEX source may refresh short history without guaranteeing enough bars; CSV is preserved; scheduled Python scanner remains separately enabled and does not fetch or trade |
| Research assumptions and draft recovery | Markets and detailed research share one explicitly saved shares/stop setting; prepared research drafts show outdated evidence after bound history or agent settings change, with affected approval/simulation controls blocked | Saved assumptions also apply to separately enabled scheduled research; saving preserves its enablement and cadence, never turns it on; account limits remain separate; manual drafts retain their own provenance and validation |
| Bounded adaptation | User-submitted parameter proposals, permitted ranges, same-history signal comparisons and automatic-within-boundaries or review application | No background parameter generation; not a backtest; changing settings invalidates older research and unfilled proposals |
| Paper trades/journal | Risk-sized buy/exit proposals, separate research approval and simulation, attributable events, CSV export, repeat-safe fills and restart recovery | Local observation-price simulator; configured fees; stop/target inputs are not automatic broker orders; no spread, slippage or gap modelling |
| Portfolio | Local USD fills/fees, FIFO cost basis, observed open marks and event-sampled equity/drawdown | Missing/stale marks make affected values unavailable; no daily marked history, external holdings or cash-flow accounting; exit-fill win rate is not AI accuracy |
| Interface | Accepted dark/light/system universe, interactive agents and controls, persistent theme/motion preferences, keyboard access and static WebGL fallback | Appearance is browser-local; timeframe selection is a draft until Save; journal/connection rail focus does not activate an action |
| Beginner practice | Fictional guided lesson with qualifying, no-signal and missing-evidence examples | No account, API, research import or order writes; arithmetic teaching, not suitability or stock recommendations |

## Not available in this release

- Real-money trading, connected broker execution or approval-off autonomous orders.
- Hosted multi-user accounts, hosted credential storage or a remotely accessible paper bridge.
- Crypto, Asian markets, intraday/tick analysis, futures, options, FX or bonds.
- Activated TradingView webhooks, Moomoo OpenD or arbitrary custom connectors.
- General user-authored executable strategies or editable indicator defaults.
- Validated strategy profitability, untouched-data backtests, benchmarks, financial
  suitability assessments or achievable income/return promises.

Broader integration modules are foundation contracts tested with injected
transports. They do not make those features usable in the current dashboard.
The 100-scenario assessment is a conceptual review, not 100 successful executions.

## Start and verify

Use [local setup](QUICKSTART.md), then [the acceptance cases](RELEASE_ACCEPTANCE.md).
The [19 October first-run review](FIRST_RUN_REVIEW_20261019.md) records shared
research assumptions, visible outdated-draft recovery and current local checks.
The [18 October reopening/history-fit checkpoint](REOPEN_HISTORY_FIT_20261018.md)
records the preceding verified local correction and private test handoff.
The [completion checklist](COMPLETION_CHECKLIST.md) separates finished local work
from outstanding release inputs. [Release readiness](RELEASE_READINESS.md) gives
current evidence and links to earlier checkpoints.
