# Source handoff and local startup — 12 October 2026

This checkout is still a source-review candidate. No GitHub publication,
real-provider activation or independent-computer acceptance is implied.

## Corrections

- The source allowlist includes the automatic daily-history guide and this handoff guide, alongside the worker, UI controls and regression cases. README links resolve to shipped files.
- The builder validates every local inline/reference Markdown link before creating an archive. A missing allowlisted guide aborts the build without leaving a misleading ZIP.
- `npm run dev` binds explicitly to 127.0.0.1. `npm start` uses the existing contained export server through its new command-line entrypoint; generic file serving is removed.
- Dashboard-only startup reads the export without creating a trading database or starting research/provider workers. Stop with Ctrl+C. For both services, use the standard command in [Quickstart](QUICKSTART.md).

From dashboard, `npm start` requires Python 3.11+ on PATH. Activate your preferred
Python environment first. From the repository root you can instead run
`.venv\Scripts\python.exe -m gekko2.local_dashboard --directory dashboard/out`.
These commands require a completed export. Host checks, hidden-path rejection,
no directory listings and resolved-path containment stay in the shared server.

## Release gate

The public braces advisory still lists no patched version on 12 October. Current
registry metadata shows braces 3.0.3 and the latest Next lint plugin still depends
on fast-glob. [The advisory](https://github.com/advisories/GHSA-vfj7-8cjw-p6xm) and
[the prior audit checkpoint](DEPENDENCY_CHECK_20261011.md) explain the unresolved
development chain. No dependency alias, ignored advisory or disabled lint/audit
check was introduced. Dependency versions and the lockfile remain unchanged.

Real accounts, a tester's independent computer, notice/artwork review and
publication approval remain open in [release readiness](RELEASE_READINESS.md).
Use [the completion checklist](COMPLETION_CHECKLIST.md) for current scope.

## Verification and handoff

- 26 focused startup/package checks passed in the checkout.
- A new source copy extracted outside the checkout passed all 414 supported backend cases with mocked providers, disposable databases and external traffic/owner ports blocked. The SDK-free Python test tools were reused from the 10 October environment; this was not a new Python installation or another computer. Both CLI help commands and pip check passed.
- A fresh locked frontend installation from the offline cache passed 62 frontend checks, TypeScript, scoped lint and production export. No checkout node_modules were copied; install scripts were disabled.
- The isolated export served its exact HTML and all 23 referenced page/art/font resources through the contained server on an ephemeral loopback port. Untrusted hosts, hidden/parent paths and directory listings were rejected; the temporary server stopped and no trading database was created.
- The extracted candidate reconstructed the source archive with identical members and content. The final handoff retains those verified product/test/dependency bytes and adds these current documentation results. Source hashes, local links and privacy exclusions are checked again before handoff.

Artifact for this earlier startup/handoff checkpoint: `gekko2-source-review-20261012-handoff-final.zip`. Its
checksum and detailed evidence stay beside the review ZIP in the checkout's dist
folder. Previous review ZIPs remain immutable. No GitHub publication, owner
workspace activation, model/provider account use or PC shutdown was performed.

Rendered acceptance of the latest rotary-button and daily-update controls was
completed in the later [fictional fixture check](ROTARY_DAILY_ACCEPTANCE_20261012.md).
The 11 October audit is retained as dated evidence;
the registry/advisory check above is not a newly run npm audit.
