import hashlib
import importlib.util
from importlib.metadata import PathDistribution
import json
from pathlib import Path
import posixpath
import re
import tomllib
from urllib.parse import unquote, urlsplit
import zipfile

import pytest


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("bundle", ROOT / "tools/build_public_bundle.py")
bundle = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bundle)


def test_research_install_excludes_vulnerable_dotenv_release():
    from packaging.requirements import Requirement

    config = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert config["project"]["dependencies"] == []
    dependency = next(Requirement(value) for value in config["project"]["optional-dependencies"]["research"]
                      if Requirement(value).name == "python-dotenv")
    assert "1.0.1" not in dependency.specifier
    assert "1.2.2" in dependency.specifier


def test_review_bundle_excludes_private_runtime_and_verifies_manifest(tmp_path):
    archive = tmp_path / "source.zip"
    bundle.build(archive)
    with zipfile.ZipFile(archive) as package:
        names = package.namelist()
        assert package.read("LICENSE") == (ROOT / "LICENSE").read_bytes()
        assert package.read("NOTICE") == (ROOT / "NOTICE").read_bytes()
        assert "gekko2/paper_desk.py" in names
        assert "dashboard/components/cosmos/PaperDesk.tsx" in names
        for name in ("docs/CAPABILITIES.md", "docs/CHART_LAYERS_20261012.md", "docs/COMPLETION_CHECKLIST.md",
                     "docs/RELEASE_READINESS.md", "docs/UPSTREAM_NOTICE_REVIEW_20261012.md", "docs/UPSTREAM_NOTICE_SOURCES.json", "docs/DAILY_HISTORY_SYNC_20261012.md", "docs/SOURCE_HANDOFF_20261012.md", "docs/DEPENDENCY_CHECK_20261011.md",
                     "docs/DEPENDENCY_STATUS_20261011.json"):
            assert name in names
        upstream = json.loads(package.read("docs/UPSTREAM_NOTICE_SOURCES.json"))
        for record in upstream["records"]:
            for notice in record["notices"]:
                assert hashlib.sha256(package.read(notice["file"])).hexdigest() == notice["sha256"]
                if not notice["url"].startswith("https://raw.githubusercontent.com/"):
                    assert (record["ecosystem"], record["package"], record["version"], notice["url"]) == (
                        "npm", "natural-compare", "1.4.0", "https://lauri.rooden.ee/mit-license.txt")
        assert b"](docs/CAPABILITIES.md)" in package.read("README.md")
        assert b"](docs/DAILY_HISTORY_SYNC_20261012.md)" in package.read("README.md")
        assert "gekko2/local_history_sync.py" in names
        assert "tests/test_gekko2_local_history_sync.py" in names
        assert "dashboard/tests/market-chart.test.cjs" in names
        assert b"](CAPABILITIES.md)" in package.read("docs/QUICKSTART.md")
        historical = json.loads(package.read("docs/DEPENDENCY_STATUS_20261011.json"))
        assert historical["publishedAudit"]["sha256"] == hashlib.sha256(package.read("docs/DEPENDENCY_AUDIT_20261011.json")).hexdigest()
        assert historical["audits"]["complete"]["vulnerabilities"]["high"] == 7
        status = json.loads(package.read("docs/DEPENDENCY_STATUS_20261013.json"))
        audit_bytes = package.read("docs/DEPENDENCY_AUDIT.json")
        assert status["publishedAudit"]["sha256"] == hashlib.sha256(audit_bytes).hexdigest()
        assert status["audits"]["complete"]["vulnerabilities"] == json.loads(audit_bytes)["metadata"]["vulnerabilities"]
        # The audit describes the dated October lockfile.
        assert status["lockfileSha256"] == "ccbad428d32ae84cddfc32635708d5646850bb4a483a2b7954952b7d8c6bf8fd"
        assert status["audits"]["runtime"]["vulnerabilities"] == status["runtimeMetadata"]["vulnerabilities"]
        assert status["audits"]["complete"]["exitCode"] == 0
        assert status["audits"]["complete"]["vulnerabilities"]["total"] == 0
        assert status["runtimeAudit"]["sha256"] == hashlib.sha256(package.read("docs/DEPENDENCY_RUNTIME_AUDIT_20261013.json")).hexdigest()
        assert status["checks"]["lintPolicySha256"] == hashlib.sha256(package.read("dashboard/tests/lint-policy.json")).hexdigest()
        assert len(json.loads(package.read("dashboard/tests/lint-policy.json"))) == 62
        assert "dashboard/tailwind.config.js" not in names
        vendor = json.loads(package.read("dashboard/vendor/next-lint/SOURCE.json"))
        assert package.read("dashboard/vendor/next-lint/LICENSE.txt") == package.read("docs/upstream-notices/nextjs-LICENSE.txt")
        for name, upstream_hash in vendor["upstreamFileHashes"].items():
            expected = vendor["modifications"].get(name, {}).get("adaptedSha256", upstream_hash)
            assert hashlib.sha256(package.read("dashboard/vendor/next-lint/" + name)).hexdigest() == expected
        for path in ("dashboard/app/orbital.css", "dashboard/components/cosmos/orbital-panels.css",
                     "dashboard/components/cosmos/OrbitalOverview.tsx", "dashboard/components/cosmos/orbitalState.ts",
                     "dashboard/tests/orbital.test.cjs", "dashboard/components/cosmos/OrbitControls.tsx",
                     "dashboard/components/cosmos/StrategySettings.tsx", "dashboard/components/cosmos/orbit-instruments.css",
                     "dashboard/tests/orbit-controls.test.cjs"):
            assert path in names
        assert b'"@/components/cosmos/orbit-instruments.css"' in package.read("dashboard/app/page.tsx")
        # Both the GPU renderer and CSS fallback must work from the standalone archive.
        for path in ("dashboard/app/orbital.css", "dashboard/app/astra.css",
                     "dashboard/components/cosmos/ThreeUniverse.tsx"):
            artwork = re.findall(r"/art/([\w.-]+)", package.read(path).decode())
            assert artwork
            for name in artwork:
                content = package.read("dashboard/public/art/" + name)
                assert content[:4] == b"RIFF" and content[8:12] == b"WEBP"
        assert "dashboard/app/strategies/page.tsx" not in names
        assert not any(name.startswith(("agents/", "deploy/", "cloudflare/", "workspace-data/", "logs/", ".venv/", ".git/")) for name in names)
        assert not any(Path(name).name.startswith(".env") for name in names)
        assert not any(name.endswith((".sqlite3", ".db", ".log", ".png", ".jpg")) for name in names)
        manifest = json.loads(package.read("SOURCE_MANIFEST.json"))
        assert set(manifest) == set(names) - {"SOURCE_MANIFEST.json"}
        for name, checksum in manifest.items():
            assert hashlib.sha256(package.read(name)).hexdigest() == checksum
        for name in names:
            if not name.endswith(".md"):
                continue
            markdown = package.read(name).decode()
            links = re.findall(r"\[[^\]]*\]\(\s*(?:<([^>]+)>|([^\s)]+))", markdown)
            links += re.findall(r"^\s{0,3}\[[^\]]+\]:\s*(?:<([^>]+)>|(\S+))", markdown, re.MULTILINE)
            for angle_path, plain_path in links:
                target = urlsplit(angle_path or plain_path)
                if target.scheme or target.netloc or not target.path or target.path.startswith("/"):
                    continue
                destination = posixpath.normpath(posixpath.join(posixpath.dirname(name), unquote(target.path)))
                assert destination in names, f"{name} links to unshipped file {destination}"
        assert b"fonts.googleapis.com" not in package.read("dashboard/app/globals.css")
        sources = json.loads(package.read("dashboard/public/fonts/SOURCE.json"))
        for font in sources["files"]:
            content = package.read("dashboard/public/fonts/" + font["file"])
            assert hashlib.sha256(content).hexdigest() == font["sha256"]
            if font["file"].endswith(".ttf"):
                assert content[:4] in (b"\x00\x01\x00\x00", b"OTTO")
            else:
                assert b"SIL OPEN FONT LICENSE" in content
        assert b"AuthGate" not in package.read("dashboard/app/layout.tsx")
        assert b"Gekko 2 public beta" in package.read("RELEASE_STATUS.md")
    with pytest.raises(FileExistsError):
        bundle.build(archive)


