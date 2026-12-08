"""Automatic pairing tickets grant one tab a short-lived local-only handoff."""
from concurrent.futures import ThreadPoolExecutor
import http.client
import json
import threading

import pytest

from gekko2.local_api import PaperWorkspace, make_server
from gekko2.local_pairing import LauncherPairing


KEY = "disposable-local-access-key-not-a-provider-secret-1234"
ORIGIN = "http://127.0.0.1:3002"


def test_ticket_expires_at_two_minutes_and_is_single_use():
    now = [100.0]
    pairing = LauncherPairing(KEY, clock=lambda: now[0])
    assert len(pairing.ticket) == 43
    original = pairing.ticket
    with pytest.raises(ValueError):
        pairing.exchange({"ticket": "x" * 43})
    assert pairing.ticket == original
    now[0] = 219.999
    assert pairing.exchange({"ticket": original}) == {"accessKey": KEY}
    assert not pairing.ticket
    with pytest.raises(ValueError, match="expired or already used"):
        pairing.exchange({"ticket": original})
    expired = LauncherPairing(KEY, clock=lambda: now[0])
    now[0] += 120
    with pytest.raises(ValueError, match="expired or already used"):
        expired.exchange({"ticket": expired.ticket})


@pytest.mark.parametrize("body", [None, [], {}, {"ticket": None}, {"ticket": "x" * 42},
                                  {"ticket": "x" * 44}, {"ticket": "x" * 43, "extra": True}])
def test_malformed_handoff_never_consumes_ticket(body):
    pairing = LauncherPairing(KEY)
    original = pairing.ticket
    with pytest.raises(ValueError):
        pairing.exchange(body)
    assert pairing.ticket == original


def test_parallel_replay_can_succeed_exactly_once():
    pairing = LauncherPairing(KEY)
    body = {"ticket": pairing.ticket}

    def exchange(_):
        try:
            return pairing.exchange(body)
        except ValueError:
            return None

    with ThreadPoolExecutor(max_workers=8) as workers:
        results = list(workers.map(exchange, range(16)))
    assert results.count({"accessKey": KEY}) == 1
    assert results.count(None) == 15


@pytest.fixture
def local_handoff(tmp_path):
    state = PaperWorkspace(tmp_path / "pairing-test.db")
    server = make_server(state, KEY, port=0)
    now = [0.0]
    server.launcher_pairing = LauncherPairing(KEY, clock=lambda: now[0])
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    def request(path="/session/pair", *, method="PUT", body=None, authorization=None, **overrides):
        connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
        headers = {"Origin": ORIGIN, "Content-Type": "application/json"}
        if authorization is not None:
            headers["Authorization"] = authorization
        headers.update(overrides)
        connection.request(method, path, body=json.dumps(body) if body is not None else None, headers=headers)
        response = connection.getresponse()
        result = response.status, json.loads(response.read()), dict(response.getheaders())
        connection.close()
        return result

    try:
        yield state, server, now, request
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_unauthenticated_exchange_requires_exact_origin_and_host_before_releasing_key(local_handoff):
    state, server, _, request = local_handoff
    ticket = server.launcher_pairing.ticket
    body = {"ticket": ticket}
    for overrides in ({"Origin": "https://hostile.example"}, {"Origin": "null"},
                      {"Origin": "http://localhost:3002"}, {"Origin": "http://127.0.0.1:3006"},
                      {"Host": "hostile.example"}, {"Host": "localhost:" + str(server.server_port)}):
        status, payload, _ = request(body=body, **overrides)
        assert status == 403 and KEY not in json.dumps(payload)
        assert server.launcher_pairing.ticket == ticket
    assert request("/workspace", method="GET")[0] == 401
    status, payload, headers = request(body=body)
    assert status == 200 and payload == {"accessKey": KEY}
    assert headers["Cache-Control"] == "no-store"
    assert headers["Access-Control-Allow-Origin"] == ORIGIN
    assert request(body=body)[0] == 401
    status, snapshot, _ = request("/workspace", method="GET", authorization="Bearer " + KEY)
    assert status == 200 and snapshot["approvalRequired"] is True
    assert KEY not in json.dumps(state.snapshot())
    assert ticket not in json.dumps(state.snapshot())


def test_http_expired_or_unavailable_handoff_never_returns_access_key(local_handoff):
    _, server, now, request = local_handoff
    body = {"ticket": server.launcher_pairing.ticket}
    now[0] = 120
    status, payload, _ = request(body=body)
    assert status == 401 and KEY not in json.dumps(payload)
    server.launcher_pairing = None
    status, payload, _ = request(body=body)
    assert status == 401 and KEY not in json.dumps(payload)
    assert request("/workspace", method="GET")[0] == 401


def test_http_pairing_rejects_wrong_content_and_does_not_consume_valid_ticket(local_handoff):
    _, server, _, request = local_handoff
    body = {"ticket": server.launcher_pairing.ticket}
    for malformed in ({"ticket": "é" * 43}, {"ticket": "x" * 43}, {"ticket": body["ticket"], "extra": True},
                      {"ticket": "x" * 300}, {"ticket": False}):
        status, payload, _ = request(body=malformed)
        assert status == 401 and KEY not in json.dumps(payload)
    assert request(body=body, **{"Content-Type": "text/plain"})[0] == 401
    assert request(body=body)[0] == 200
