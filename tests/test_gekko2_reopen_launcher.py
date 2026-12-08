"""Reopening may reuse a matching loopback workspace, never an unrelated service."""
import hashlib
import http.client
import json
from unittest.mock import Mock, patch

import pytest

from gekko2.local_launcher import launcher_identity, reuse_existing


@pytest.fixture
def workspace(tmp_path):
    dashboard = tmp_path / "dashboard"
    dashboard.mkdir()
    (dashboard / "index.html").write_bytes(b"<html>Fictional paper workspace</html>")
    # Identity checks must not create or open the database.
    return tmp_path / "not-created.sqlite3", dashboard


def responses(workspace, *, identity=None, page=None, statuses=(200, 200)):
    database, dashboard = workspace
    identity = launcher_identity(database, dashboard) if identity is None else identity
    status = json.dumps(identity).encode() if isinstance(identity, dict) else identity
    page = (dashboard / "index.html").read_bytes() if page is None else page
    connections = []
    for code, payload in zip(statuses, (status, page)):
        response = Mock(status=code)
        response.read.side_effect = lambda limit, payload=payload: payload[:limit]
        connection = Mock()
        connection.getresponse.return_value = response
        connections.append(connection)
    return connections


def test_matching_database_and_dashboard_reuse_fixed_loopback_without_auth(workspace, monkeypatch):
    monkeypatch.setenv("HTTP_PROXY", "http://hostile.invalid:1234")
    connections = responses(workspace)
    with patch("gekko2.local_launcher.http.client.HTTPConnection", side_effect=connections) as factory:
        assert reuse_existing(*workspace)
    assert factory.call_args_list[0].args == ("127.0.0.1", 8766)
    assert factory.call_args_list[1].args == ("127.0.0.1", 3002)
    for connection, path, limit in zip(connections, ("/session/status", "/"), (4097, 512 * 1024 + 1)):
        connection.request.assert_called_once_with("GET", path, headers={
            "Origin": "http://127.0.0.1:3002", "Cache-Control": "no-store"})
        connection.getresponse.return_value.read.assert_called_once_with(limit)
        connection.close.assert_called_once()
    assert all(call.kwargs == {"timeout": 1.0} for call in factory.call_args_list)
    assert not workspace[0].exists()


def test_identity_has_canonical_database_path_and_exact_export_bytes(workspace):
    database, dashboard = workspace
    identity = launcher_identity(database.parent / "subdir" / ".." / database.name, dashboard)
    assert identity == {"application": "gekko2", "protocol": 1,
                        "databaseHash": hashlib.sha256(str(database.resolve()).encode("utf-8")).hexdigest(),
                        "dashboardHash": hashlib.sha256((dashboard / "index.html").read_bytes()).hexdigest()}


@pytest.mark.parametrize("change", [{"application": "other"}, {"protocol": 2}, {"protocol": True},
                                   {"databaseHash": "0" * 64}, {"dashboardHash": "0" * 64},
                                   {"dashboardHash": None}, {"unrelated": "extra"}])
def test_wrong_workspace_export_or_protocol_never_probes_dashboard(workspace, change):
    identity = launcher_identity(*workspace) | change
    connections = responses(workspace, identity=identity)
    with patch("gekko2.local_launcher.http.client.HTTPConnection", side_effect=connections) as factory:
        assert not reuse_existing(*workspace)
    assert factory.call_count == 1
    connections[0].close.assert_called_once()


@pytest.mark.parametrize("identity", [b"not JSON", b"[]", b"null", b"{}", b"\xff", b" " * 4097],
                         ids=["malformed", "list", "null", "missing", "encoding", "oversized"])
def test_malformed_or_oversized_status_is_not_reused(workspace, identity):
    connections = responses(workspace, identity=identity)
    with patch("gekko2.local_launcher.http.client.HTTPConnection", side_effect=connections) as factory:
        assert not reuse_existing(*workspace)
    assert factory.call_count == 1


