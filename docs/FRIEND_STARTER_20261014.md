# Private friend-test starter

The prebuilt private test ZIP contains the current allowlisted source, public-only
dashboard export, `Start Gekko 2.cmd`, instructions and per-file hashes. It excludes
credentials, databases, backups, logs, dependency installations and private routes.
Older ZIPs are immutable checkpoints. This is not public-release approval.

## On your friend's Windows laptop

1. Extract the entire new ZIP into a writable local folder.
2. Install Python 3.11 or newer if needed using the
   [official Python setup guide](https://docs.python.org/3/using/windows.html).
3. Double-click **Start Gekko 2.cmd** and keep the terminal open.
4. The stock workspace opens after the dashboard and bridge bind, and the launcher
   pairs the browser automatically. Use your own settings, data and optional keys.

Reloading or reopening the same browser restores pairing for up to 8 hours while
the bridge keeps running. Restoration requires both a protected browser-session
cookie and a browser-origin proof; provider API keys are not stored in either.
Double-clicking the starter again reopens a verified matching workspace instead
of starting another copy. Keep its original terminal open.

Restarting the bridge or choosing **Disconnect** ends browser-session access. A
fresh start pairs automatically; if its handoff expires or restoration is
unavailable, enter the current temporary terminal key in **Connections**. Never
share that key or browser-session data.

Node.js, npm and a dashboard build are unnecessary for this prebuilt copy. The
launcher checks an existing project Python, the Python launcher and Python on PATH.
It disables automatic runtime installation and legacy dry-run flags only for its
own process, following the documented
[Python launcher settings](https://docs.python.org/3/using/windows.html#configuration).
No system policies, firewall rules, providers or startup tasks are changed.

Missing Python, incomplete extraction and a missing build produce visible guidance.
Service-startup errors keep the window open. The launcher never kills an occupied
port's process or opens an unrelated workspace. Reuse verifies the database and
dashboard fingerprints and the served dashboard before opening it.
If browser opening fails, both services remain usable and show the manual URL.
Starting without the new explicit browser flag retains the existing behavior.

## Original verification (2026-10-14)

- 443 supported backend tests pass, including nine new starter/package cases.
- Actual Windows CMD checks cover missing build/Python, ready Python, no background
  server creation in check mode, and paths containing spaces and an ampersand.
- Automatic browser opening is mocked: both servers must bind and the static
  dashboard must answer before opening. Browser failure and failed bind are covered.
- The preceding prebuilt ZIP was extracted into a fresh SDK-free Python environment
  with Node absent from PATH. Its starter check passed, the copied combined CLI
  started on the normal ports, and all 52 static export files matched their hashes.
  Authenticated workspace access worked, an invalid key returned 401, research and
  daily sync stayed off, and no model/data account or order was configured.
  The disposable process was stopped and its SQLite integrity check passed.
- Prebuilt packaging rejects extra routes, changed frontend sources, environment
  files and unknown/linked export paths before creating an archive. It keeps exact
  manifests and refuses to overwrite an existing ZIP.

These checks are on the same development computer. The friend's actual laptop,
its installed Python and browser experience still need confirmation. No real
browser opening, new visual desktop/mobile pass, real provider call or trade
occurred during this verification. Existing UI tests/build remain their previous
checkpoint; this update changes startup, packaging and instructions only.
