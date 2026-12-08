"""Opt-in, current-Windows-user credentials; never a plaintext fallback.

Each vault belongs to one database path. The caller validates provider settings
and obtains explicit consent before save; loading makes no provider requests.
"""
from __future__ import annotations

import ctypes
import hashlib
import json
import os
from pathlib import Path
import stat
import tempfile
import threading


SLOTS = frozenset({"alpaca-history", *(f"ai:{agent}" for agent in
                   ("gekko", "hawk", "owl", "beaver", "octopus")),
                   *(f"research:{provider}" for provider in ("finnhub", "alpaca", "openbb"))})
MAX_PLAINTEXT = 16384
MAX_CIPHERTEXT = 65536


class VaultError(ValueError):
    """Sanitized errors: never include a credential, plaintext, or native error."""


class _DPAPI:
    """Windows DPAPI, current user; UI and machine-wide protection disabled."""

    def __init__(self):
        from ctypes import wintypes

        class Blob(ctypes.Structure):
            _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_ubyte))]

        self.Blob = Blob
        self.crypt = ctypes.WinDLL("crypt32", use_last_error=True)
        self.kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        self.crypt.CryptProtectData.argtypes = [ctypes.POINTER(Blob), wintypes.LPCWSTR,
            ctypes.POINTER(Blob), ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(Blob)]
        self.crypt.CryptProtectData.restype = wintypes.BOOL
        self.crypt.CryptUnprotectData.argtypes = [ctypes.POINTER(Blob), ctypes.c_void_p,
            ctypes.POINTER(Blob), ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(Blob)]
        self.crypt.CryptUnprotectData.restype = wintypes.BOOL
        self.kernel.LocalFree.argtypes = [ctypes.c_void_p]
        self.kernel.LocalFree.restype = ctypes.c_void_p

    def _convert(self, value, entropy, *, decrypt):
        raw = (ctypes.c_ubyte * len(value)).from_buffer_copy(value)
        salt = (ctypes.c_ubyte * len(entropy)).from_buffer_copy(entropy)
        data = self.Blob(len(value), raw)
        extra = self.Blob(len(entropy), salt)
        result = self.Blob()
        operation = self.crypt.CryptUnprotectData if decrypt else self.crypt.CryptProtectData
        try:
            # CRYPTPROTECT_UI_FORBIDDEN = 1; never set LOCAL_MACHINE = 4.
            if not operation(ctypes.byref(data), None, ctypes.byref(extra), None, None, 1, ctypes.byref(result)):
                raise VaultError("Windows could not unlock the remembered connections. Reconnect or forget them.")
            if not 0 < result.cbData <= (MAX_PLAINTEXT if decrypt else MAX_CIPHERTEXT):
                raise VaultError("Remembered connections have an invalid size.")
            return ctypes.string_at(result.pbData, result.cbData)
        finally:
            if result.pbData:
                if decrypt:
                    ctypes.memset(result.pbData, 0, result.cbData)
                self.kernel.LocalFree(result.pbData)
            ctypes.memset(raw, 0, len(value))

    def protect(self, value, entropy):
        return self._convert(value, entropy, decrypt=False)

    def unprotect(self, value, entropy):
        return self._convert(value, entropy, decrypt=True)


def _safe_path(path):
    """Refuse symlinks, Windows junctions/reparse points and non-regular files."""
    for item in (path, *path.parents):
        try:
            info = item.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            raise VaultError("Remembered connections require a local path without links or junctions.")
        if item == path and not stat.S_ISREG(info.st_mode):
            raise VaultError("Remembered connections must be stored in a regular file.")


