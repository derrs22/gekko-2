# Your models, memories and research tools

This update applies only to the Gekko 2 copy. Development remains free: provider
tests are mocked and the public OpenBB smoke check uses no key. Users can choose
paid services on their own accounts. Paper trading and separate human approval
remain the first-release scope.

## Give each agent its own AI

Open an agent, choose **AI**, enter that agent's OpenRouter key and model ID, and
choose Free or Paid. Free mode requires a `provider/model:free` ID and routes with
zero-price limits. Paid mode accepts a supported OpenRouter model ID and requires
explicit acknowledgement of provider charges. The model receives no tools or
order authority. A connection does not make a model request.

Save AI as that agent's mind. Chat and research explanations use that agent's
key; none borrows another agent's key. Keys remain in bridge RAM until restart.
Removing a connection also disables environment fallback for that session.
Direct non-OpenRouter model-provider keys are not implemented in this adapter.

Connections > Your team's request limits lets users change the shared defaults
of 40 requests/day and 12/minute, within 1–10,000/day and 1–120/minute. Failures
count; changing limits never resets counted calls. These are request limits,
not a dollar spending cap. Use the provider's billing controls for spending caps.
No automatic retry or paid fallback is added.

## Memory and portfolio personality

Every agent's **Memory & learning** panel exposes a shared goal, horizon and
communication style, plus that agent's own preferences and lessons. They survive
bridge restart in the workspace's audited SQLite database. Each agent recalls
up to six relevant approved notes from a maximum of twenty saved notes.

User-written notes are immediately active. Learning is opt-in. AI can suggest
up to three bounded lessons from the recorded conversation; they remain pending
until the user chooses **Remember lesson**. Only the conversation's own agent,
workspace, question and source record can teach a lesson. News cannot write memory.
For local Python learning, start feedback with `Lesson:` while learning is enabled;
the resulting suggestion follows the same approval step. Manual agents can use
user-written preferences without a model key.

This is retrieval and reviewed feedback, not model-weight retraining or proof of
trading skill. Preferences cannot change risk limits, permissions, strategies or
orders. Forget removes a note from active recall; its earlier audit history remains
in the local database and backups. Never put credentials in questions or notes.

The AI request checkbox names OpenRouter and the selected model, and covers the
question, selected portfolio evidence, recent conversation, profile, approved
memories and retrieved research. The backend requires `contextConsent:true` to
include persistent memory, research sources and recent conversation in an external
payload. Requests without it omit all three, including personalized earlier replies.
Consented conversation must match the current memory/profile version and fresh
source context; legacy, forgotten-context or expired-source replies stay local.
Changing memory or tools invalidates in-flight answers; the UI renews consent when
their versions change. Forget cannot retract information already sent to a provider.

## Give Owl an actual platform

Connections > **Start with your own tools** defaults to OpenBB Nasdaq. This is a
keyless research connection, so users do not need to purchase an API merely to
try Owl. Install its minimal optional packages in the project virtual environment:

```powershell
.venv\Scripts\python.exe -m pip install ".[research]"
```

The optional extra pins OpenBB core 2.0.1, news 2.0.0 and Nasdaq 2.0.0. It does not
install the full OpenBB platform. SDK requests run in an isolated, bounded child
process without global OpenBB settings, inherited API keys or project .env files.
The UI reports not installed if the required packages are absent. Restart the
bridge after installation.

Finnhub and Alpaca research credentials can be added to the same screen. Users
may keep all three connected and explicitly choose one; there is no silent
fallback. Keys are session-only. Users confirm any charges on their own plans.
These research credentials retrieve company news; existing quote and IEX history
feeds have separate setup. They enable no brokerage orders.

Enter a public US stock symbol, consent to sending it to the selected platform,
and choose **Fetch research for Owl**. Recorded titles/excerpts have source links,
publication and retrieval timestamps. Recall expires after six hours. OpenBB
Nasdaq may include general-market stories alongside a company. The app does not
claim to have verified full articles, filings or live prices. This layer does not
replace fresh price evidence or completed daily history.

Owl's online AI chat and explanation are blocked without a ready research source.
Manual/CSV analysis can still inspect user-supplied evidence without an online
account. Research attempts have shared durable 40/day and 12/minute limits, with
provider cooldowns and no automatic retry. Connecting a model alone supplies no
market data.

## Verification limits

Mocked tests cover paid consent, independent connections, persistent reviewed
memory, private context consent, stale answers and research provenance. The
isolated OpenBB public AAPL check returned ten current Nasdaq titles/excerpts
without an API key. No real paid AI key or request was used. User-specific provider
entitlements and model quality still require the user's own explicit testing.

The completed local pass includes 293 supported backend tests and 43 frontend
tests, scoped lint, TypeScript and a successful production export. All five
agent forms expose memory and free/paid AI controls; mobile checks in both
themes found no horizontal overflow. Keyboard focus reaches model-plan and
consent controls. The actual browser OpenBB fetch recorded ten public articles.
The SDK worker uses only fixed vendor endpoints, with redirects disabled; its
Nasdaq host normalization preserves the same bounded news/quote path.

This is same-computer implementation evidence. It does not close independent
installation, real user-key/model acceptance or public-release review gates.

[OpenBB installation](https://docs.openbb.co/odp/python/installation) and
[provider documentation](https://docs.openbb.co/odp/python/faqs/data_providers)
describe the current minimal SDK and keyless sources. Hermes's
[persistent-memory approach](https://github.com/NousResearch/hermes-agent/blob/main/website/docs/user-guide/features/memory.md)
informed the bounded-memory concept; no Hermes source files were copied.
