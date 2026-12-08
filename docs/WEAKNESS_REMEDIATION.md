# Weakness remediation — 2026-10-05

Historical remediation record. [Current capabilities](CAPABILITIES.md),
[the completion checklist](COMPLETION_CHECKLIST.md) and
[release readiness](RELEASE_READINESS.md) supersede earlier status statements
below. The 100-scenario assessment is conceptual, not an executed test suite.

Scope: address the highest-priority findings from the 100-scenario assessment
within the agreed free, self-hosted, human-approved paper release. The original
Gekko 1 and accepted universe artwork/composition are untouched. This is not a
claim that Gekko handles every profile or that 100 scenarios have been executed.

## Current verification update — 2026-10-06

The preceding browser URL restriction is resolved. The October 5 orbital shell
gate and October 6 paired operational pass are complete within their recorded
scope. CSV races and expired-pairing status were corrected. Actual CSV chooser,
completed Edge export, paper buy/exit, restart/backup, customization, Manual/data
blocks, adaptation and opt-in scanner verified. See
[operational evidence](OPERATIONAL_ACCEPTANCE_20261006.md); 25 frontend tests, lint,
TypeScript and production export pass. Real-provider/LLM browser, another-machine,
redistribution/publication and unpatched development advisory gates remain open.
Earlier dated pending statements below describe historical checkpoints.

## Implemented in the October 5 pass

| Weakness | Concrete change | Evidence / limit |
|---|---|---|
| Pre-authentication connections could retain unbounded workers | Set a five-second socket inactivity timeout in handler setup and cap active workers at 16; close excess connections | Loopback regression tests cover expiry/cap and unchanged state. Hostile local traffic can still interrupt availability. |
| Controls suggested approval could be disabled or unsupported markets activated | Replace preview approval/adaptation toggles with actual requirements; disable crypto/Asia and intraday choices; normalize unsupported saved preferences | Preference regression test; server authority still requires human approval. |
| Providers/agents sounded more capable than their implementation | Label unavailable connectors and setup-required quote/history feeds; describe Owl's data checks, four saved rule families, evidence-only indicators and one shared LLM connection accurately | Snapshot declares capabilities and each catalog preset's research support; API regression test. No news, financial planning or custom rule builder. |
| Beginners needed setup and knowledge before they could learn | Add Help me explore to Overview: fictional budget, evidence, whole-share size/fees, choice and reflection in five steps | Three cases: qualifying rule, no signal, missing evidence. No key, data import, persistence or order calls. This is teaching, not real market discovery. |
| A no-trade result felt like failure | Explain empty/blocked research, preserve blockers, allow waiting in the lesson and explain that approval cannot override missing evidence | Existing backend gates preserved. Five stages are not independent forecasts. |
| Decisions lacked reflection prompts | Add evidence/counterargument prompts and journal review questions about rule/source/fees and deliberate changes | Reflection does not generate returns, suitability ratings or confidence scores. |
| Disconnect/security/privacy documentation could mislead | Clarify tab-only disconnect versus process-key rotation, current model transmission consent, local fonts and unsupported hosted/live scope | Updated threat model, privacy, quickstart and security policy. Private publication contact remains pending. |

## Example acceptance walk-through

1. Open Overview and choose Help me explore; the bridge may be offline.
2. Keep the fictional $500/1% example. A $50 share with a $49 reference has $1
   planned distance; including the 10 bps entry fee within the $5 risk budget,
   the lesson sizes four whole shares, a $0.20 fee and $299.80 remaining cash.
   Planned risk is $4.20 and excludes exit fees, gaps and slippage. The local
   simulator may size fractional shares; real-broker eligibility is unverified.
3. Switch to No signal or Missing evidence: quantity becomes zero and further
   review is unavailable; waiting remains a complete outcome.
4. Explain your decision. Changing budget, risk or case clears the prior choice
   and reflection. Close/reopen to discard the lesson; no durable trade exists.
5. Open Connections only when ready to set up your own paper limits and source
   data. Lesson values are not copied into the account or research engine.

The arithmetic is tested. The latest visual/keyboard interaction walk-through
remains pending because the browser tool rejected the local preview URL in the
preceding pass. No workaround or successful interaction claim is made.

## Still open, with an honest next gate

| Area | Current boundary | Work required before claiming support |
|---|---|---|
| Development dependency security | One unpatched braces advisory produces seven high npm development-chain entries | Compatible patched version/tooling migration plus audit, lint, tests and build; do not force incompatible upgrades |
| Latest UI/device accessibility | Existing components/focus behavior reused; new lesson not visually inspected | Desktop/mobile, both themes, keyboard/focus, zoom, motion-off and WebGL fallback checks |
| Real data onboarding/discovery | Users provide a watchlist and completed data; manual quotes and optional provider paths exist | Credential/entitlement smoke tests, transparent freshness/feed limits; exchange calendar and corporate-action evidence |
| User goals and financial suitability | Fictional exercise and user-set account limits only | Any future profile capture must avoid manufacturing suitability or achievable income/return claims; professional planning is not this release |
| Strategy validation | Rule matching and same-history change evidence, not a backtest | Bias/cost-aware backtesting, untouched evaluation periods, parameter robustness and benchmarks before performance claims |
| Fill realism | Immediate observation-price simulator; stop is an input, not an automatic order | Spread/slippage, liquidity, partial fills, session calendar, gap/stop behavior and execution/recovery tests |
| Portfolios/cash flows | One local USD book; no external holdings reconciliation or multi-currency accounting | Audited deposits/withdrawals, external import reconciliation and currency-specific accounting before portfolio claims |
| Autonomy and broader markets | Approval always required; four daily US rule families; optional per-agent OpenRouter AI connections | Separate specifications/tests for any broader functionality; unavailable crypto/intraday/Asia/brokers remain disabled |
| Publication readiness | Source review only | Another-machine install, private reporting contact, redistribution review, repository destination and publication authorization |

Existing limits remain enforced server-side. Missing evidence, unsafe requests
and unsupported capabilities should produce an honest block, not a substitute
trade. Expanding markets, hosted accounts, live orders or paid services is outside
this remediation pass.

## Verification

Final local checks: 426 full-checkout Python tests, nine frontend tests, scoped
lint and production export passed. The allowlisted source package contains 114
files and 113 verified content hashes, with valid local documentation links;
147 extracted Python tests passed using this host's test environment. The extracted
package resolves its own modules. This is same-host evidence, not another-machine
installation or a browser/real-provider check.
The 100-scenario matrix remains the original conceptual baseline; it is not
silently relabelled as a successful test suite.

## First-session continuation completed — 2026-10-05

Replaced the setup-only guide with current-state next-step guidance that remains
available through research, approval, simulation, positions and records. Added a
reviewed exit prefill, destination-heading focus, operational Journal default and
explicit Fictional preview label. Fixed the lesson's fee-budget mismatch without
changing deterministic execution/risk rules. The detailed $500 HTTP acceptance
case and seven navigation regression checks are described in RELEASE_ACCEPTANCE.md.
427 Python tests, 16 frontend tests, lint and production build passed. Latest
browser/provider/another-machine checks and the dependency advisory remain open.
