"""Recognize only this workspace's already-running local dashboard and bridge."""
import hashlib
import http.client
import json
from pathlib import Path


def launcher_identity(database: Path, dashboard: Path) -> dict:
    """Public fingerprints only; neither file paths nor credentials leave the launcher."""
    return {
        "application": "gekko2",
        "protocol": 1,
        "databaseHash": hashlib.sha256(str(database.resolve()).encode("utf-8")).hexdigest(),
        "dashboardHash": hashlib.sha256((dashboard / "index.html").read_bytes()).hexdigest(),
    }


def _get(port: int, path: str, origin: str, limit: int, timeout: float) -> bytes | None:
    # HTTPConnection has no environment proxy or redirect handling. The host is fixed.
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        connection.request("GET", path, headers={"Origin": origin, "Cache-Control": "no-store"})
        response = connection.getresponse()
        if response.status != 200:
            return None
        payload = response.read(limit + 1)
        return payload if len(payload) <= limit else None
    finally:
        connection.close()


def reuse_existing(database: Path, dashboard: Path, *, api_port: int = 8766,
                   dashboard_port: int = 3002, timeout: float = 1.0) -> bool:
    """Return true only when both local services match the requested files.

    A missing, stale, unrelated or oversized response follows normal startup instead.
    This check never obtains credentials, pairs a tab or creates a workspace.
    """
    try:
        if (any(type(port) is not int or not 1 <= port <= 65535 for port in (api_port, dashboard_port))
                or not 0 < timeout <= 1):
            return False
        identity = launcher_identity(database, dashboard)
        origin = f"http://127.0.0.1:{dashboard_port}"
        status = _get(api_port, "/session/status", origin, 4096, timeout)
        if status is None:
            return False
        parsed = json.loads(status)
        if (not isinstance(parsed, dict) or type(parsed.get("protocol")) is not int
                or parsed != identity):
            return False
        page = _get(dashboard_port, "/", origin, 512 * 1024, timeout)
        return page is not None and hashlib.sha256(page).hexdigest() == identity["dashboardHash"]
    except (OSError, ValueError, TypeError, http.client.HTTPException):
        return False
