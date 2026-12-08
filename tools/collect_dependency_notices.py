"""Preserve installed dependency notices offline; report gaps, not clearance."""
import argparse
from collections import deque
import hashlib
from importlib import metadata as installed_metadata
import json
from pathlib import Path
import platform
import sys
import tomllib

ROOT = Path(__file__).resolve().parents[1]

# Reviewed complete license texts embedded in these exact npm README files.
# Other README badges/links are not substitutes for missing notices.
README_NOTICES = {
    ("esrecurse", "4.3.0"): "a7007c78c9d9da690ef6cdb0e7a3427d05832edb00abd1f5a9882700d73be4ad",
    ("imurmurhash", "0.1.4"): "4491517f7deb68d0b2a3bb590e785e276a60f12448447a9650d0bd50161a101c",
}
NOTICE_STEMS = {"license", "licence", "notice", "copying", "copyright", "license-mit", "license-apache"}
# This installed vendor text uses Latin-1 for its copyright symbol.
PYTHON_NOTICE_ENCODINGS = {
    ("pypdfium2", "5.14.0", "licenses/data/windows_x64/BUILD_LICENSES/freetype.txt"): "latin-1",
}

# The npm archive omits the versioned upstream NOTICE. Preserve it on regeneration.
CHARTS_NOTICE = """TradingView Lightweight Charts 4.2.3 - upstream NOTICE
Source: https://raw.githubusercontent.com/tradingview/lightweight-charts/v4.2.3/NOTICE
The installed npm package includes LICENSE and README but omits NOTICE.
The versioned upstream attribution notice is preserved here and on the chart page:

TradingView Lightweight Charts™
Copyright (с) 2024 TradingView, Inc. https://www.tradingview.com/

Creator link: https://www.tradingview.com/
License: Apache License 2.0; the installed LICENSE is retained below.
"""



def _upstream_notices(root):
    """Load reviewed exact-version notices offline, preserving original file hashes."""
    manifest = root / "docs/UPSTREAM_NOTICE_SOURCES.json"
    if manifest.is_symlink() or not manifest.resolve().is_relative_to(root.resolve()):
        raise ValueError("Unsafe upstream notice manifest")
    if not manifest.exists():
        return {}
    result = {}
    notice_root = (root / "docs/upstream-notices").resolve()
    if not notice_root.is_relative_to(root.resolve()):
        raise ValueError("Unsafe upstream notice directory")
    for record in json.loads(manifest.read_text(encoding="utf-8"))["records"]:
        key = (record["ecosystem"], record["package"], record["version"])
        if key in result:
            raise ValueError("Duplicate upstream notice version")
        result[key] = []
        for notice in record["notices"]:
            path = root / notice["file"]
            if path.is_symlink() or not path.resolve().is_relative_to(notice_root):
                raise ValueError("Unsafe upstream notice path")
            data = path.read_bytes()
            if hashlib.sha256(data).hexdigest() != notice["sha256"]:
                raise ValueError("Changed upstream notice; review original source")
            entry = {**notice, "source": "reviewed_upstream", "revision": record["revision"],
                     "metadata_url": record["metadata_url"]}
            result[key].append((entry, data.decode("utf-8-sig")))
    return result

