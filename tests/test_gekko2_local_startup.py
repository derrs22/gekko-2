"""Actual loopback/static-path checks and paired startup resource recovery."""
from contextlib import contextmanager
import http.client
import os
import socket
import threading
from unittest.mock import patch

import pytest

from gekko2 import local_api, local_dashboard


@contextmanager
def dashboard(directory):
    server = local_dashboard.make_dashboard_server(directory, port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=6)


def request(server, path="/", host=None, method="GET", headers=None):
    connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
    try:
        connection.request(method, path, headers={"Host": host or f"127.0.0.1:{server.server_port}", **(headers or {})})
        response = connection.getresponse()
        return response.status, response.read(), dict(response.getheaders())
    finally:
        connection.close()


def export(tmp_path):
    root = tmp_path / "dashboard" / "out"
    root.mkdir(parents=True)
    (root / "index.html").write_text("<html>Local paper workspace</html>")
    (root / "asset.js").write_text("window.example = 1")
    return root


def test_static_export_hosts_and_security_headers(tmp_path):
    root = export(tmp_path)
    with dashboard(root) as server:
        assert server.server_address[0] == "127.0.0.1"
        status, body, headers = request(server)
        assert status == 200 and b"Local paper workspace" in body
        assert headers["X-Content-Type-Options"] == "nosniff"
        assert headers["Referrer-Policy"] == "no-referrer"
        assert request(server, "/asset.js")[0] == 200
        assert request(server, "/", method="HEAD")[:2] == (200, b"")
        assert request(server, host="attacker.example")[0] == 403


@pytest.mark.parametrize("path,filename", [("/", "index.html"), ("/asset.js", "asset.js")])
def test_rebuilt_export_returns_new_bytes_despite_old_timestamp_validator(tmp_path, path, filename):
    root = export(tmp_path)
    file = root / filename
    original_stat = file.stat()
    with dashboard(root) as server:
        first_status, first_body, first_headers = request(server, path)
        assert first_status == 200
        updated = b"<html>Rebuilt workspace</html>" if filename.endswith("html") else b"window.example = 2"
        file.write_bytes(updated)
        # Rapid exports can retain the exact timestamp; second-precision validators must not hide changes.
        os.utime(file, ns=(original_stat.st_atime_ns, original_stat.st_mtime_ns))
        status, body, headers = request(server, path, headers={"If-Modified-Since": first_headers["Last-Modified"]})
        assert status == 200 and body == updated and body != first_body
        assert headers["Cache-Control"] == "no-store"
        assert first_headers["Cache-Control"] == "no-store"
        assert request(server, path, method="HEAD", headers={"If-Modified-Since": first_headers["Last-Modified"]})[:2] == (200, b"")


def test_static_export_never_lists_or_exposes_hidden_or_parent_files(tmp_path):
    root = export(tmp_path)
    (root / "empty").mkdir()
    (root / ".env").write_text("private-test-value")
    (root.parent / "outside.txt").write_text("private-test-value")
    (root / ".hidden").mkdir()
    (root / ".hidden" / "secret.txt").write_text("private-test-value")
    with dashboard(root) as server:
        for path in ("/empty/", "/.env", "/%2Eenv", "/.hidden/secret.txt", "/../outside.txt", "/%2e%2e/outside.txt"):
            status, body, _ = request(server, path)
            assert status == 404 and b"private-test-value" not in body


def test_static_export_rejects_a_resolved_path_outside_export(tmp_path):
    root = export(tmp_path)
    # Exercise the containment guard without requiring Windows symlink privileges.
    outside = root.parent / "private.txt"
    outside.write_text("private-test-value")
    with patch.object(local_dashboard.SimpleHTTPRequestHandler, "translate_path", return_value=str(outside)):
        with dashboard(root) as server:
            status, body, _ = request(server)
            assert status == 404 and b"private-test-value" not in body


def test_missing_export_stops_before_creating_workspace_or_scanner(tmp_path, capsys):
    database = tmp_path / "new.sqlite3"
    with patch.object(local_api, "start_scanner") as scanner:
        with pytest.raises(SystemExit) as error:
            local_api.main(["--database", str(database), "--dashboard", str(tmp_path / "missing")])
        assert error.value.code == 1
        scanner.assert_not_called()
    assert not database.exists()
    assert "npm run build" in capsys.readouterr().err


def test_bridge_bind_failure_releases_dashboard_and_prints_no_key(tmp_path, capsys):
    root = export(tmp_path)
    servers = []
    factory = local_dashboard.make_dashboard_server

    def make(directory):
        server = factory(directory, port=0)
        servers.append(server)
        return server

    with patch.object(local_dashboard, "make_dashboard_server", side_effect=make), \
            patch.object(local_api, "make_server", side_effect=OSError("Port is already in use")), \
            patch.object(local_api, "start_scanner") as scanner:
        with pytest.raises(SystemExit):
            local_api.main(["--database", str(tmp_path / "paper.sqlite3"), "--dashboard", str(root)])
        scanner.assert_not_called()
    output = capsys.readouterr()
    assert not output.out and "Port is already in use" in output.err
    with socket.socket() as probe:
        probe.bind(servers[0].server_address)


