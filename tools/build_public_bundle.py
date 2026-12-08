"""Build an allowlisted source-review bundle; this never publishes a repository."""
from __future__ import annotations

import argparse
import hashlib
import json
import posixpath
import re
from urllib.parse import unquote, urlsplit
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
HOSTING_FILES = (".gitattributes", "AGENTS.md", "firebase.json", "wrangler.json", "tools/build_hosted_demo.py",
                 "docs/HOSTING.md", "RELEASE_STATUS.md")
FILES = ('START HERE.txt', 'docs/PRIVATE_BETA_INVITE.md', 'docs/PRIVATE_BETA_TEST.md', 'docs/PRIVATE_BETA_FEEDBACK.md', 'docs/FIRST_RUN_REVIEW_20261019.md', 'docs/ESLINT_COMPATIBILITY_20261019.json', 'docs/upstream-notices/definitelytyped-json5-LICENSE.txt', 'docs/upstream-notices/definitelytyped-json5-definition.txt', "docs/REOPEN_HISTORY_FIT_20261018.md", "docs/USABILITY_REPAIR_20261017.md", "docs/FRIEND_STARTER_20261014.md", "Start Gekko 2.cmd", "tools/build_friend_bundle.py", "docs/LAYOUT_SEPARATION_20261014.md", "docs/ANALYSIS_WORKSPACE_20261014.md", "docs/PAPER_ACCEPTANCE_20261013.md", "docs/RELEASE_FOLLOWUP_20261013.md", "docs/ESLINT_COMPATIBILITY_20261013.json", "docs/upstream-notices/natural-compare-LICENSE.txt", "docs/upstream-notices/natural-compare-README.txt", "docs/TOOLING_SECURITY_20261013.md", "docs/DEPENDENCY_STATUS_20261013.json", "docs/DEPENDENCY_RUNTIME_AUDIT_20261013.json", "docs/DEPENDENCY_AUDIT_20261011.json", "dashboard/tests/lint-policy.json", "dashboard/vendor/next-lint/README.md", "dashboard/vendor/next-lint/SOURCE.json", "dashboard/vendor/next-lint/UPSTREAM_PACKAGE.json", "dashboard/vendor/next-lint/LICENSE.txt", "docs/UPSTREAM_NOTICE_REVIEW_20261013.md", "docs/upstream-notices/fancy-canvas-LICENSE.txt",
         "docs/upstream-notices/keyv-LICENSE.txt", "docs/upstream-notices/random-user-agent-LICENSE.txt",
         "docs/CHART_CONNECTION_20261013.md", "docs/ROTARY_DAILY_ACCEPTANCE_20261012.md", "docs/UPSTREAM_NOTICE_SOURCES.json", "docs/UPSTREAM_NOTICE_REVIEW_20261012.md",
         "docs/upstream-notices/firebase-js-sdk-LICENSE.txt", "docs/upstream-notices/nextjs-LICENSE.txt",
         "docs/upstream-notices/unrs-resolver-LICENSE.txt", "docs/upstream-notices/undici-LICENSE.txt",
         "docs/upstream-notices/openbb-LICENSE.txt", "tools/collect_dependency_notices.py", ".github/workflows/ci.yml", "tests/__init__.py", "pyproject.toml", ".gitignore", "SECURITY.md", "CONTRIBUTING.md", "LICENSE", "NOTICE", "docs/CAPABILITIES.md", "docs/DAILY_HISTORY_SYNC_20261012.md", "docs/SOURCE_HANDOFF_20261012.md", "docs/CHART_LAYERS_20261012.md", "docs/DEPENDENCY_CHECK_20261011.md", "docs/DEPENDENCY_STATUS_20261011.json", "docs/TRADING_SETTINGS_20261010.md", "docs/RESILIENCE_CHECK_20261009.md", "docs/RECOVERY_CHECK_20261009.md", "docs/DEPENDENCY_CHECK_20261009.md", "docs/PYTHON_RESEARCH_AUDIT_20261009.json", "docs/PYTHON_RESEARCH_FRESH_AUDIT_20261009.json", "docs/CONTRIBUTOR_CHECK_20261009.md", "docs/COMPLETION_CHECKLIST.md",
         "docs/QUICKSTART.md", "docs/RELEASE_CHECK_20261009.md", "docs/PRIVACY.md", "docs/SMART_AGENTS_20261007.md", "docs/PER_AGENT_AI_20261007.md", "docs/CUSTOM_WORKSPACE_20261006.md", "docs/LOCAL_STARTUP_20261006.md", "docs/WEAKNESS_REMEDIATION.md", "docs/SECURITY_REVIEW_20261004.md", "docs/RELEASE_ACCEPTANCE.md", "docs/OPERATIONAL_ACCEPTANCE_20261006.md", "docs/PAPER_DESK.md", "docs/PAPER_RESEARCH.md", "docs/THREAT_MODEL.md",
         "docs/RELEASE_READINESS.md", "docs/FUNCTION_AUDIT.md", "docs/BACKUP_RECOVERY.md", "docs/PUBLIC_ASSETS.md",
         "docs/DEPENDENCY_AUDIT.json", "docs/DEPENDENCY_LICENSES.json", "docs/THIRD_PARTY_NOTICES.txt", "docs/PYTHON_RESEARCH_LICENSES.json", "docs/PYTHON_RESEARCH_NOTICES.txt",
         "dashboard/app/page.tsx", "dashboard/app/globals.css", "dashboard/app/cosmos.css", "dashboard/app/astra.css", "dashboard/app/orbital.css",
         "dashboard/package.json", "dashboard/package-lock.json", "dashboard/eslint.config.mjs", "dashboard/next.config.js",
         "dashboard/postcss.config.js", "dashboard/tsconfig.json", "dashboard/next-env.d.ts")


