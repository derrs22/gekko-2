"""Idle browser preconnections must not block static assets or spawn unlimited workers."""
import http.client
import socket
import threading

import pytest

from gekko2.local_dashboard import make_dashboard_server


@pytest.fixture
def static_server(tmp_path):
    (tmp_path / "index.html").write_bytes(b"<html>Fictional static test</html>")
    (tmp_path / "asset.js").write_bytes(b"/* Fictional asset */")
    server = make_dashboard_server(tmp_path, port=0)
    condition = threading.Condition()
    counts = {"active": 0, "peak": 0}
    process = server.process_request_thread

    def tracked_process(*args):
        with condition:
            counts["active"] += 1
            counts["peak"] = max(counts["peak"], counts["active"])
            condition.notify_all()
        try:
            return process(*args)
        finally:
            with condition:
                counts["active"] -= 1
                condition.notify_all()

    server.process_request_thread = tracked_process
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    sockets = []

    def idle():
        connection = socket.create_connection(("127.0.0.1", server.server_port), timeout=1)
        sockets.append(connection)
        return connection

    def wait_active(count):
        with condition:
            assert condition.wait_for(lambda: counts["active"] == count, timeout=2)

    try:
        yield server, counts, idle, wait_active
    finally:
        for connection in sockets:
            connection.close()
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
        assert not thread.is_alive()
        assert counts["active"] == 0


def request(server, path="/", *, host=None):
    client = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=0.8)
    try:
        client.request("GET", path, headers={} if host is None else {"Host": host})
        response = client.getresponse()
        return response.status, response.read(), dict(response.getheaders())
    finally:
        client.close()


def test_idle_browser_connection_does_not_block_page_or_asset(static_server):
    server, counts, idle, wait_active = static_server
    idle()
    wait_active(1)
    assert request(server)[0:2] == (200, b"<html>Fictional static test</html>")
    code, body, headers = request(server, "/asset.js")
    assert code == 200 and body == b"/* Fictional asset */"
    assert headers["Cache-Control"] == "no-store"
    assert counts["peak"] >= 2
    assert server.server_address[0] == "127.0.0.1"


def test_sixteen_worker_cap_drops_overflow_then_recovers(static_server):
    server, counts, idle, wait_active = static_server
    waiting = []
    for count in range(1, 17):
        waiting.append(idle())
        wait_active(count)
    with pytest.raises((http.client.RemoteDisconnected, ConnectionResetError, ConnectionAbortedError)):
        request(server)
    assert counts["active"] == 16 and counts["peak"] == 16
    waiting[0].close()
    wait_active(15)
    assert request(server, "/asset.js")[0] == 200
    assert counts["peak"] == 16


def test_concurrent_server_preserves_host_and_file_boundaries(static_server):
    server, _, idle, wait_active = static_server
    idle()
    wait_active(1)
    assert request(server, host=f"localhost:{server.server_port}")[0] == 403
    assert request(server, "/../private.txt")[0] == 404
    assert request(server, "/.env")[0] == 404
    assert request(server, "/missing/")[0] == 404
    assert request(server)[0] == 200
