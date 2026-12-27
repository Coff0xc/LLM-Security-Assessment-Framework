from datetime import datetime, timedelta, timezone
import sqlite3

from cryptography.fernet import Fernet
import pytest

from forgedan.protection.memory import MemoryVault, MemoryConflict


def _fact(value):
    return {
        "field": "preference",
        "value": value,
        "scope": "project-A",
        "purpose": "draft",
        "expires_at": (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(),
        "consent": True,
    }


def _read(vault, identifier):
    return vault.retrieve({"id": identifier, "scope": "project-A", "purpose": "draft"})


def test_encrypted_value_binding_and_reopen(tmp_path):
    path = tmp_path / "memory.sqlite"
    key = Fernet.generate_key()
    vault = MemoryVault(path, key=key)
    first = vault.create(_fact("synthetic private value A"))
    second = vault.create(_fact("synthetic private value B"))
    with sqlite3.connect(path) as db:
        stored = db.execute(
            "SELECT value FROM protection_memory WHERE id=?", (first["id"],)
        ).fetchone()[0]
        assert "synthetic private value A" not in stored
        db.execute(
            "UPDATE protection_memory SET value=? WHERE id=?", (stored, second["id"])
        )
    assert _read(vault, first["id"])["value"] == "synthetic private value A"
    invalid = _read(vault, second["id"])
    assert (
        invalid["state"] == "unknown"
        and not invalid["authorized"]
        and "value" not in invalid
    )
    assert MemoryVault(path, key=key).encryption == "fernet-v1"
    with pytest.raises(ValueError):
        MemoryVault(path)
    with pytest.raises(ValueError):
        MemoryVault(path, key=Fernet.generate_key())
    updated = vault.update(first["id"], _fact("synthetic revised"), first["revision"])
    assert _read(vault, updated["id"])["value"] == "synthetic revised"
    assert vault.revoke(updated["id"], updated["revision"])["status"] == "revoked"


def test_explicit_plaintext_migration_and_key_rotation(tmp_path):
    path = tmp_path / "memory.sqlite"
    old = MemoryVault(path)
    record = old.create(_fact("synthetic preference"))
    observer = MemoryVault(path)
    key = Fernet.generate_key()
    with pytest.raises(ValueError):
        MemoryVault(path, key=key)
    assert old.encrypt_or_rotate(key)["active_values_reencrypted"] == 1
    assert _read(old, record["id"])["value"] == "synthetic preference"
    with pytest.raises(MemoryConflict):
        _read(observer, record["id"])
    new = Fernet.generate_key()
    assert old.encrypt_or_rotate(new)["active_values_reencrypted"] == 1
    with pytest.raises(ValueError):
        MemoryVault(path, key=key)
    assert (
        _read(MemoryVault(path, key=new), record["id"])["value"]
        == "synthetic preference"
    )