def test_review_bundle_requires_license_before_creating_archive(tmp_path):
    source = tmp_path / "source"
    for name, data in bundle.collect().items():
        if name != "LICENSE":
            path = source / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
    archive = tmp_path / "unlicensed.zip"
    with pytest.raises(FileNotFoundError, match="LICENSE"):
        bundle.build(archive, root=source)
    assert not archive.exists()


def test_dependency_notices_preserve_text_and_report_missing_packages(tmp_path):
    collector_spec = importlib.util.spec_from_file_location("notices", ROOT / "tools/collect_dependency_notices.py")
    collector = importlib.util.module_from_spec(collector_spec)
    collector_spec.loader.exec_module(collector)
    dashboard = tmp_path / "dashboard"
    package = dashboard / "node_modules/example"
    package.mkdir(parents=True)
    (package / "LICENSE").write_text("Original copyright\nPermission text\n", encoding="utf-8")
    (package / "NOTICE").write_text("Required attribution\n", encoding="utf-8")
    lock = {"packages": {"": {}, "node_modules/example": {"version": "1.0", "license": "MIT"},
                         "node_modules/missing": {"version": "2.0", "optional": True}}}
    (dashboard / "package-lock.json").write_text(json.dumps(lock), encoding="utf-8")
    inventory, text = collector.collect(tmp_path)
    first, missing = inventory["dependencies"]
    assert first["installed"] and len(first["notices"]) == 2
    assert (package / "LICENSE").read_bytes().decode("utf-8") in text
    assert (package / "NOTICE").read_bytes().decode("utf-8") in text
    assert not missing["installed"] and missing["notices"] == []
    lock["packages"]["../../escape"] = {"version": "1"}
    (dashboard / "package-lock.json").write_text(json.dumps(lock), encoding="utf-8")
    with pytest.raises(ValueError, match="Unsafe dependency path"):
        collector.collect(tmp_path)