@pytest.mark.parametrize("statuses", [(301, 200), (302, 200), (401, 200), (404, 200), (200, 302), (200, 404)])
def test_status_or_dashboard_redirects_and_errors_are_never_followed(workspace, statuses):
    connections = responses(workspace, statuses=statuses)
    with patch("gekko2.local_launcher.http.client.HTTPConnection", side_effect=connections) as factory:
        assert not reuse_existing(*workspace)
    assert factory.call_count == (1 if statuses[0] != 200 else 2)


@pytest.mark.parametrize("page", [b"<html>Unrelated or stale export</html>", b"x" * (512 * 1024 + 1)],
                         ids=["different-export", "oversized"])
def test_dashboard_must_match_and_fit_size_bound(workspace, page):
    with patch("gekko2.local_launcher.http.client.HTTPConnection", side_effect=responses(workspace, page=page)):
        assert not reuse_existing(*workspace)


@pytest.mark.parametrize("failure", [ConnectionRefusedError(), TimeoutError(), http.client.BadStatusLine("invalid")])
def test_absent_or_failed_service_returns_false_and_closes_socket(workspace, failure):
    connection = Mock()
    connection.request.side_effect = failure
    with patch("gekko2.local_launcher.http.client.HTTPConnection", return_value=connection):
        assert not reuse_existing(*workspace)
    connection.close.assert_called_once()


def test_missing_export_and_invalid_ports_never_make_a_request(workspace):
    with patch("gekko2.local_launcher.http.client.HTTPConnection") as factory:
        assert not reuse_existing(workspace[0], workspace[1] / "missing")
        for options in ({"api_port": 0}, {"dashboard_port": 65536}, {"api_port": True},
                        {"timeout": 0}, {"timeout": 2}):
            assert not reuse_existing(*workspace, **options)
    factory.assert_not_called()


def test_test_ports_remain_loopback_with_matching_origin(workspace):
    connections = responses(workspace)
    with patch("gekko2.local_launcher.http.client.HTTPConnection", side_effect=connections) as factory:
        assert reuse_existing(*workspace, api_port=54321, dashboard_port=54322, timeout=0.2)
    assert factory.call_args_list[0].args == ("127.0.0.1", 54321)
    assert factory.call_args_list[1].args == ("127.0.0.1", 54322)
    assert connections[0].request.call_args.kwargs["headers"]["Origin"] == "http://127.0.0.1:54322"


def test_repeated_cli_launcher_reopens_without_constructing_or_mutating_workspace(workspace, capsys):
    from gekko2 import local_api

    database, dashboard = workspace
    with patch.object(local_api, "reuse_existing", return_value=True) as reuse, \
            patch.object(local_api, "PaperWorkspace") as state, \
            patch.object(local_api, "make_server") as bridge, \
            patch("gekko2.local_dashboard.make_dashboard_server") as static, \
            patch.object(local_api, "start_scanner") as scanner, \
            patch("webbrowser.open", return_value=True) as browser:
        local_api.main(["--database", str(database), "--dashboard", str(dashboard), "--open-browser"])
    reuse.assert_called_once_with(database, dashboard)
    browser.assert_called_once_with("http://127.0.0.1:3002/#markets")
    for constructor in (state, bridge, static, scanner):
        constructor.assert_not_called()
    assert not database.exists()
    output = capsys.readouterr()
    assert "already running; reopened your workspace" in output.out
    assert "temporary key" not in output.out and not output.err


@pytest.mark.parametrize("failure", [False, OSError("Fictional browser unavailable")], ids=["declined", "os-error"])
def test_reopen_browser_failure_prints_manual_url_without_stopping_running_workspace(workspace, capsys, failure):
    from gekko2 import local_api

    with patch.object(local_api, "reuse_existing", return_value=True), \
            patch.object(local_api, "PaperWorkspace") as state, \
            patch.object(local_api, "make_server") as server, \
            patch("webbrowser.open", **({"side_effect": failure} if isinstance(failure, Exception) else {"return_value": False})):
        local_api.main(["--database", str(workspace[0]), "--dashboard", str(workspace[1]), "--open-browser"])
    state.assert_not_called()
    server.assert_not_called()
    output = capsys.readouterr()
    assert "already running. Open http://127.0.0.1:3002/#markets in the paired browser." in output.out
    assert "did not start" not in output.out and not output.err
