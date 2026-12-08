# Security policy

Current data controls are documented in [privacy](docs/PRIVACY.md) and
[current capabilities](docs/CAPABILITIES.md).
Each agent may use a free or explicitly approved paid OpenRouter model. Provider
keys stay in bridge memory unless the user explicitly remembers a supported
connection with current-user Windows DPAPI encryption. They are never written
as plaintext to SQLite, browser storage or audit events. Preferences and approved lessons
persist locally; external memory/source transmission has a separate consent flag.
News is untrusted evidence and grants no execution or configuration authority.

The site serves a static demo. The trading workspace and HTTP bridge run on
loopback. Keep the bridge on the same computer as the local dashboard.
Report suspected vulnerabilities privately. On GitHub, choose **Security**
then **Report a vulnerability** when private reporting is enabled. Reports
should omit keys, workspace files and personal trade history.

- Loopback-only bind, exact Host/Origin checks and a process-lifetime pairing key.
- Five-second socket inactivity timeout and at most 16 active workers per local HTTP server, with excess connections closed. These controls bound local resource use, not internet exposure.
- Workspace permissions checked on every command; no client-supplied role or tenant override.
- Paper-only authority. Research approval cannot enable live mode or paid fallback.
- Deterministic risk, timestamp validation, replay protection and atomic account writes.
- Database and logs are local/private. Users submit their own OpenRouter key/model separately in each agent's AI panel; keys are never automatically borrowed by another agent. Alpaca chart/history and Finnhub/Alpaca news accounts have separate local connection controls. Remembering is optional and has no plaintext fallback; removal also disables remembered restoration. Advanced environment credentials require separate operating-system management.
- New-startup pairing uses a one-use two-minute ticket. Reload/reopen restoration needs both an HttpOnly session cookie and an origin-specific random proof; server-side hashes are bounded to sixteen entries and eight hours. Neither provider keys nor the runtime bearer are saved in browser storage.
- Stored research is untrusted text rendered by React, never executable instructions.

See docs/THREAT_MODEL.md and docs/RELEASE_READINESS.md for scope and known gates.

## Supported scope

Use the current public beta for the local paper workspace and online lesson.
Update from earlier test ZIPs before reporting a bug. Keep a private backup of
your paper records before changing versions.

For a suspected issue with a locally installed provider, include the provider
name, Gekko version and a description of the affected behavior.

See [privacy](docs/PRIVACY.md) for stored data and explicit provider transmissions.

## Session revocation and dependency evidence

Optional research installations now require patched `python-dotenv==1.2.2`.
Existing installations must update the research extra and restart the bridge;
see [the research dependency checkpoint](docs/DEPENDENCY_CHECK_20261009.md).
Its dated public-metadata result does not certify the product or replace review
of the current dependency lockfile.

Successful Disconnect clears that tab's key, revokes resumable browser sessions
and pending launcher tickets, and removes its origin proof. A failed revocation
keeps the connection visible for retry. Already authenticated tabs holding the
runtime bearer remain connected until separately disconnected or bridge restart.
Restart rotates that bearer and clears session-only provider keys; explicitly
remembered accounts can restore for the same Windows user and database path.
Disconnect does not forget or revoke provider accounts. Use their separate
remove/forget controls, and revoke a compromised key with its provider.

The [11 October audit](docs/DEPENDENCY_CHECK_20261011.md) records seven high entries
from the braces advisory and remains historical evidence. The
[13 October tooling correction](docs/TOOLING_SECURITY_20261013.md) removed that
dependency chain; its fresh complete and runtime audits both recorded zero known
findings. That dated result is not a current security guarantee. Supported ESLint
migration, real-account and independent-computer checks, redistribution review,
private reporting contact and publication approval remain tracked in
[release readiness](docs/RELEASE_READINESS.md).