def test_notice_regeneration_keeps_upstream_chart_attribution(tmp_path):
    collector_spec = importlib.util.spec_from_file_location("notices", ROOT / "tools/collect_dependency_notices.py")
    collector = importlib.util.module_from_spec(collector_spec)
    collector_spec.loader.exec_module(collector)
    dashboard = tmp_path / "dashboard"
    dashboard.mkdir()
    lock = {"packages": {"": {}, "node_modules/lightweight-charts": {"version": "4.2.3", "license": "Apache-2.0"}}}
    (dashboard / "package-lock.json").write_text(json.dumps(lock), encoding="utf-8")
    _, notices = collector.collect(tmp_path)
    assert "TradingView Lightweight Charts™" in notices
    assert "Copyright (с) 2024 TradingView, Inc. https://www.tradingview.com/" in notices
    assert "/v4.2.3/NOTICE" in notices
    lock["packages"]["node_modules/lightweight-charts"]["version"] = "5.0.0"
    (dashboard / "package-lock.json").write_text(json.dumps(lock), encoding="utf-8")
    with pytest.raises(ValueError, match="versioned Lightweight Charts NOTICE"):
        collector.collect(tmp_path)


def _notice_collector():
    collector_spec = importlib.util.spec_from_file_location("notices", ROOT / "tools/collect_dependency_notices.py")
    collector = importlib.util.module_from_spec(collector_spec)
    collector_spec.loader.exec_module(collector)
    return collector


@pytest.mark.parametrize("name,version", [("esrecurse", "4.3.0"), ("imurmurhash", "0.1.4")])
def test_reviewed_readme_notice_requires_exact_package_version_and_bytes(tmp_path, monkeypatch, name, version):
    collector = _notice_collector()
    assert (name, version) in collector.README_NOTICES
    dashboard = tmp_path / "dashboard"
    package = dashboard / "node_modules" / name
    package.mkdir(parents=True)
    original = b"README\nCopyright holder\nComplete original license and disclaimer\n"
    (package / "README.md").write_bytes(original)
    checksum = hashlib.sha256(original).hexdigest()
    monkeypatch.setattr(collector, "README_NOTICES", {(name, version): checksum})
    lock = {"packages": {"node_modules/" + name: {"version": version}}}
    (dashboard / "package-lock.json").write_text(json.dumps(lock), encoding="utf-8")
    inventory, notices = collector.collect(tmp_path)
    assert original.decode() in notices
    assert inventory["dependencies"][0]["notices"] == [{"file": "README.md", "sha256": checksum, "source": "reviewed_readme"}]
    lock["packages"]["node_modules/" + name]["version"] = "99.0.0"
    (dashboard / "package-lock.json").write_text(json.dumps(lock), encoding="utf-8")
    inventory, notices = collector.collect(tmp_path)
    assert inventory["dependencies"][0]["notices"] == []
    assert original.decode() not in notices
    lock["packages"]["node_modules/" + name]["version"] = version
    (dashboard / "package-lock.json").write_text(json.dumps(lock), encoding="utf-8")
    (package / "README.md").write_text("MIT badge only", encoding="utf-8")
    with pytest.raises(ValueError, match="changed README notice"):
        collector.collect(tmp_path)