class CredentialVault:
    def __init__(self, db_path: Path, *, namespace="", protector=None):
        if str(db_path) == ":memory:":
            raise VaultError("Remembered connections require a file-backed workspace.")
        if not isinstance(namespace, str) or len(namespace) > 512:
            raise VaultError("Invalid remembered connection namespace.")
        db_path = Path(os.path.abspath(db_path))
        _safe_path(db_path)
        suffix = "." + hashlib.sha256(namespace.encode("utf-8")).hexdigest()[:16] if namespace else ""
        self.path = db_path.with_name(db_path.name + ".credentials" + suffix + ".dpapi")
        _safe_path(self.path)
        location = os.path.normcase(str(db_path)) + ("\n" + namespace if namespace else "")
        self._scope = hashlib.sha256(location.encode("utf-8")).hexdigest()
        self._entropy = ("Gekko2 remembered connections v1:" + self._scope).encode("ascii")
        try:
            self._protector = protector if protector is not None else (_DPAPI() if os.name == "nt" else None)
        except (OSError, AttributeError):
            self._protector = None
        self._lock = threading.RLock()

    @property
    def available(self):
        return self._protector is not None

    def _require_available(self):
        if not self.available:
            raise VaultError("Secure remembering is unavailable. Use this session, or reconnect on Windows.")

    @staticmethod
    def _slot(slot):
        if not isinstance(slot, str) or slot not in SLOTS:
            raise VaultError("Unknown remembered connection.")

    @staticmethod
    def _payload(value):
        if (not isinstance(value, dict) or not 1 <= len(value) <= 12
                or any(not isinstance(key, str) or not 1 <= len(key) <= 64
                       or type(item) not in (str, bool) or isinstance(item, str) and len(item) > 2048
                       for key, item in value.items())):
            raise VaultError("Remembered connection settings are invalid.")
        return dict(value)

    def _read(self):
        self._require_available()
        try:
            _safe_path(self.path)
            if not self.path.exists():
                return {}
            with self.path.open("rb") as handle:
                if os.fstat(handle.fileno()).st_size > MAX_CIPHERTEXT:
                    raise VaultError("Remembered connections have an invalid size.")
                encrypted = handle.read(MAX_CIPHERTEXT + 1)
            if not 0 < len(encrypted) <= MAX_CIPHERTEXT:
                raise VaultError("Remembered connections have an invalid size.")
            plaintext = self._protector.unprotect(encrypted, self._entropy)
            if not isinstance(plaintext, bytes) or not 0 < len(plaintext) <= MAX_PLAINTEXT:
                raise VaultError("Remembered connections have an invalid size.")
            value = json.loads(plaintext)
            if (not isinstance(value, dict) or set(value) != {"version", "scope", "slots"}
                    or type(value["version"]) is not int or value["version"] != 1
                    or value["scope"] != self._scope or not isinstance(value["slots"], dict)
                    or set(value["slots"]) - SLOTS):
                raise VaultError("Remembered connections are invalid or belong to another workspace.")
            return {slot: self._payload(payload) for slot, payload in value["slots"].items()}
        except VaultError:
            raise
        except (OSError, ValueError, TypeError, RecursionError):
            raise VaultError("Remembered connections could not be unlocked. Reconnect or forget them.") from None

    def status(self):
        with self._lock:
            if not self.available:
                return {"available": False, "rememberedSlots": [], "error": "Secure remembering requires Windows."}
            try:
                return {"available": True, "rememberedSlots": sorted(self._read()), "error": ""}
            except VaultError as exc:
                return {"available": True, "rememberedSlots": [], "error": str(exc)}

    def load(self, slot):
        self._slot(slot)
        with self._lock:
            return self._read().get(slot)

    def _write(self, slots):
        self._require_available()
        temporary = None
        try:
            _safe_path(self.path)
            # This parent is the existing workspace location, never a separate secret home.
            if not self.path.parent.is_dir():
                raise VaultError("Create the workspace before remembering connections.")
            plaintext = json.dumps({"version": 1, "scope": self._scope, "slots": slots},
                                   sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
            if len(plaintext) > MAX_PLAINTEXT:
                raise VaultError("Remembered connections exceed their storage limit.")
            encrypted = self._protector.protect(plaintext, self._entropy)
            if not isinstance(encrypted, bytes) or not 0 < len(encrypted) <= MAX_CIPHERTEXT:
                raise VaultError("Windows returned an invalid protected connection.")
            with tempfile.NamedTemporaryFile(mode="wb", dir=self.path.parent,
                    prefix=".gekko2-credentials-", suffix=".tmp", delete=False) as handle:
                temporary = Path(handle.name)
                handle.write(encrypted)
                handle.flush()
                os.fsync(handle.fileno())
            _safe_path(self.path)
            os.replace(temporary, self.path)
        except VaultError:
            raise
        except (OSError, ValueError, TypeError):
            raise VaultError("Could not securely save remembered connections. Existing connections were preserved.") from None
        finally:
            if temporary is not None:
                try:
                    temporary.unlink(missing_ok=True)
                except OSError:
                    pass  # A failed cleanup contains ciphertext only; never mask the original failure.

    def save(self, slot, value):
        self._slot(slot)
        value = self._payload(value)
        with self._lock:
            slots = self._read()
            slots[slot] = value
            self._write(slots)

    def remove(self, slot):
        self._slot(slot)
        with self._lock:
            slots = self._read()
            if slot in slots:
                del slots[slot]
                if slots:
                    self._write(slots)
                else:
                    self.clear()

    def clear(self):
        """Explicitly forget every saved connection, including an unreadable vault."""
        with self._lock:
            try:
                _safe_path(self.path)
                self.path.unlink(missing_ok=True)
            except OSError:
                raise VaultError("Could not forget remembered connections. No credentials were changed.") from None