def collect(root=ROOT):
    dashboard = root / "dashboard"
    lock = json.loads((dashboard / "package-lock.json").read_text(encoding="utf-8"))
    records = []
    upstream = _upstream_notices(root)
    sections = ["Gekko 2 - installed frontend dependency notices\n"
                "Includes runtime and development packages in the lockfile.\n"
                "Includes reviewed exact-version README and upstream license supplements.\n"
                "Uninstalled platform packages and absent notices are listed in DEPENDENCY_LICENSES.json.\n"
                "This inventory does not establish complete license compliance.\n"
                "Font licenses are preserved separately in dashboard/public/fonts/*-OFL.txt.\n"]
    for location, metadata in sorted(lock["packages"].items()):
        if not location:
            continue
        directory = dashboard / location
        if not directory.resolve().is_relative_to(dashboard.resolve()) or directory.is_symlink():
            raise ValueError("Unsafe dependency path")
        if location == "node_modules/lightweight-charts":
            if metadata["version"] != "4.2.3":
                raise ValueError("Review and update the versioned Lightweight Charts NOTICE before collecting")
            sections.append("\n" + "=" * 72 + "\n" + CHARTS_NOTICE)
        texts = []
        package_name = location.split("node_modules/")[-1]
        if directory.is_dir():
            for path in sorted(directory.iterdir()):
                stem = path.name.lower().split(".")[0]
                if path.is_file() and not path.is_symlink() and stem in NOTICE_STEMS:
                    data = path.read_bytes()
                    texts.append({"file": path.name, "sha256": hashlib.sha256(data).hexdigest()})
                    sections.append("\n" + "=" * 72 + "\n" + location + " " + metadata["version"] + "\nNotice: " + path.name + "\n\n" + data.decode("utf-8-sig"))
            reviewed_hash = README_NOTICES.get((package_name, metadata["version"]))
            if not texts and reviewed_hash:
                path = directory / "README.md"
                if not path.is_file() or path.is_symlink():
                    raise ValueError("Missing reviewed README notice: " + package_name)
                data = path.read_bytes()
                if hashlib.sha256(data).hexdigest() != reviewed_hash:
                    raise ValueError("Review changed README notice: " + package_name)
                texts.append({"file": path.name, "sha256": reviewed_hash, "source": "reviewed_readme"})
                sections.append("\n" + "=" * 72 + "\n" + location + " " + metadata["version"] + "\nNotice: reviewed README.md\n\n" + data.decode("utf-8-sig"))
        if directory.is_dir() and not texts:
            for entry, original in upstream.get(("npm", package_name, metadata["version"]), ()):
                texts.append(entry)
                sections.append("\n" + "=" * 72 + "\n" + location + " " + metadata["version"] +
                                "\nNotice: reviewed upstream " + entry["url"] + "\n\n" + original)
        records.append({"package": package_name, "path": location,
                        "version": metadata["version"], "license": metadata.get("license", "unknown"),
                        "development": metadata.get("dev", False), "installed": directory.is_dir(),
                        "notices": texts})
    return {"scope": "Installed top-level notices plus exact-version reviewed README/upstream supplements; remaining gaps and platform packages require review", "dependencies": records}, "\n".join(sections)


