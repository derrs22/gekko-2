"""Disposable fake/Windows credentials only; never use owner vaults or providers."""
import hashlib
import hmac
import json
import os
import secrets
import shutil

import pytest

from gekko2.local_credentials import CredentialVault, MAX_CIPHERTEXT, VaultError


class FakeProtector:
    """Authenticated reversible test bytes, not a production encryption option."""
    def protect(self, value, entropy):
        content = bytes(byte ^ 0xA5 for byte in value)
        return hmac.digest(entropy, content, "sha256") + content

    def unprotect(self, value, entropy):
        if not hmac.compare_digest(value[:32], hmac.digest(entropy, value[32:], "sha256")):
            raise OSError("Injected unlock failure")
        return bytes(byte ^ 0xA5 for byte in value[32:])


def vault(tmp_path):
    db = tmp_path / "paper.db"
    db.touch()
    return CredentialVault(db, protector=FakeProtector())


def test_opt_in_round_trip_each_slot_replacement_and_independent_revocation(tmp_path):
    saved = vault(tmp_path)
    assert saved.available and not saved.path.exists()
    assert saved.status() == {"available": True, "rememberedSlots": [], "error": ""}
    assert saved.load("ai:owl") is None and not saved.path.exists()
    account = {"key": "dummy-user-key", "model": "provider/user-model", "billingMode": "paid", "paidConfirmed": True}
    saved.save("ai:owl", account)
    for agent in ("gekko", "hawk", "beaver", "octopus"):
        saved.save("ai:" + agent, {"key": "dummy-" + agent, "freeConfirmed": True})
    for provider in ("openbb", "alpaca", "finnhub"):
        saved.save("research:" + provider, {"key": "dummy-" + provider, "confirmed": True})
    saved.save("alpaca-history", {"key": "dummy-alpaca-key", "secret": "dummy-alpaca-secret", "confirmed": True})
    reopened = CredentialVault(tmp_path / "paper.db", protector=FakeProtector())
    assert reopened.load("ai:owl") == account
    reopened.load("ai:owl")["key"] = "changed-return-value"
    assert reopened.load("ai:owl") == account
    reopened.save("ai:owl", {**account, "key": "replacement-key"})
    assert reopened.load("ai:owl")["key"] == "replacement-key"
    assert len(reopened.status()["rememberedSlots"]) == 9
    status_text = json.dumps(reopened.status())
    assert "dummy-user-key" not in status_text and "secret" not in status_text
    assert b"replacement-key" not in reopened.path.read_bytes()
    assert b"dummy-alpaca-secret" not in reopened.path.read_bytes()
    for slot in reopened.status()["rememberedSlots"]:
        reopened.remove(slot)
    assert not reopened.path.exists()
    assert reopened.load("ai:owl") is None


def test_copied_vault_cannot_restore_in_another_database_scope(tmp_path):
    source = vault(tmp_path)
    source.save("ai:owl", {"key": "disposable"})
    destination = CredentialVault(tmp_path / "other.db", protector=FakeProtector())
    shutil.copyfile(source.path, destination.path)
    with pytest.raises(VaultError, match="could not be unlocked"):
        destination.load("ai:owl")
    assert destination.status()["rememberedSlots"] == []
    assert destination.status()["error"]
    assert source.load("ai:owl") == {"key": "disposable"}


def test_namespaces_separate_two_workspace_memberships_in_one_database(tmp_path):
    first = CredentialVault(tmp_path / "paper.db", namespace="workspace:owner", protector=FakeProtector())
    second = CredentialVault(tmp_path / "paper.db", namespace="workspace:friend", protector=FakeProtector())
    default = CredentialVault(tmp_path / "paper.db", protector=FakeProtector())
    assert len({first.path, second.path, default.path}) == 3
    first.save("ai:owl", {"key": "first-member-dummy-key"})
    second.save("ai:owl", {"key": "second-member-dummy-key"})
    assert first.load("ai:owl")["key"] == "first-member-dummy-key"
    assert second.load("ai:owl")["key"] == "second-member-dummy-key"
    assert default.load("ai:owl") is None
    shutil.copyfile(first.path, second.path)
    with pytest.raises(VaultError):
        second.load("ai:owl")
    first.clear()
    assert second.path.exists()
    second.clear()
    for invalid in ([], 1, "x" * 513):
        with pytest.raises(VaultError, match="namespace"):
            CredentialVault(tmp_path / "paper.db", namespace=invalid, protector=FakeProtector())


@pytest.mark.parametrize("content", [b"", b"not DPAPI data", b"x" * (MAX_CIPHERTEXT + 1)],
                         ids=["empty", "invalid", "oversized"])
def test_corrupt_vault_fails_closed_preserves_bytes_and_can_be_explicitly_forgotten(tmp_path, content):
    saved = vault(tmp_path)
    saved.path.write_bytes(content)
    with pytest.raises(VaultError):
        saved.load("alpaca-history")
    with pytest.raises(VaultError):
        saved.save("ai:owl", {"key": "new-key-must-not-replace-unreadable-vault"})
    assert saved.path.read_bytes() == content
    assert saved.status()["rememberedSlots"] == [] and saved.status()["error"]
    saved.clear()
    assert not saved.path.exists()


