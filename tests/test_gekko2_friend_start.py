from pathlib import Path
import hashlib
import http.client
import json
import os
import subprocess
import venv
import zipfile
from unittest.mock import patch

import pytest

from gekko2 import local_api, local_dashboard
from tools import build_friend_bundle, build_public_bundle

ROOT=Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("browser_failure",[False,True])
def test_browser_opens_only_after_both_servers_bind_and_failures_preserve_shutdown(tmp_path,capsys,browser_failure):
    export=tmp_path/"out"
    export.mkdir();(export/"index.html").write_text("Fictional startup page")
    servers=[]
    static_factory=local_dashboard.make_dashboard_server
    bridge_factory=local_api.make_server
    def static(directory):
        server=static_factory(directory,port=0);servers.append(server);return server
    def bridge(state,key):
        server=bridge_factory(state,key,port=0);servers.append(server)
        server.serve_forever=lambda: (_ for _ in ()).throw(KeyboardInterrupt())
        return server
    def open_browser(url):
        from urllib.parse import urlsplit, parse_qs
        parsed = urlsplit(url)
        assert parsed.scheme == "http" and parsed.netloc == "127.0.0.1:3002"
        assert parsed.path == "/" and not parsed.query and parsed.fragment.startswith("markets?pair=")
        ticket = parse_qs(parsed.fragment.split("?", 1)[1])["pair"][0]
        assert len(ticket) == 43 and ticket == servers[1].launcher_pairing.ticket
        assert len(servers)==2 and all(s.server_address[0]=="127.0.0.1" for s in servers)
        connection=http.client.HTTPConnection("127.0.0.1",servers[0].server_port,timeout=5)
        try:
            connection.request("GET","/");assert connection.getresponse().status==200
        finally:
            connection.close()
        if browser_failure:
            raise OSError("Fictional browser unavailable")
        return True
    with patch.object(local_dashboard,"make_dashboard_server",side_effect=static),patch.object(local_api,"make_server",side_effect=bridge),patch("webbrowser.open",side_effect=open_browser) as browser:
        local_api.main(["--database",str(tmp_path/"paper.sqlite3"),"--dashboard",str(export),"--open-browser"])
        browser.assert_called_once()
    assert all(s.fileno()==-1 for s in servers)
    captured=capsys.readouterr()
    assert ("in your browser manually" in captured.out)==browser_failure
    assert not captured.err


def test_failed_bind_or_dashboard_only_browser_request_never_opens_some_other_site(tmp_path):
    export=tmp_path/"out";export.mkdir();(export/"index.html").write_text("Fictional startup page")
    factory=local_dashboard.make_dashboard_server
    def static(directory):
        return factory(directory,port=0)
    with patch.object(local_dashboard,"make_dashboard_server",side_effect=static),patch.object(local_api,"make_server",side_effect=OSError("Fictional occupied port")),patch("webbrowser.open") as browser:
        with pytest.raises(SystemExit) as error:
            local_api.main(["--database",str(tmp_path/"paper.sqlite3"),"--dashboard",str(export),"--open-browser"])
        assert error.value.code==1
        browser.assert_not_called()
    with patch.object(local_api,"PaperWorkspace") as state,patch("webbrowser.open") as browser:
        with pytest.raises(SystemExit) as error:
            local_api.main(["--open-browser"])
        assert error.value.code==2
        state.assert_not_called();browser.assert_not_called()


def public_frontend(tmp_path):
    frontend=tmp_path/"public dashboard"
    for name,data in build_public_bundle.collect().items():
        if name.startswith("dashboard/"):
            path=frontend/name.removeprefix("dashboard/");path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(data)
    export=frontend/"out";export.mkdir()
    (export/"index.html").write_text("Fictional public export")
    (export/"_next/static").mkdir(parents=True)
    (export/"_next/static/fixture.js").write_text("/* Fictional static resource */")
    return export


def test_friend_package_contains_built_ui_launcher_and_exact_manifest_without_private_runtime(tmp_path):
    export=public_frontend(tmp_path)
    archive=tmp_path/"friend.zip"
    build_friend_bundle.build(archive,export)
    with zipfile.ZipFile(archive) as package:
        manifest=json.loads(package.read("SOURCE_MANIFEST.json"))
        assert set(manifest)|{"SOURCE_MANIFEST.json"}==set(package.namelist())
        assert all(hashlib.sha256(package.read(name)).hexdigest()==digest for name,digest in manifest.items())
        assert package.read("dashboard/out/index.html")==b"Fictional public export"
        assert package.read("Start Gekko 2.cmd")== (ROOT/"Start Gekko 2.cmd").read_bytes()
        assert b"Node.js is not needed" in package.read("FRIEND_TEST.md")
        assert not any(any(part in ("workspace-data",".venv","node_modules","secrets","logs") for part in Path(name).parts) for name in manifest)
    with pytest.raises(FileExistsError):
        build_friend_bundle.build(archive,export)


@pytest.mark.parametrize("problem",["extra-route","changed-source","private-export","env-build"])
def test_friend_package_rejects_unknown_export_or_mismatched_public_source_before_creating_zip(tmp_path,problem):
    export=public_frontend(tmp_path)
    if problem=="extra-route":
        path=export.parent/"app/private/page.tsx";path.parent.mkdir();path.write_text("private route")
    elif problem=="changed-source":
        (export.parent/"app/page.tsx").write_text("Changed source")
    elif problem=="env-build":
        (export.parent/".env.local").write_text("Fictional environment input")
    else:
        (export/".env").write_text("Fictional private file")
    archive=tmp_path/"rejected.zip"
    with pytest.raises(ValueError):
        build_friend_bundle.build(archive,export)
    assert not archive.exists()


@pytest.mark.skipif(os.name!="nt",reason="Windows starter behavior")
def test_windows_starter_handles_spaces_checks_python_and_preserves_setup_errors(tmp_path):
    project=tmp_path/"Friend test & layout";project.mkdir()
    starter=project/"Start Gekko 2.cmd"
    starter.write_bytes((ROOT/starter.name).read_bytes())
    (project/"gekko2").mkdir();(project/"gekko2/local_api.py").write_text("# Fixture - never executed in --check")
    env={key:value for key,value in os.environ.items() if key.upper() in ("SYSTEMROOT","WINDIR","COMSPEC","TEMP","TMP")}
    env["PATH"]=str(Path(env["SYSTEMROOT"])/"System32")
    def check():
        result=subprocess.run(f'"{env["COMSPEC"]}" /d /s /c ""{starter}" --check"',cwd=tmp_path,env=env,capture_output=True,text=True,timeout=15)
        assert not (project/"workspace-data").exists()
        return result
    result=check();assert result.returncode==1 and "built dashboard is missing" in result.stdout
    (project/"dashboard/out").mkdir(parents=True);(project/"dashboard/out/index.html").write_text("Fixture")
    result=check();assert result.returncode==1 and "Python 3.11 or newer was not found" in result.stdout
    venv.EnvBuilder(with_pip=False).create(project/".venv")
    result=check();assert result.returncode==0 and "Ready. Python and the built dashboard" in result.stdout
