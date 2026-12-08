# Five agent AI connections

Each agent now has its own optional OpenRouter API key and free or paid model. There is no
shared-key fallback between agents. The interface says **AI**; existing internal
`llm` identifiers remain compatible.

For the current memory, billing and research-tool behavior, see
[Your models, memories and research tools](SMART_AGENTS_20261007.md). The earlier
connection-only verification below is a historical checkpoint.

## Setup

1. Start and pair your local paper workspace.
2. Open Gekko, Hawk, Owl, Beaver or Octopus, then choose **AI**.
3. Enter that agent's key and choose Free or Paid. Free requires an available
   `provider/model:free` model ID and free-plan confirmation. Paid accepts a
   supported OpenRouter model ID and requires acknowledgement of provider charges.
   Select **Connect my key**.
4. Select **Save to paper workspace** to use AI for that agent's research stage.
5. Repeat for any other agents you want to configure. Python and Manual need no
   model key. Connections lists the five individual connection states.

Connecting validates the configuration format without making a model request.
It does not verify the key, model availability or provider entitlement. These
require a separately consented real-provider check. A failed setup clears the
entered secret; refresh the workspace before reconnecting.

The five agents may use different keys and free or paid models. Current support is
OpenRouter only. Different models do not establish independent forecasts or
guarantee correct answers.

## Privacy and authority

Entered model keys stay only in the local bridge's memory until restart. They
are not returned in snapshots or saved in browser storage, audit records or the
workspace database. After a bridge restart, enter the session keys again.
Remove connection affects only that agent and suppresses its environment fallback
for the running session. Rotating or removing an agent's key invalidates only its
AI evidence; selected unavailable AI stages continue to block proposal handoff.

Chat and research explanations use the selected agent's connection. Transmission
consent resets when the agent, model, connection, memory or tool revision changes;
research also requires fresh consent for a different frozen run. Requests share
defaults of 40 per UTC day and 12 per minute; users can change these request
limits in Connections without resetting counted attempts. There is
no automatic retry or paid fallback. AI has no tools, setting or order authority;
paper review and simulation remain separate human actions.

For optional server environment setup, use `GEKKO2_LLM_<AGENT>_KEY`,
`GEKKO2_LLM_<AGENT>_MODEL` and `GEKKO2_LLM_<AGENT>_FREE_PLAN=1`, with an uppercase
agent name. Legacy `GEKKO2_LLM_KEY/MODEL/FREE_PLAN` applies only to Gekko when its
agent-specific environment settings are absent. It is never borrowed by the
other four agents.

For a paid environment connection, set `GEKKO2_LLM_<AGENT>_BILLING_MODE=paid`
and `GEKKO2_LLM_<AGENT>_PAID_PLAN=1` instead of the free confirmation. The browser
setup is usually simpler and keeps entered keys session-only.

## Earlier connection-only verification — 2026-10-07

- 218 supported Gekko 2 Python tests pass. Key/model routing for all five agents,
  independent revocation and in-flight invalidation, authenticated HTTP access,
  secret exclusion and shared quotas/cooldown are checked with mocked providers.
- 39 frontend tests pass, including agent-scoped form submission, clearing secrets
  on success/failure, duplicate guards, connection rotation and recipient consent.
- Scoped frontend lint, TypeScript and the production export pass.
- All five AI forms were inspected in dark and light mode on desktop and at
  390 x 844. Mobile inputs remain within the dialog; the page width is 390 pixels.
  Keyboard focus reaches key, model and confirmation controls. Missing-key
  guidance in chat and research names the selected agent and blocks submission.
- No real AI request or user provider key was used. Real-provider availability,
  entitlement and output checks remain open. Earlier shared-connection archives
  and screenshots describe historical implementations.

See [the quickstart](QUICKSTART.md) for startup and [privacy](PRIVACY.md) for
storage and revocation details. This change does not close other-machine,
redistribution or public-release review gates.
