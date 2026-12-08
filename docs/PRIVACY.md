# Privacy and data handling

Gekko 2 is currently a single-computer, self-hosted paper workspace. There is no Gekko-operated hosted account, telemetry collector or broker connection in this release scope. This document describes the implemented source-review path, not the inherited private project or future integrations.

## Your computer

The local SQLite workspace stores imported price history, observations, settings, agent choices, research evidence, paper proposals, approvals, simulated fills/fees, journal entries, adaptation ranges/decisions and provider request counters. Backup/export files may contain this private data. Treat the database, backups and CSV exports as personal records; do not commit or upload them. Browser preferences store appearance and preview selections. Local bridge access keys remain in tab memory and rotate on restart. Browser reconnection uses the separate protected session described below; remembering a provider account does not make the bridge access key permanent.

Records are append-only for audit and recovery. Removing a watchlist symbol excludes it from future research but preserves its historical records. Removing an agent's model connection disables that agent's credential and removes its remembered entry, not previously saved explanations or conversations. There is no selective historical-record erasure feature. For a clean workspace, stop the bridge, retain any backups you need, and use a new explicit database path. Deleting a database while it is running is unsafe; operating-system backups and copied exports are outside the application’s control.

## Credentials

Users may enter their own OpenRouter API key and free or explicitly approved paid model in each agent's AI panel. Gekko, Hawk, Owl, Beaver and Octopus have separate connections; credentials are never automatically copied between agents. The password field is cleared on submit. The loopback request sends the key to the local bridge. Without remembering, the key lasts only until removal or bridge restart.

With **Remember on this computer** selected, Windows DPAPI encrypts the connection for the current Windows user. Remembered slots are separate for each of the five agents, Alpaca chart/history data, Finnhub news and Alpaca news. Model selections and explicit free/paid plan confirmations are saved with the applicable key. An already connected account can also be remembered without entering or displaying its key again. Connecting, remembering and restoring accounts make no provider or model request and do not grant trading authority.

The protected file is beside the selected database, named `<database>.credentials.<namespace-hash>.dpapi`. Its encryption is bound to the database path and the workspace/user identity. Provider keys are never deliberately stored as plaintext, in browser storage, in SQLite, in request logs or in source bundles. SQLite stores only nonsecret connection preferences and disabled/remembered flags for this feature. There is no plaintext fallback when secure storage is unavailable. Non-Windows installations can use session-only connections.

Remembered accounts restore when the same Windows user restarts the same workspace. A new Windows profile, an unrecoverable DPAPI key or a different database path requires reconnecting; copying the protected file is not a portable credential backup. Protect your OS session, browser extensions and computer: this local secret store does not isolate credentials from malware or an administrator acting as your Windows user. The local bridge uses loopback HTTP and is not an internet-facing account service.

Removing a connection also disables its stored entry. **Forget saved connections** disables the supported key-based connections and attempts to delete the encrypted file. Audited disabled markers prevent an old saved key or an environment fallback from silently returning after restart, including when deletion fails. A failed deletion is reported; encrypted bytes may remain until the file can be removed. These actions do not revoke keys at their providers or erase explanations, conversations, exports or earlier backups. Revoke a compromised key with its provider.

Optional environment credentials must stay out of source control. Agent-specific names are `GEKKO2_LLM_<AGENT>_KEY`, `GEKKO2_LLM_<AGENT>_MODEL` and `GEKKO2_LLM_<AGENT>_FREE_PLAN`; paid setup uses `_BILLING_MODE=paid` and `_PAID_PLAN=1`. Legacy unsuffixed variables configure Gekko only. Explicit connection choices suppress silent environment fallback for that slot on restart. Review or remove environment values separately; forgetting a connection does not edit your operating-system environment.

The starter pairs its browser using a one-use handoff ticket expiring after two minutes and removes that ticket from the URL before exchange. Reopening a matching running workspace does not create a second bridge. The runtime access key remains in tab memory.

Reload/new-tab restoration requires both a session-only HttpOnly, SameSite=Strict cookie scoped to `/session` on loopback and a cryptographically random proof saved under `gekko2.browser-proof.v1` in the dashboard origin's local storage. Neither part alone grants access; another localhost port cannot read that origin-specific proof. Provider/API keys and the runtime bearer key are not stored there. Server-side session hashes last at most eight hours, are bounded to sixteen entries, and do not survive a bridge restart. The proof alone can remain after expiry or a crash, but cannot restore an expired or restarted server session.