@pytest.mark.parametrize("content", [
    {"version": True, "scope": "SCOPE", "slots": {}},
    {"version": 1, "scope": "different-scope", "slots": {}},
    {"version": 1, "scope": "SCOPE", "slots": {"arbitrary": {"key": "dummy"}}},
    {"version": 1, "scope": "SCOPE", "slots": {"ai:owl": {"key": ["nested"]}}},
    {"version": 1, "scope": "SCOPE", "slots": {}, "extra": "unsupported"},
])
def test_authenticated_invalid_documents_do_not_restore(tmp_path, content):
    saved = vault(tmp_path)
    if content["scope"] == "SCOPE":
        content["scope"] = saved._scope
    saved.path.write_bytes(saved._protector.protect(json.dumps(content).encode(), saved._entropy))
    with pytest.raises(VaultError):
        saved.load("ai:owl")


def test_unknown_slots_invalid_payloads_and_size_limits_never_write_plaintext(tmp_path):
    saved = vault(tmp_path)
    for slot in ("../other", "alpaca", "ai:sixth", None, []):
        with pytest.raises(VaultError):
            saved.save(slot, {"key": "dummy"})
    for payload in ({}, {"key": ["dummy"]}, {"key": None}, {"key": 42}, {"x": "x" * 2049}, {"k" * 65: True}):
        with pytest.raises(VaultError):
            saved.save("ai:owl", payload)
    assert not saved.path.exists()
    with pytest.raises(VaultError, match="storage limit"):
        saved.save("ai:owl", {"value" + str(index): "x" * 2048 for index in range(12)})
    assert not saved.path.exists() and not list(tmp_path.glob(".gekko2-credentials-*"))


def test_atomic_failure_preserves_old_credentials_and_removes_encrypted_temporary(tmp_path, monkeypatch):
    saved = vault(tmp_path)
    saved.save("ai:owl", {"key": "old-disposable-key"})
    previous = saved.path.read_bytes()

    def fail_replace(source, destination):
        assert b"new-secret-must-not-leak" not in source.read_bytes()
        assert destination == saved.path
        raise OSError("secret text must not escape native errors")

    monkeypatch.setattr(os, "replace", fail_replace)
    with pytest.raises(VaultError, match="Existing connections were preserved") as error:
        saved.save("ai:owl", {"key": "new-secret-must-not-leak"})
    assert "secret text" not in str(error.value)
    assert saved.path.read_bytes() == previous
    assert saved.load("ai:owl") == {"key": "old-disposable-key"}
    assert not list(tmp_path.glob(".gekko2-credentials-*"))


def test_unavailable_protection_has_no_plaintext_fallback(tmp_path, monkeypatch):
    import gekko2.local_credentials as module

    class Unavailable:
        def __init__(self):
            raise OSError("not installed")

    monkeypatch.setattr(module, "_DPAPI", Unavailable)
    saved = CredentialVault(tmp_path / "paper.db")
    assert saved.available is False and saved.status()["rememberedSlots"] == []
    for operation in (lambda: saved.load("ai:owl"), lambda: saved.save("ai:owl", {"key": "dummy"})):
        with pytest.raises(VaultError, match="unavailable"):
            operation()
    assert not saved.path.exists()


def test_paths_refuse_directories_memory_and_linked_database_or_vault(tmp_path):
    with pytest.raises(VaultError, match="file-backed"):
        CredentialVault(":memory:", protector=FakeProtector())
    with pytest.raises(VaultError, match="regular file"):
        CredentialVault(tmp_path, protector=FakeProtector())
    saved = vault(tmp_path)
    target = tmp_path / "target"
    target.write_bytes(b"leave untouched")
    saved.path.mkdir()
    with pytest.raises(VaultError, match="regular file"):
        saved.save("ai:owl", {"key": "dummy"})
    saved.path.rmdir()
    try:
        saved.path.symlink_to(target)
    except OSError:
        pytest.skip("Windows symlinks require developer mode or elevation")
    with pytest.raises(VaultError, match="links or junctions"):
        saved.load("ai:owl")
    with pytest.raises(VaultError, match="links or junctions"):
        saved.clear()
    assert target.read_bytes() == b"leave untouched"
    saved.path.unlink()
    linked_db = tmp_path / "linked.db"
    linked_db.symlink_to(target)
    with pytest.raises(VaultError, match="links or junctions"):
        CredentialVault(linked_db, protector=FakeProtector())
    parent = tmp_path / "real-parent"
    parent.mkdir()
    linked_parent = tmp_path / "linked-parent"
    linked_parent.symlink_to(parent, target_is_directory=True)
    with pytest.raises(VaultError, match="links or junctions"):
        CredentialVault(linked_parent / "paper.db", protector=FakeProtector())


@pytest.mark.skipif(os.name != "nt", reason="Windows current-user DPAPI")
def test_real_windows_dpapi_disposable_round_trip_scope_and_tamper(tmp_path):
    saved = CredentialVault(tmp_path / "disposable.db")
    assert saved.available
    key = "disposable-not-a-provider-key-" + secrets.token_hex(24)
    saved.save("alpaca-history", {"key": key, "secret": "dummy-secret", "confirmed": True})
    assert key.encode() not in saved.path.read_bytes()
    reopened = CredentialVault(tmp_path / "disposable.db")
    assert reopened.load("alpaca-history") == {"key": key, "secret": "dummy-secret", "confirmed": True}
    other = CredentialVault(tmp_path / "different.db")
    shutil.copyfile(saved.path, other.path)
    with pytest.raises(VaultError):
        other.load("alpaca-history")
    corrupted = bytearray(saved.path.read_bytes())
    corrupted[len(corrupted) // 2] ^= 1
    saved.path.write_bytes(corrupted)
    with pytest.raises(VaultError):
        reopened.load("alpaca-history")
    reopened.clear()
    other.clear()
    assert not reopened.path.exists() and not other.path.exists()
