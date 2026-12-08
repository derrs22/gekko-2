# Research dependency security correction — 2026-10-09

Historical research checkpoint. The research evidence below retains its recorded
date. The [11 October tooling check](DEPENDENCY_CHECK_20261011.md) and
[release readiness](RELEASE_READINESS.md) contain the latest npm audit and current
release gates.

This is a local dependency checkpoint, not public-release approval. The accepted
dashboard, five-agent behavior and paper execution authority are unchanged.

## Fixed optional research dependency

The separate research-package check queried release-specific public PyPI metadata
for all 59 packages in the recorded local optional research closure. The earlier
environment contained `python-dotenv 1.0.1`, affected by GHSA-mf9w-mj56-hr94 /
CVE-2026-28684. The upstream advisory concerns local symlink handling while
rewriting environment files, and identifies version 1.2.2 as patched.
[Upstream advisory](https://github.com/theskumar/python-dotenv/security/advisories/GHSA-mf9w-mj56-hr94).

The optional `research` extra now explicitly requires `python-dotenv==1.2.2`,
which satisfies OpenBB Core's declared `python-dotenv>=1.0.0` requirement. The
project's own virtual environment has been updated. The dependency-free core
remains unchanged: installing the core or test extra does not require OpenBB or
python-dotenv. Gekko 2's supported code does not call the affected `set_key` or
`unset_key` functions; this corrects the installed optional dependency rather
than claiming a demonstrated remote exploit in Gekko.

Existing research users should update from their Gekko 2 project folder:

```powershell
.venv\Scripts\python.exe -m pip install -e ".[research]"
.venv\Scripts\python.exe -m pip check
```

Stop and restart the bridge afterward so it uses the updated installation.
Restart rotates the pairing key and clears session-only API credentials. This
update never contacts a news/trading provider or makes an AI request.

The regenerated license inventory retains 59 distributions, 54 with notice
files and five explicit gaps. Original notice text and hashes for the patched
python-dotenv package replace its former version's evidence.

## Current public-metadata results

| Check | Recorded result |
| --- | --- |
| Optional research release metadata | 59 checked, zero lookup failures, zero affected packages, zero yanked packages after the correction |
| Runtime-only npm audit | Zero known findings; command succeeded |
| Complete npm audit | Seven high development entries; command failed as expected |
| Installed requirements | `pip check` passed |
| Focused packaging/research checks | 47 passed |
| Fresh research-enabled candidate | 319 supported tests passed; SDK import made zero provider requests |
| Fresh resolved research audit | 58 packages, zero known vulnerabilities and zero skips with strict pinned pip-audit |

The [research metadata record](PYTHON_RESEARCH_AUDIT_20261009.json) includes the
exact inventory hash, package versions, source URLs, response hashes and UTC
check time. PyPI documents the [release-specific vulnerability field](https://docs.pypi.org/api/json/#get-a-release).
This result only covers known issues reported by that source for those versions.
It is not code analysis, a transitive lockfile, another-platform result, license
clearance or a security certification. Failed/mismatched metadata lookups were
treated as errors, rather than as clean results. No provider was imported or
contacted by the metadata check.

## Unresolved frontend development advisory

The current [complete audit](DEPENDENCY_AUDIT.json) still contains the braces
GHSA-vfj7-8cjw-p6xm advisory. Both the public registry and
[upstream advisory](https://github.com/advisories/GHSA-vfj7-8cjw-p6xm) were checked:
braces 3.0.3 remains the latest published version, and no patched version is listed.

Tailwind 3.4.19 still depends on the affected glob stack. Tailwind 4 removes its
own path, but the current published Next lint plugin also uses
`fast-glob -> micromatch -> braces`. A styling migration alone would leave the
complete audit affected. Downgrading Next lint, disabling rules or suppressing
the audit was not used as a security fix.

Observed exposure is limited to development tooling: the configured Tailwind
patterns have one shallow extension group, and the lint configuration sets no
`settings.next.rootDir` glob. The exported dashboard is served by Python and does
not load those development parsers for user research requests. These observations
narrow the exercised path; they do not remove the advisory or clear publication.
The complete audit remains a required check in the prepared contribution workflow.

The workflow also has a separate public-only Ubuntu research-audit job. It
installs the optional research runtime into a fresh environment, freezes every
resolved runtime distribution, and checks that version list with isolated pinned
`pip-audit==2.10.1`. The core check remains SDK-free. The auditor uses strict
collection, no dependency resolution on the pinned list, and no fixes or ignored
advisories. This follows the [audit tool's supported usage](https://github.com/pypa/pip-audit).
The prepared GitHub job has not run remotely.
Its installation/freeze/audit sequence was reproduced locally in another fresh
research-only environment. The frozen list contains exactly the same 58 runtime
packages as its resolved dependency closure, with zero missing or extra runtime
packages; only editable Gekko 2 and bootstrap pip/setuptools are excluded. No test
or audit tool was installed in that runtime environment. The exact frozen list
passed the separate strict auditor. This checks the command sequence on Windows,
not actual Ubuntu runner execution.

## Installation and handoff

The 166-file research-security source candidate installed with standard
`.[test,research]` into a fresh Python 3.11.9 environment outside the checkout.
`pip check` passed, the patched dotenv/OpenBB versions were confirmed, and
keyless SDK import/configuration made zero network connections. All 319 supported
tests across 27 files passed with no skips. Tests permitted only disposable
loopback servers and blocked provider traffic and the owner's ports 3002/8766.
All 165 candidate source hashes remained unchanged.

An isolated `pip-audit==2.10.1` checked the fresh 58-package research runtime
closure: zero known vulnerabilities and zero skipped packages, with strict
collection and no automatic fixes or ignored advisories. Public evidence is in
[the fresh audit record](PYTHON_RESEARCH_FRESH_AUDIT_20261009.json). The freshly
resolved dependency versions differ from the existing 59-package environment;
both audited lists are explicit, and neither is represented as a universal lock.
The fresh installation has four missing installed notice texts; the current
environment's separate license inventory still reports five. License review
remains open.

Raw installation, SDK/network-guard, test and audit evidence is saved privately
under `dist/research-security-install-20261009/`. The final source handoff contains
documentation/audit/workflow changes beyond that candidate, with the same tested
product files and research pin. Final package/notice regressions and source hashes
are checked separately. Linux workflow execution, another computer and real
provider operation are not established by this Windows run.

The local workspace was restarted with the patched dependency. The former
pairing key was rejected; pairing with the new temporary key restored the same
personal workspace/configuration and its saved OpenBB platform selection. Paper
limits remain unset until the owner chooses them. No provider/model call or paper
order was made. The accepted dashboard files and original project are unchanged.

User-owned provider/model acceptance, another computer, redistribution review,
private security reporting contact and repository publication inputs remain open.
The owner cancelled shutdown; leave the local workspace and PC running.

Final source-review handoff: `gekko2-source-review-20261009-research-security-final.zip`.
The final 13 package/notice regressions passed. Complete artifact hashes, current
source/candidate identity and package-local links are verified outside the archive.
Older review snapshots remain unchanged; nothing is published or deployed.
