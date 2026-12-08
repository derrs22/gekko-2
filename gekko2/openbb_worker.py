"""A disposable, keyless OpenBB Nasdaq research process; never a trading process."""
import contextlib
from datetime import datetime, time, timedelta, timezone
import io
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit


def allowed_url(method, url):
    """The SDK gets only its Nasdaq news, asset lookup, and symbol-directory URLs."""
    parsed = urlsplit(str(url))
    if method.upper() != "GET" or parsed.scheme != "https" or parsed.username or parsed.password or parsed.port not in (None, 443):
        raise ValueError("Research network request rejected")
    if parsed.hostname in ("api.nasdaq.com", "www.nasdaq.com") and parsed.path.startswith(("/api/news/", "/api/quote/")):
        return
    if parsed.hostname == "www.nasdaqtrader.com" and parsed.path.startswith("/dynamic/SymDir/"):
        return
    raise ValueError("Research network request rejected")


def canonical_url(method, url):
    allowed_url(method, url)
    parsed = urlsplit(str(url))
    # Nasdaq now redirects its API host to this exact HTTPS vendor endpoint.
    # Rewrite only the allowlisted alias; automatic redirects remain disabled.
    return parsed._replace(netloc="www.nasdaq.com").geturl() if parsed.hostname == "api.nasdaq.com" else str(url)


def guard_sdk_requests():
    """Scope these pinned SDK clients only inside the disposable worker."""
    import aiohttp
    import requests
    synchronous = requests.Session.request
    asynchronous = aiohttp.ClientSession._request

    def request(session, method, url, **kwargs):
        url = canonical_url(method, url)
        kwargs.update(allow_redirects=False, timeout=8)
        return synchronous(session, method, url, **kwargs)

    async def async_request(session, method, url, **kwargs):
        url = canonical_url(method, url)
        kwargs.update(allow_redirects=False, timeout=aiohttp.ClientTimeout(total=8))
        return await asynchronous(session, method, url, **kwargs)

    requests.Session.request = request
    aiohttp.ClientSession._request = async_request


def main():
    if len(sys.argv) != 2 or not re.fullmatch(r"[A-Z][A-Z0-9.\-]{0,14}", sys.argv[1]):
        return {"error": "invalid_symbol"}, 1
    stage = "initialize"
    try:
        # SDK generation and provider warnings never become part of the protocol.
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            guard_sdk_requests()
            stage = "import_sdk"
            from openbb import obb
            stage = "configure_sdk"
            from openbb_core.app.utils import get_user_cache_directory
            # The pinned Nasdaq cache expects this subdirectory even in a fresh home.
            (Path(get_user_cache_directory()) / "http").mkdir(parents=True, exist_ok=True)
            obb.user.preferences.request_timeout = 8
            obb.user.preferences.show_warnings = False
            today = datetime.now(timezone.utc).date()
            stage = "retrieve_news"
            result = obb.news.company(symbol=sys.argv[1], provider="nasdaq", limit=10,
                                      start_date=(today - timedelta(days=14)).isoformat(), end_date=today.isoformat())
            rows = result.results
            stage = "normalize_news"
            articles = []
            for row in (rows or [])[:10]:
                data = row.model_dump(mode="json")
                published = datetime.fromisoformat(str(data["date"]).replace("Z", "+00:00"))
                if published.tzinfo is None:
                    # Nasdaq's SDK publishes calendar dates; retain day precision in UTC.
                    published = datetime.combine(published.date(), time.min, timezone.utc)
                articles.append({"title": data.get("title"), "url": data.get("url"),
                                 "publishedAt": published.isoformat(), "summary": data.get("excerpt") or ""})
        return {"articles": articles}, 0
    except Exception as exc:
        # Diagnostics contain only fixed stage and exception type, never error text/keys.
        return {"error": "provider_unavailable", "stage": stage, "reason": type(exc).__name__}, 1


if __name__ == "__main__":
    output, status = main()
    print(json.dumps(output, ensure_ascii=True))
    raise SystemExit(status)