def _distribution(base, name, version, requires=(), notices=None, declared=()):
    directory = base / (name + "-" + version + ".dist-info")
    directory.mkdir()
    metadata = ["Metadata-Version: 2.4", "Name: " + name, "Version: " + version, "License-Expression: MIT"]
    metadata += ["Requires-Dist: " + value for value in requires]
    metadata += ["License-File: " + value for value in declared]
    (directory / "METADATA").write_text("\n".join(metadata) + "\n", encoding="utf-8")
    records = []
    for relative, text in (notices or {}).items():
        path = directory / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))
        records.append(directory.name + "/" + relative + ",,\n")
    (directory / "RECORD").write_text("".join(records), encoding="utf-8")
    return PathDistribution(directory)


def test_python_research_inventory_follows_extras_markers_and_cycles_preserving_vendor_notices(tmp_path):
    collector = _notice_collector()
    (tmp_path / "pyproject.toml").write_text('[project.optional-dependencies]\nresearch = ["research-root==1.0", "extra-root==1.0"]\n', encoding="utf-8")
    distributions = {
        "research-root": _distribution(tmp_path, "research-root", "1.0", ["child>=2.0", "excluded; python_version < '3.0'"], {"LICENSE": "Root original license\n"}, ["LICENSE", "MISSING-NOTICE.txt"]),
        "extra-root": _distribution(tmp_path, "extra-root", "1.0", ["child[useful]>=2.0"]),
        "child": _distribution(tmp_path, "child", "2.0", ["leaf>=3.0; extra == 'useful'"]),
        "leaf": _distribution(tmp_path, "leaf", "3.0", ["research-root>=1.0"], {"licenses/LICENSES/BSD-3-Clause.txt": "BSD original text\n", "licenses/vendor/odd-name.txt": "Vendor required notice\n"}, ["LICENSES/BSD-3-Clause.txt", "vendor/odd-name.txt"]),
    }
    inventory, text = collector.collect_python_research(tmp_path, distributions.__getitem__)
    by_name = {item["package"]: item for item in inventory["dependencies"]}
    assert set(by_name) == set(distributions)
    assert by_name["child"]["selected_extras"] == ["useful"]
    assert by_name["child"]["license"] == "MIT" and by_name["child"]["notices"] == []
    assert by_name["research-root"]["declared_license_files"] == ["LICENSE", "MISSING-NOTICE.txt"]
    assert by_name["research-root"]["missing_declared_license_files"] == ["MISSING-NOTICE.txt"]
    assert by_name["leaf"]["missing_declared_license_files"] == []
    assert len(by_name["leaf"]["notices"]) == 2
    assert "Root original license\n" in text and "Vendor required notice\n" in text
    assert by_name["leaf"]["notices"][1]["sha256"] == hashlib.sha256(b"Vendor required notice\n").hexdigest()
    assert "not a lockfile" in inventory["scope"]
    assert str(tmp_path) not in json.dumps(inventory) + text


def test_python_research_inventory_preserves_reviewed_vendor_encoding_and_original_hash(tmp_path):
    collector = _notice_collector()
    (tmp_path / "pyproject.toml").write_text('[project.optional-dependencies]\nresearch = ["pypdfium2==5.14.0"]\n', encoding="utf-8")
    filename = "licenses/data/windows_x64/BUILD_LICENSES/freetype.txt"
    distribution = _distribution(tmp_path, "pypdfium2", "5.14.0", notices={filename: "Original copyright"})
    original = "Original copyright © FreeType\n".encode("latin-1")
    (tmp_path / "pypdfium2-5.14.0.dist-info" / filename).write_bytes(original)
    inventory, text = collector.collect_python_research(tmp_path, lambda name: distribution)
    notice = inventory["dependencies"][0]["notices"][0]
    assert notice["encoding"] == "latin-1"
    assert notice["sha256"] == hashlib.sha256(original).hexdigest()
    assert "Original copyright © FreeType\n" in text