Disconnect revokes browser sessions, invalidates pending launcher tickets and clears the origin proof after successful revocation. A failed revocation keeps the connection visible with retry guidance. Exact Origin/Host checks apply before all session operations, and a connection epoch prevents an older request from restoring a session after logout. Blocked browser storage falls back to ordinary pairing. A different browser, expired session or lost proof may need the temporary terminal key; a newly started bridge can issue its new launcher ticket. This remains single-computer loopback access, not a hosted login service. Protect your browser extensions, operating-system account and computer.

Revoking resumable sessions does not erase the runtime bearer key already held in
another authenticated tab. Those tabs can remain connected until independently
disconnected or until a bridge restart rotates the key. Disconnect does not revoke
provider API keys or delete remembered provider accounts; use their separate
removal/forget controls or revoke a compromised key with its provider.

## External requests

Fonts and universe artwork are bundled and served locally. The workspace no longer loads Google Fonts automatically. Development/build dependency downloads are separate from runtime provider transmissions.

No provider request occurs merely from entering a key, selecting an agent or enabling the local scanner. Explicit quote/history requests send the requested symbol and provider credentials to Finnhub/Alpaca respectively. An explicit, consented AI explanation sends frozen research stage summaries, candidate checks and selected indicator evidence to OpenRouter and its routed model provider. This can include symbols, source descriptions, prices, quantities and risk-check results; avoid private identifiers in imported source descriptions. Provider credentials travel over HTTPS. Model responses are saved locally with their run, model and input versions.

Gekko’s request limits and free-mode zero-price gates are not a provider privacy policy or paid-mode spending cap. External providers control their own retention, account terms and data handling. Review their current terms before submitting research. The application does not promise zero retention or anonymous model processing. No external model output receives broker, order, permission or account-risk authority.

## Persistent agent memory and research sources

The local audited database also stores the user profile, per-agent notes, pending
learning suggestions and retrieved news titles/excerpts. Only approved notes enter
future recall. Forget removes active recall, not historical audit records or backups.
Learning suggestions require opt-in and user review; no model weights are retrained.
The explicit AI transmission checkbox covers the selected profile, approved memories
and retrieved sources sent to OpenRouter and its selected model provider. Requests
without the backend context-consent flag exclude these fields and previous chat
replies, which could contain personal context. Even with consent, older replies
are shared only while their memory/profile version and research-source context
still match the current request; forgotten notes and expired sources cannot return
through conversation history. Legacy records without that context marker stay
local. Forget cannot retract information already sent to an external provider.
Do not enter secrets.

Research fetching sends only the selected public symbol and any required provider
credentials to the chosen source. Keyless OpenBB Nasdaq runs with an isolated home
and no inherited provider credentials. Sources are not fetched merely by enabling
OpenBB; the user requests retrieval. Headlines/excerpts are untrusted evidence,
have six-hour recall freshness and never grant trading authority. See
[smart agents and tools](SMART_AGENTS_20261007.md) for exact boundaries.

## Sharing and publication

The allowlisted source-review archive excludes credentials, local databases, backups, logs and private reference images. Review any files you add before publication. Trade exports are separate personal artifacts, not part of the public code. A maintainer-controlled private security contact must be established before public release; until then, do not share sensitive diagnostic files publicly.

## Fictional exploration lesson

Help me explore runs locally in the browser without a paired bridge. Its fictional
budget, example selection and written reflection are held only in component
memory while the panel is open, never transmitted to providers or added to the
audited workspace. Opening Connections does not transfer or execute lesson values.

## Custom rules, charts and conversations

Agent checklist notes and numeric research conditions are saved in the audited
local agent configuration. Historical versions remain after edits. Markets reads
saved daily history through the paired bridge; choosing a symbol or chart range
does not request market-provider data. Portfolio analysis reads existing simulated
fills and observations. The TradingView creator links open only when clicked.

Chat questions and answers are retained locally as append-only conversation
records; the interface shows the latest twenty. The Python guide makes no model
request. Every user-key AI chat submission requires explicit consent and sends
the question, account limits and
state, recent proposals, agent rules including checklist notes, library selections,
history metadata and bounded latest research evidence to OpenRouter and its routed
model provider. With personal-context consent, up to three current-generation
question/answer pairs from the chosen agent may also be sent. Without that consent
no previous conversation is sent; another agent's conversation is never borrowed.
The selected agent's own connection receives
the request. All five agents share the same durable request budget and circuit as
AI explanations, defaulting to 40/day UTC and 12/minute. Users can change these
caps in Connections without resetting counted attempts; separate keys do not
multiply them. Request caps do not impose a paid-provider spending limit. The
request's explicit destination-labelled context consent also covers the profile,
approved memories and retrieved sources described above.
Do not put private identifiers or secrets in questions, notes or source labels.
Removing the model connection does not erase prior conversations. Model output
is plain advisory text and cannot create orders or change configuration.