def test_invalid_database_stops_without_scanner_key_or_lingering_dashboard(tmp_path, capsys):
    root = export(tmp_path)
    database = tmp_path / "damaged.sqlite3"
    original = b"not a SQLite workspace"
    database.write_bytes(original)
    servers = []
    factory = local_dashboard.make_dashboard_server

    def make(directory):
        server = factory(directory, port=0)
        servers.append(server)
        return server

    with patch.object(local_dashboard, "make_dashboard_server", side_effect=make), \
            patch.object(local_api, "start_scanner") as scanner:
        with pytest.raises(SystemExit) as error:
            local_api.main(["--database", str(database), "--dashboard", str(root)])
        assert error.value.code == 1
        scanner.assert_not_called()
    output = capsys.readouterr()
    assert not output.out and "Could not start the local workspace" in output.err
    assert "database" in output.err and "Traceback" not in output.err
    assert database.read_bytes() == original
    with socket.socket() as probe:
        probe.bind(servers[0].server_address)


def test_keyboard_stop_releases_both_servers_and_preserves_workspace(tmp_path, capsys):
    root = export(tmp_path)
    database = tmp_path / "paper.sqlite3"
    state = local_api.PaperWorkspace(database)
    state.desk_action("configure", {"version": 0, "capital": "500", "tradeRisk": "1", "portfolioRisk": "5", "exposure": "100", "feeBps": "10"})
    servers, keys, scanners = [], [], []
    static_factory = local_dashboard.make_dashboard_server
    bridge_factory = local_api.make_server
    scanner_factory = local_api.start_scanner

    def make_static(directory):
        server = static_factory(directory, port=0)
        servers.append(server)
        return server

    def make_bridge(state, key):
        keys.append(key)
        server = bridge_factory(state, key, port=0)
        servers.append(server)

        def interrupt():
            assert request(servers[-2])[0] == 200
            raise KeyboardInterrupt

        server.serve_forever = interrupt
        return server

    def start_scanner(state):
        result = scanner_factory(state)
        scanners.append(result)
        return result

    with patch.object(local_dashboard, "make_dashboard_server", side_effect=make_static), \
            patch.object(local_api, "make_server", side_effect=make_bridge), \
            patch.object(local_api, "start_scanner", side_effect=start_scanner):
        for _ in range(2):
            local_api.main(["--database", str(database), "--dashboard", str(root)])
    assert keys[0] != keys[1] and all(len(key) >= 32 for key in keys)
    assert all(stop.is_set() and not thread.is_alive() for stop, thread in scanners)
    for server in servers:
        assert server.fileno() == -1
        with socket.socket() as probe:
            # Match the launcher when an accepted connection is still in TIME_WAIT.
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, server.allow_reuse_address)
            probe.bind(server.server_address)
            probe.listen()
    restarted = local_api.PaperWorkspace(database)
    assert restarted.snapshot()["desk"]["settings"]["capital"] == "500"
    assert "Ctrl+C stops" in capsys.readouterr().out


def test_npm_commands_use_loopback_and_the_contained_dashboard():
    import json
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    scripts = json.loads((root / "dashboard/package.json").read_text(encoding="utf-8"))["scripts"]
    assert "--hostname 127.0.0.1" in scripts["dev"]
    assert scripts["start"] == "cd .. && python -m gekko2.local_dashboard --directory dashboard/out"
    assert "http.server" not in scripts["start"]


def test_dashboard_only_cli_reuses_containment_and_closes_on_stop(tmp_path, capsys):
    root = export(tmp_path)
    factory = local_dashboard.make_dashboard_server
    servers = []
    def make(directory):
        server = factory(directory, port=0)
        servers.append(server)
        server.serve_forever = lambda: (_ for _ in ()).throw(KeyboardInterrupt())
        return server
    with patch.object(local_dashboard, "make_dashboard_server", side_effect=make):
        local_dashboard.main(["--directory", str(root)])
    assert servers[0].server_address[0] == "127.0.0.1"
    assert "Dashboard:" in capsys.readouterr().out
    assert servers[0].fileno() == -1
    assert not (tmp_path / "workspace-data").exists()


def test_dashboard_only_cli_missing_export_fails_with_guidance(tmp_path, capsys):
    with pytest.raises(SystemExit, match="npm run build"):
        local_dashboard.main(["--directory", str(tmp_path / "missing")])
    assert not capsys.readouterr().out