@pytest.mark.parametrize("version,notice,expected", [
    ("2.0", "research-root-2.0.dist-info/LICENSE", "does not satisfy"),
    ("1.0", "research-root-1.0.dist-info/licenses/../../private/LICENSE", "Unsafe Python notice path"),
    ("1.0", "research-root-1.0.dist-info/licenses/missing.txt", "Missing declared Python notice file"),
])
def test_python_research_inventory_rejects_mismatched_or_unsafe_installation(tmp_path, version, notice, expected):
    collector = _notice_collector()
    (tmp_path / "pyproject.toml").write_text('[project.optional-dependencies]\nresearch = ["research-root==1.0"]\n', encoding="utf-8")
    distribution = _distribution(tmp_path, "research-root", version)
    (tmp_path / ("research-root-" + version + ".dist-info") / "RECORD").write_text(notice + ",,\n", encoding="utf-8")
    with pytest.raises(ValueError, match=expected):
        collector.collect_python_research(tmp_path, lambda name: distribution)


def test_notice_cli_preserves_lf_and_crlf_source_text_in_both_written_notice_files(tmp_path):
    import os
    import subprocess
    import sys

    tools = tmp_path / "tools"
    tools.mkdir()
    copied_cli = tools / "collect_dependency_notices.py"
    copied_cli.write_bytes((ROOT / "tools/collect_dependency_notices.py").read_bytes())
    (tmp_path / "docs").mkdir()
    package = tmp_path / "dashboard/node_modules/notice-fixture"
    package.mkdir(parents=True)
    sources = {"LICENSE": b"Fixture original license LF\nCopyright holder\n", "NOTICE": b"Fixture original notice CRLF\r\nRequired attribution\r\n"}
    for name, data in sources.items():
        (package / name).write_bytes(data)
    lock = {"packages": {"node_modules/notice-fixture": {"version": "1.0", "license": "MIT"}}}
    (tmp_path / "dashboard/package-lock.json").write_text(json.dumps(lock), encoding="utf-8")
    installed = tmp_path / "installed"
    installed.mkdir()
    _distribution(installed, "noticefixture", "1.0", notices={name: data.decode("utf-8") for name, data in sources.items()})
    (tmp_path / "pyproject.toml").write_text('[project.optional-dependencies]\nresearch = ["noticefixture==1.0"]\n', encoding="utf-8")
    result = subprocess.run([sys.executable, str(copied_cli), "--python-research"], cwd=tmp_path,
                            env={**os.environ, "PYTHONPATH": str(installed)}, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    for filename in ("THIRD_PARTY_NOTICES.txt", "PYTHON_RESEARCH_NOTICES.txt"):
        combined = (tmp_path / "docs" / filename).read_bytes()
        assert all(data in combined for data in sources.values()), filename
        assert b"\r\r\n" not in combined, filename


def test_review_bundle_refuses_unshipped_setup_links_before_creating_archive(tmp_path):
    source = tmp_path / "source"
    for name, data in bundle.collect().items():
        path = source / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    guide = source / "docs/QUICKSTART.md"
    with guide.open("a", encoding="utf-8") as stream:
        stream.write("\n[Missing setup](future-setup.md)\n[Missing reference][future]\n[future]: future-reference.md\n")
    archive = tmp_path / "incomplete.zip"
    with pytest.raises(ValueError, match="Unshipped local Markdown link"):
        bundle.build(archive, root=source)
    assert not archive.exists()


def _upstream_fixture(root, ecosystem="npm"):
    path = root / "docs/upstream-notices/original.txt"
    path.parent.mkdir(parents=True)
    original = b"Original copyright and complete terms\r\n"
    path.write_bytes(original)
    record = {"ecosystem": ecosystem, "package": "notice-example", "version": "1.0",
              "metadata_url": "https://registry.example/notice-example/1.0",
              "revision": "a" * 40,
              "notices": [{"file": path.relative_to(root).as_posix(),
                           "sha256": hashlib.sha256(original).hexdigest(),
                           "url": "https://raw.githubusercontent.com/example/project/" + "a" * 40 + "/LICENSE"}]}
    manifest = root / "docs/UPSTREAM_NOTICE_SOURCES.json"
    manifest.write_text(json.dumps({"records": [record]}), encoding="utf-8")
    return path, original, record, manifest


@pytest.mark.parametrize("ecosystem", ["npm", "pypi"])
def test_upstream_notices_require_exact_versions_and_do_not_replace_installed_texts(tmp_path, ecosystem):
    collector = _notice_collector()
    path, original, record, manifest = _upstream_fixture(tmp_path, ecosystem)
    if ecosystem == "npm":
        directory = tmp_path / "dashboard/node_modules/notice-example"
        directory.mkdir(parents=True)
        lockfile = tmp_path / "dashboard/package-lock.json"
        lock = {"packages": {"node_modules/notice-example": {"version": "1.0", "license": "MIT"}}}
        lockfile.write_text(json.dumps(lock), encoding="utf-8")
        def collect():
            return collector.collect(tmp_path)
        def version(value):
            lock["packages"]["node_modules/notice-example"]["version"] = value
            lockfile.write_text(json.dumps(lock), encoding="utf-8")
        def local_notice():
            (directory / "LICENSE").write_bytes(b"Installed original terms\n")
    else:
        config = tmp_path / "pyproject.toml"
        config.write_text('[project.optional-dependencies]\nresearch = ["notice-example"]\n')
        distribution = _distribution(tmp_path, "notice-example", "1.0", declared=["LICENSE"])
        def collect():
            return collector.collect_python_research(tmp_path, lambda name: distribution)
        def version(value):
            metadata = tmp_path / "notice-example-1.0.dist-info/METADATA"
            metadata.write_text("Metadata-Version: 2.4\nName: notice-example\nVersion: " + value + "\nLicense-Expression: MIT\nLicense-File: LICENSE\n")
        def local_notice():
            directory = tmp_path / "notice-example-1.0.dist-info"
            (directory / "LICENSE").write_bytes(b"Installed original terms\n")
            (directory / "RECORD").write_text(directory.name + "/LICENSE,,\n")

    inventory, text = collect()
    notice = inventory["dependencies"][0]["notices"][0]
    assert notice["source"] == "reviewed_upstream" and notice["sha256"] == hashlib.sha256(original).hexdigest()
    assert original.decode() in text
    if ecosystem == "pypi":
        assert inventory["dependencies"][0]["missing_declared_license_files"] == ["LICENSE"]
    version("2.0")
    inventory, text = collect()
    assert inventory["dependencies"][0]["notices"] == [] and original.decode() not in text
    version("1.0")
    local_notice()
    inventory, text = collect()
    assert inventory["dependencies"][0]["notices"][0].get("source") != "reviewed_upstream"
    assert "Installed original terms\n" in text and original.decode() not in text


@pytest.mark.parametrize("failure", ["hash", "escape", "symlink", "manifest-escape", "duplicate"])
def test_upstream_notice_tampering_and_unsafe_paths_stop_collection(tmp_path, monkeypatch, failure):
    collector = _notice_collector()
    path, original, record, manifest = _upstream_fixture(tmp_path)
    records = [record]
    if failure == "hash":
        path.write_bytes(b"Replacement license")
    elif failure == "escape":
        record["notices"][0]["file"] = "../private/LICENSE"
    elif failure == "symlink":
        original_check = Path.is_symlink
        monkeypatch.setattr(Path, "is_symlink", lambda current: current == path or original_check(current))
    elif failure == "manifest-escape":
        original_resolve = Path.resolve
        monkeypatch.setattr(Path, "resolve", lambda current, *args, **kwargs:
                            tmp_path.parent / "outside-manifest.json" if current == manifest
                            else original_resolve(current, *args, **kwargs))
    else:
        records.append(record)
    manifest.write_text(json.dumps({"records": records}), encoding="utf-8")
    with pytest.raises(ValueError, match="upstream notice"):
        collector._upstream_notices(tmp_path)


def test_review_bundle_rejects_unreviewed_vendored_lint_changes(tmp_path):
    source = tmp_path / "source"
    for name, data in bundle.collect().items():
        path = source / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    rule = source / "dashboard/vendor/next-lint/dist/rules/no-sync-scripts.js"
    rule.write_bytes(rule.read_bytes() + b"// unreviewed change\n")
    archive = tmp_path / "changed.zip"
    with pytest.raises(ValueError, match="Changed vendored lint source"):
        bundle.build(archive, root=source)
    assert not archive.exists()
