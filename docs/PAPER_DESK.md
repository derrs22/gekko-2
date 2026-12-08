# Local paper desk

The authenticated loopback bridge now connects the interface to the existing risk
service, PaperBroker state machine and five-stage journal. Its first operational
market is explicitly US equities in USD with no borrowing.

## Durable operations

- `PUT /paper/settings`: starting capital, ordered risk ratios, exposure <=100%, fee assumption.
- `PUT /paper/observations`: manual source price/timestamp, five-minute maximum age, no future or older replacement.
- `PUT /paper/proposals`: selected strategy, side, quantity, stop, summary and current settings/library versions.
- `PUT /reviews`: research approval/rejection, still separate from submission.
- `PUT /paper/execute`: approved proposal identity. No arbitrary broker order endpoint.

A proposal freezes configuration, library and risk-setting versions. Execution
rechecks them, approval expiry, source timestamps, all open-position valuations,
price drift, available position for exits, cash including fees, and shared risk limits.
Approval expires after ten minutes; observations after five. Rejected or expired
research cannot execute. Settings changes require new research. Changes to initial
capital are prohibited after the first proposal.

Fills use the supplied observation price with the chosen fee assumption. This is a
local simulation, not exchange execution or proof of real provider readiness.
Quantities can decrease on submission but cannot exceed the reviewed quantity.
A stop is a planned-risk input and is not a guaranteed loss cap or an automatic exit.

## Consistency and recovery

A SQLite `BEGIN IMMEDIATE` transaction serializes account reconstruction, risk,
submission, fill, fee and journal writes across threads/processes. Exceptions roll
all of them back. Retrying a submitted identity reads its stored state rather than
submitting again. FIFO exits release the original entry's remaining stop risk.
Account state is reconstructed from orders and fee assumptions, never browser data.
Unknown states and a failed hash-chain audit block new submissions.

The browser uses explicit refresh, suppresses stale request responses, holds its key
only in memory and disables mutation controls after a failed request until refresh.
Journal export includes sanitized facts, not arbitrary research payloads or secrets.

## Current boundaries

No external broker account is active. Finnhub is an optional server-key quote source; it is inactive until explicitly configured and selected. Optional local Python scanning and consented user-key LLM explanations are implemented as research only. They never approve or submit orders. Realistic liquidity, corporate actions, multi-currency books, auto-stop execution, hosted auth and broker submission remain unavailable.

The `PUT /providers` owner command chooses Manual/Finnhub. `PUT /paper/quote` reserves a persistent request budget before calling the selected Finnhub endpoint. Quotes keep provider timestamps; redirects and other URLs/methods are rejected. Credentials are resolved only from Gekko 2-specific environment names. Failed requests cannot roll back quota reservations.