def collect_python_research(root=ROOT, distribution_lookup=None):
    """Inventory only the installed research closure, without importing providers."""
    # Optional development tooling; the npm collector and product need no new dependency.
    from packaging.requirements import Requirement
    from packaging.utils import canonicalize_name

    lookup = distribution_lookup or installed_metadata.distribution
    requested = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]["optional-dependencies"]["research"]
    queue = deque(Requirement(value) for value in requested)
    resolved = {}
    while queue:
        requirement = queue.popleft()
        name = canonicalize_name(requirement.name)
        previous = resolved.get(name)
        distribution = previous["distribution"] if previous else lookup(requirement.name)
        if distribution.version not in requirement.specifier:
            raise ValueError("Installed research version does not satisfy " + str(requirement))
        extras = set(requirement.extras) | (previous["extras"] if previous else set())
        if previous and extras == previous["extras"]:
            continue
        resolved[name] = {"distribution": distribution, "extras": extras}
        for value in distribution.requires or ():
            child = Requirement(value)
            if not child.marker or any(child.marker.evaluate({"extra": extra}) for extra in extras | {""}):
                queue.append(child)

    records = []
    upstream = _upstream_notices(root)
    sections = ["Gekko 2 - optional Python research dependency notices\n"
                "Local resolved installation only; not a dependency lockfile.\n"
                "No research provider is imported or contacted by this collector.\n"
                "Missing notices remain explicit; this inventory does not establish license compliance.\n"]
    for item in sorted(resolved.values(), key=lambda value: value["distribution"].metadata["Name"].lower()):
        distribution = item["distribution"]
        package_name = distribution.metadata["Name"]
        base = Path(distribution.locate_file("")).resolve()
        declared = distribution.metadata.get_all("License-File") or []
        if any(Path(value).is_absolute() or ".." in Path(value).parts for value in declared):
            raise ValueError("Unsafe declared Python notice path")
        texts = []
        for file in sorted(distribution.files or (), key=str):
            parts = Path(file).parts
            # Preserve all declared vendor/build texts inside wheel license directories.
            if not parts or not parts[0].endswith(".dist-info"):
                continue
            if "licenses" not in {part.lower() for part in parts[1:]} and Path(file).name.lower().split(".")[0] not in NOTICE_STEMS:
                continue
            path = Path(distribution.locate_file(file))
            if Path(file).is_absolute() or ".." in parts or path.is_symlink() or not path.resolve().is_relative_to(base):
                raise ValueError("Unsafe Python notice path")
            if not path.is_file():
                raise ValueError("Missing declared Python notice file")
            data = path.read_bytes()
            relative_name = Path(file).as_posix()
            encoding = PYTHON_NOTICE_ENCODINGS.get((package_name, distribution.version, "/".join(parts[1:])), "utf-8-sig")
            texts.append({"file": relative_name, "sha256": hashlib.sha256(data).hexdigest(), "encoding": encoding})
            sections.append("\n" + "=" * 72 + "\n" + package_name + " " + distribution.version + "\nNotice: " + relative_name + "\nSource encoding: " + encoding + "\n\n" + data.decode(encoding))
        missing_declared = [value for value in declared if not any(
            item["file"].split(".dist-info/", 1)[-1] in {Path(value).as_posix(), "licenses/" + Path(value).as_posix()}
            for item in texts)]
        if not texts:
            for entry, original in upstream.get(("pypi", canonicalize_name(package_name), distribution.version), ()):
                texts.append(entry)
                sections.append("\n" + "=" * 72 + "\n" + package_name + " " + distribution.version +
                                "\nNotice: reviewed upstream " + entry["url"] + "\n\n" + original)
        records.append({"package": package_name, "version": distribution.version,
                        "license": distribution.metadata.get("License-Expression") or distribution.metadata.get("License", "unknown"),
                        "selected_extras": sorted(item["extras"]), "declared_license_files": declared,
                        "missing_declared_license_files": missing_declared, "notices": texts})
    return {"scope": "Optional research closure with exact-version upstream supplements; not a lockfile or redistribution clearance",
            "python_version": platform.python_version(), "platform": sys.platform,
            "requested_roots": requested, "dependencies": records}, "\n".join(sections)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--python-research", action="store_true", help="Also inventory installed optional research dependencies; uses the packaging development tool")
    options = parser.parse_args()
    inventory, notices = collect()
    research = collect_python_research() if options.python_research else None
    (ROOT / "docs/DEPENDENCY_LICENSES.json").write_text(json.dumps(inventory, indent=2) + "\n", encoding="utf-8")
    (ROOT / "docs/THIRD_PARTY_NOTICES.txt").write_text(notices + "\n", encoding="utf-8", newline="")
    installed = [item for item in inventory["dependencies"] if item["installed"]]
    print(f"{len(installed)} installed npm packages; {sum(bool(item['notices']) for item in installed)} with preserved notices")
    print("Installed packages without notices:", ", ".join(item["package"] for item in installed if not item["notices"]))
    if research:
        inventory, notices = research
        (ROOT / "docs/PYTHON_RESEARCH_LICENSES.json").write_text(json.dumps(inventory, indent=2) + "\n", encoding="utf-8")
        (ROOT / "docs/PYTHON_RESEARCH_NOTICES.txt").write_text(notices + "\n", encoding="utf-8", newline="")
        dependencies = inventory["dependencies"]
        print(f"{len(dependencies)} locally resolved research packages; {sum(bool(item['notices']) for item in dependencies)} with preserved notices")
        print("Research packages without notices:", ", ".join(item["package"] for item in dependencies if not item["notices"]))