def collect(root=ROOT):
    result = {name: (root / name).read_bytes() for name in FILES}
    result.update({name: (root / name).read_bytes() for name in HOSTING_FILES})
    # Licensed lint adaptation: ship exactly the reviewed files, never node_modules.
    provenance = json.loads(result["dashboard/vendor/next-lint/SOURCE.json"])
    vendor = root / "dashboard/vendor/next-lint"
    for name, original_hash in provenance["upstreamFileHashes"].items():
        path = vendor / name
        if not name.startswith("dist/") or ".." in Path(name).parts or path.is_symlink() or not path.resolve().is_relative_to(vendor.resolve()):
            raise ValueError("Unsafe vendored lint path")
        data = path.read_bytes()
        expected = provenance["modifications"].get(name, {}).get("adaptedSha256", original_hash)
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError("Changed vendored lint source: " + name)
        result["dashboard/vendor/next-lint/" + name] = data
    for folder, glob in (("gekko2", "**/*.py"), ("tests", "test_gekko2*.py"),
                         ("dashboard/components/cosmos", "*.tsx"), ("dashboard/components/cosmos", "*.ts"),
                         ("dashboard/components/cosmos", "*.css"),
                         ("dashboard/tests", "*.cjs")):
        for path in (root / folder).glob(glob):
            if path.is_symlink() or "__pycache__" in path.parts:
                continue
            result[path.relative_to(root).as_posix()] = path.read_bytes()
    for name in ("astra-constellations-v2.webp", "astra-sky-v2.webp", "astra-sky-light-v1.webp", "orbital-constellations.webp", "orbital-sky-dark.webp", "orbital-sky-light.webp", "orbital-singularity.webp"):
        path = root / "dashboard/public/art" / name
        result[path.relative_to(root).as_posix()] = path.read_bytes()
    for name in ("instrument-sans.ttf", "instrument-sans-italic.ttf", "instrument-serif.ttf", "instrument-serif-italic.ttf", "InstrumentSans-OFL.txt", "InstrumentSerif-OFL.txt", "SOURCE.json"):
        path = root / "dashboard/public/fonts" / name
        result[path.relative_to(root).as_posix()] = path.read_bytes()
    quickstart = (root / "docs/QUICKSTART.md").read_text(encoding="utf-8")
    for name in FILES:
        if name.startswith("docs/") and name.endswith(".md"):
            quickstart = quickstart.replace(f"]({Path(name).name})", f"]({name})")
    result["README.md"] = quickstart.replace("](../SECURITY.md)", "](SECURITY.md)").encode()
    # The inherited authenticated routes are intentionally not in the public bundle.
    result["dashboard/app/layout.tsx"] = b'import "./globals.css"; export const metadata={title:"Gekko 2",description:"Your customizable paper research workspace"}; export default function RootLayout({children}:{children:React.ReactNode}){return <html lang="en"><body>{children}</body></html>;}\n'
    result["pytest.ini"] = b"[pytest]\ntestpaths = tests\nasyncio_default_fixture_loop_scope = function\n"
    result["tools/build_public_bundle.py"] = Path(__file__).read_bytes()
    for name in result:
        path = Path(name)
        if path.is_absolute() or ".." in path.parts or any(part in (".git", "workspace-data", "secrets", "node_modules", ".venv", "__pycache__") for part in path.parts):
            raise ValueError("Unsafe bundle path")
        if path.name.startswith(".env") or path.suffix in (".sqlite3", ".db", ".log"):
            raise ValueError("Runtime or credential file in bundle")
    # Fail before writing a ZIP when a setup guide points outside the allowlist.
    for name, data in result.items():
        if not name.endswith(".md"):
            continue
        markdown = data.decode("utf-8")
        links = re.findall(r"\[[^\]]*\]\(\s*(?:<([^>]+)>|([^\s)]+))", markdown)
        links += re.findall(r"^\s{0,3}\[[^\]]+\]:\s*(?:<([^>]+)>|(\S+))", markdown, re.MULTILINE)
        for angle, plain in links:
            target = urlsplit(angle or plain)
            if target.scheme or target.netloc or not target.path or target.path.startswith("/"):
                continue
            destination = posixpath.normpath(posixpath.join(posixpath.dirname(name), unquote(target.path)))
            if destination not in result:
                raise ValueError(f"Unshipped local Markdown link: {name} -> {destination}")
    return result


def build(destination, root=ROOT):
    contents = collect(root)
    manifest = {name: hashlib.sha256(data).hexdigest() for name, data in sorted(contents.items())}
    contents["SOURCE_MANIFEST.json"] = json.dumps(manifest, indent=2).encode()
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(destination, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, data in sorted(contents.items()):
            archive.writestr(name, data)
    return len(contents)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(f"Source review bundle: {build(args.output)} files at {args.output}")


if __name__ == "__main__":
    main()
