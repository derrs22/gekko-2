"""Build the public practice site and attach a separately built local workspace."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

from .build_friend_bundle import build
from .build_public_bundle import ROOT


def main():
    dashboard = ROOT / "dashboard"
    output = dashboard / "out-web"
    next_cli = dashboard / "node_modules/next/dist/bin/next"
    if not (dashboard / "out/index.html").is_file() or not next_cli.is_file():
        raise SystemExit("Run npm ci and npm run build in dashboard first.")
    subprocess.run(
        ["node", str(next_cli), "build", "--webpack"],
        cwd=dashboard,
        check=True,
        env={**os.environ, "NEXT_TELEMETRY_DISABLED": "1", "NEXT_PUBLIC_GEKKO_DEMO": "1"},
    )
    if "Download paper workspace" in (dashboard / "out/index.html").read_text(encoding="utf-8"):
        raise SystemExit("The local download must be built with NEXT_PUBLIC_GEKKO_DEMO unset.")
    package = output / "downloads/gekko2-paper-beta.zip"
    build(package, dashboard / "out", public_beta=True)
    digest = hashlib.sha256(package.read_bytes()).hexdigest()
    package.with_suffix(".zip.sha256").write_text(f"{digest}  {package.name}\n", encoding="ascii")
    headers = json.loads((ROOT / "firebase.json").read_text(encoding="utf-8"))["hosting"]["headers"][0]
    lines = ["/*", *(f"  {header['key']}: {header['value']}" for header in headers["headers"])]
    (output / "_headers").write_text("\n".join(lines) + "\n", encoding="utf-8")
    shutil.copyfile(ROOT / "docs/THIRD_PARTY_NOTICES.txt", output / "third-party-notices.txt")
    print(f"Hosted export: {output.relative_to(ROOT)}")
    print(f"Download SHA-256: {digest}")


if __name__ == "__main__":
    main()
