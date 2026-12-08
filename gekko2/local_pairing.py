"""Short-lived, single-use handoff from the local starter to its browser tab."""
import hmac
import hashlib
from http.cookies import CookieError, SimpleCookie
import re
import secrets
import threading
import time


class LauncherPairing:
    def __init__(self, access_key, *, clock=time.monotonic):
        self.ticket = secrets.token_urlsafe(32)
        self._key, self._clock = access_key, clock
        self._expires = clock() + 120
        self._lock = threading.Lock()

    def exchange(self, body):
        if (not isinstance(body, dict) or set(body) != {"ticket"}
                or not isinstance(body["ticket"], str) or len(body["ticket"]) != 43):
            raise ValueError("Invalid pairing handoff")
        with self._lock:
            if self._clock() >= self._expires or not self.ticket or not hmac.compare_digest(self.ticket, body["ticket"]):
                raise ValueError("Pairing handoff expired or already used. Use the temporary terminal key.")
            self.ticket = ""
            return {"accessKey": self._key}

    def invalidate(self):
        with self._lock:
            self.ticket = ""


class BrowserSessions:
    """Runtime-only, bounded browser sessions; never a provider credential store."""
    COOKIE = "gekko2_resume"
    LIFETIME = 8 * 60 * 60

    def __init__(self, access_key, *, clock=time.monotonic):
        self._key, self._clock = access_key, clock
        self._tokens = {}
        self.epoch = 0

    def issue(self, epoch, proof):
        # The HTTP server serializes all session operations with its session lock.
        if type(epoch) is not int or epoch != self.epoch:
            raise ValueError("Browser pairing changed. Connect again.")
        if not isinstance(proof, str) or not re.fullmatch(r"[A-Za-z0-9_-]{43}", proof):
            raise ValueError("Invalid browser proof")
        now = self._clock()
        self._tokens = {token: record for token, record in self._tokens.items() if record[0] > now}
        if len(self._tokens) >= 16:
            self._tokens.pop(next(iter(self._tokens)))
        token = secrets.token_urlsafe(32)
        self._tokens[hashlib.sha256(token.encode()).digest()] = (now + self.LIFETIME, hashlib.sha256(proof.encode()).digest())
        return f"{self.COOKIE}={token}; Path=/session; HttpOnly; SameSite=Strict"

    def resume(self, cookie, proof):
        if (not isinstance(cookie, str) or len(cookie) > 2048 or not isinstance(proof, str)
                or not re.fullmatch(r"[A-Za-z0-9_-]{43}", proof)):
            return None
        parsed = SimpleCookie()
        try:
            parsed.load(cookie)
            token = parsed[self.COOKIE].value if self.COOKIE in parsed else ""
        except (CookieError, ValueError):
            return None
        if not re.fullmatch(r"[A-Za-z0-9_-]{43}", token):
            return None
        digest = hashlib.sha256(token.encode()).digest()
        record = self._tokens.get(digest)
        if record is None:
            return None
        if self._clock() >= record[0]:
            self._tokens.pop(digest, None)
            return None
        if not hmac.compare_digest(record[1], hashlib.sha256(proof.encode()).digest()):
            return None
        return {"accessKey": self._key}

    def end(self):
        self._tokens.clear()
        self.epoch += 1

    @classmethod
    def clear_cookie(cls):
        return f"{cls.COOKIE}=; Path=/session; HttpOnly; SameSite=Strict; Max-Age=0"
