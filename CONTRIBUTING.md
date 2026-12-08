# Contributing

The maintainer selected Apache License 2.0 for original project code; see LICENSE
and NOTICE. Contributions to the paper trading beta are welcome.
Third-party dependencies and assets retain their own terms. Keep changes
independent of the private source project's deployments
and runtime data. Do not copy third-party art, code or prose without recorded rights.

Start with [current capabilities](docs/CAPABILITIES.md) and
[the completion checklist](docs/COMPLETION_CHECKLIST.md). Dated reports preserve
earlier evidence; they do not override those current scope and release guides.

Use Python 3.11+ and Node.js 24+ with npm, narrow integration contracts and the
existing React components. Follow [local setup](docs/QUICKSTART.md) to run the
workspace. These Windows PowerShell commands work from either the full checkout
or an extracted standalone source-review archive:

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[test]"
.venv\Scripts\python.exe -m pytest (Get-ChildItem tests -Filter 'test_gekko2*.py').FullName -q
cd dashboard
npm ci
npm test
npm run lint
npx --no-install tsc --noEmit
npm run build
cd ..
```

On macOS/Linux use `python3`, `.venv/bin/python` and
`.venv/bin/python -m pytest tests/test_gekko2*.py -q` for the backend commands.
The supported core does not need inherited `requirements.txt`. The optional
research SDK is unnecessary for mocked tests. Stop the dashboard development
server before a production build; both use `.next`.

The [prepared automated checks](.github/workflows/ci.yml) use standard public
Windows/Linux runners and skip private repositories. They require no provider
credentials and include the complete dependency audit. The
[13 October tooling correction](docs/TOOLING_SECURITY_20261013.md) removed the
previous advisory chain and recorded clean complete/runtime audits. Those dated
results are not a current security guarantee. The supported-linter migration
remains open in [release readiness](docs/RELEASE_READINESS.md); do not force
incompatible peers or disable rules. See
[historical contributor evidence](docs/CONTRIBUTOR_CHECK_20261009.md).
The separate optional-research job installs only the research runtime in a fresh
environment, then audits its fully resolved versions with an isolated pinned
`pip-audit` tool. It does not fetch news or call a model, and applies no automatic
dependency fixes or advisory exceptions. See
[the research dependency correction](docs/DEPENDENCY_CHECK_20261009.md).

Run the checks relevant to your change before submitting it. Execution changes
must cover replay, authorization, stale evidence, concurrent risk and recovery.
Use disposable local databases and injected transports; no real credentials or live orders.
Development checks must stay free or mocked. Users may explicitly select paid AI
on their own accounts; tests must preserve billing consent, separate agent keys,
reviewed memory and explicit consent before sending personal context externally.

The accepted cosmic composition, both themes, mobile access, reduced motion and
WebGL fallback are product requirements. Update the relevant shipped guide and
[acceptance cases](docs/RELEASE_ACCEPTANCE.md) when behavior changes. Record actual
checks and remaining limits in [release readiness](docs/RELEASE_READINESS.md) or a
scoped validation note. The [completion checklist](docs/COMPLETION_CHECKLIST.md)
tracks outstanding work. Never mark simulated evidence as deployed readiness.

See [hosting and release steps](docs/HOSTING.md) for the Firebase and Cloudflare
build and deployment commands.
