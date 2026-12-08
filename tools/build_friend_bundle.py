"""Package allowlisted sources with a matching public-only dashboard export."""
from pathlib import Path
import argparse
import hashlib
import json
import zipfile

if __package__:
    from .build_public_bundle import ROOT, collect
else:
    from build_public_bundle import ROOT, collect


def build(destination, dashboard_export, root=ROOT, *, public_beta=False):
    contents=collect(root)
    export=Path(dashboard_export)
    if export.is_symlink():
        raise ValueError("Linked exports are not permitted")
    export=export.resolve()
    frontend=export.parent
    if any(frontend.glob(".env*")):
        raise ValueError("Build from the public source without environment files")
    if not (export/"index.html").is_file():
        raise ValueError("A built public dashboard export is required")
    # Reject inherited routes or stale source instead of packaging a working checkout.
    for folder in ("app","components"):
        actual={"dashboard/"+p.relative_to(frontend).as_posix() for p in (frontend/folder).rglob("*") if p.is_file()}
        expected={name for name in contents if name.startswith("dashboard/"+folder+"/")}
        if actual != expected:
            raise ValueError("Build from the public source package; extra or missing frontend files found")
    for name,data in contents.items():
        if name.startswith(("dashboard/app/","dashboard/components/","dashboard/public/")) or name in ("dashboard/package.json","dashboard/package-lock.json","dashboard/next.config.js","dashboard/postcss.config.js"):
            path=frontend/name.removeprefix("dashboard/")
            if path.is_symlink() or not path.resolve().is_relative_to(frontend) or path.read_bytes()!=data:
                raise ValueError("Dashboard build source does not match current public source: "+name)
    for path in export.rglob("*"):
        if path.is_symlink() or not path.resolve().is_relative_to(export):
            raise ValueError("Linked export files are not permitted")
        if not path.is_file():
            continue
        name=path.relative_to(export).as_posix()
        public=(name.startswith(("_next/static/","art/","fonts/","_not-found/","404/")) or
                name in ("index.html","index.txt","404.html") or name.startswith("__next."))
        if not public or path.name.startswith(".") or path.suffix not in (".html",".txt",".js",".css",".json",".webp",".ttf",".woff2"):
            raise ValueError("Unexpected public export path: "+name)
        contents["dashboard/out/"+name]=path.read_bytes()
    contents["FRIEND_TEST.md"]=b"# Private paper beta test\n\nExtract the entire ZIP into a new folder. On Windows, install Python 3.11 or newer, then double-click Start Gekko 2.cmd. Node.js is not needed for this prebuilt copy. Keep the original terminal open.\n\nThe launcher pairs its browser automatically. Reloading or reopening the same browser can restore pairing for up to 8 hours while the bridge keeps running, using a protected session cookie plus a browser-origin proof; neither contains your provider API keys. Running the starter again reopens only a verified matching workspace instead of starting a second copy. Restarting the bridge or choosing Disconnect ends browser-session access. A fresh start pairs automatically; if the handoff expires or restoration is unavailable, enter the current temporary terminal key in Connections.\n\nUse your own paper settings, data and optional API keys. See README.md for other operating systems and source builds. This is a private beta test, not an approved public release. Never share your pairing key, browser-session data or private workspace-data folder.\n"
    if public_beta:
        contents.pop("FRIEND_TEST.md")
    contents["SOURCE_MANIFEST.json"]=json.dumps({name:hashlib.sha256(data).hexdigest() for name,data in sorted(contents.items())},indent=2).encode()
    destination=Path(destination)
    destination.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(destination,"x",compression=zipfile.ZIP_DEFLATED) as archive:
        for name,data in sorted(contents.items()):
            archive.writestr(name,data)
    return len(contents)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--dashboard-export",type=Path,required=True)
    args=parser.parse_args()
    print(f"Private friend test: {build(args.output,args.dashboard_export)} files at {args.output}")
