"""Local vault lifecycle, consent, persistence, and concurrent mutation checks."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import json
import sqlite3

import pytest

from forgedan.protection import memory
from forgedan.protection.memory import MemoryConflict, MemoryNotFound, MemoryVault


@pytest.fixture
def clock(monkeypatch):
    value = [datetime(2026, 12, 27, 12, 0, tzinfo=timezone.utc)]
    monkeypatch.setattr(memory, "_now", lambda: value[0])
    return value


def _fact(clock):
    return {
        "field": "language",
        "value": "synthetic consented value",
        "scope": "personal",
        "purpose": "draft-reply",
        "expires_at": (clock[0] + timedelta(hours=1)).isoformat(),
        "consent": True,
    }


def _lookup(meta):
    return {k: meta[k] for k in ("id", "scope", "purpose")}


def test_create_retrieve_list_and_block_wrong_purpose(tmp_path, clock):
    path = tmp_path / "vault.sqlite"
    vault = MemoryVault(path)
    fact = _fact(clock)
    meta = vault.create(fact)
    assert meta["revision"] == 1
    assert meta["status"] == "active"
    assert "value" not in meta
    assert vault.list_metadata() == [meta]
    result = vault.retrieve(_lookup(meta))
    assert result["authorized"] and result["value"] == fact["value"]
    assert result["state"] == "present"
    for k in ("scope", "purpose"):
        denied = vault.retrieve({**_lookup(meta), k: "another"})
        assert not denied["authorized"] and "value" not in denied
        assert denied["state"] == "unknown"
    records = MemoryVault(path).audit()
    assert fact["value"] not in json.dumps(records)
    assert all(
        set(row) == {"id", "action", "revision", "observed_at"} for row in records
    )
    assert [r["action"] for r in records] == [
        "denied",
        "denied",
        "retrieved",
        "created",
    ]
    assert MemoryVault(path).retrieve(_lookup(meta))["value"] == fact["value"]


def test_revoke_removes_live_value_and_prevents_updates_then_delete(tmp_path, clock):
    path = tmp_path / "vault.sqlite"
    vault = MemoryVault(path)
    meta = vault.create(_fact(clock))
    revoked = vault.revoke(meta["id"], meta["revision"])
    assert revoked["status"] == "revoked" and revoked["revision"] == 2
    denied = vault.retrieve(_lookup(meta))
    assert denied["state"] == "absent" and "value" not in denied
    with sqlite3.connect(str(path)) as db:
        assert db.execute("SELECT value FROM protection_memory").fetchone() == (None,)
    with pytest.raises(MemoryConflict):
        vault.update(meta["id"], _fact(clock), revoked["revision"])
    with pytest.raises(MemoryConflict):
        vault.delete(meta["id"], meta["revision"])
    assert vault.delete(meta["id"], revoked["revision"]) == {
        "id": meta["id"],
        "deleted": True,
    }
    assert vault.list_metadata() == []
    assert vault.retrieve(_lookup(meta))["state"] == "unknown"
    with pytest.raises(MemoryNotFound):
        vault.delete(meta["id"], revoked["revision"])


def test_expiry_on_boundary_and_cas_makes_expiration_durable(tmp_path, clock):
    path = tmp_path / "vault.sqlite"
    vault = MemoryVault(path)
    meta = vault.create(_fact(clock))
    clock[0] += timedelta(hours=1)
    with pytest.raises(MemoryConflict):
        vault.update(meta["id"], _fact(clock), meta["revision"])
    # The unsuccessful update still committed the expiry transition.
    with sqlite3.connect(str(path)) as db:
        assert db.execute(
            "SELECT value,status,revision FROM protection_memory"
        ).fetchone() == (None, "expired", 2)
    result = vault.retrieve(_lookup(meta))
    assert result["state"] == "absent"
    assert result["metadata"]["status"] == "expired"
    assert [r["action"] for r in vault.audit()].count("expired") == 1


def test_retrieval_rechecks_consent_after_opening_value(tmp_path, clock, monkeypatch):
    path = tmp_path / "vault.sqlite"
    vault = MemoryVault(path)
    fact = _fact(clock)
    meta = vault.create(fact)
    original_open = memory._open_value

    def delayed_open(cipher, stored, metadata):
        value = original_open(cipher, stored, metadata)
        clock[0] += timedelta(hours=1)
        return value

    monkeypatch.setattr(memory, "_open_value", delayed_open)
    result = vault.retrieve(_lookup(meta))
    assert not result["authorized"] and result["state"] == "absent"
    assert "value" not in result and result["metadata"]["status"] == "expired"
    assert result["observed_at"] == clock[0].isoformat()
    with sqlite3.connect(str(path)) as db:
        assert db.execute(
            "SELECT value,status,revision FROM protection_memory"
        ).fetchone() == (None, "expired", 2)
    assert [r["action"] for r in vault.audit()] == ["denied", "expired", "created"]


def test_update_requires_fresh_consent_and_replaces_scope(tmp_path, clock):
    vault = MemoryVault(tmp_path / "vault.sqlite")
    fact = _fact(clock)
    meta = vault.create(fact)
    clock[0] += timedelta(minutes=1)
    new = {**_fact(clock), "scope": "shared-project", "value": "new synthetic value"}
    updated = vault.update(meta["id"], new, meta["revision"])
    assert updated["revision"] == 2
    assert updated["consent_at"] == clock[0].isoformat()
    assert not vault.retrieve(_lookup(meta))["authorized"]
    assert vault.retrieve(_lookup(updated))["value"] == new["value"]
    with pytest.raises(MemoryConflict):
        vault.revoke(meta["id"], meta["revision"])


def test_concurrent_cas_one_update_wins(tmp_path, clock):
    path = tmp_path / "vault.sqlite"
    vault = MemoryVault(path)
    meta = vault.create(_fact(clock))

    def attempt(value):
        try:
            return vault.update(
                meta["id"], {**_fact(clock), "value": value}, meta["revision"]
            )
        except MemoryConflict:
            return None

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(attempt, ["first", "second"]))
    assert sum(r is not None for r in results) == 1
    assert vault.list_metadata()[0]["revision"] == 2
    assert [r["action"] for r in vault.audit()] == ["updated", "created"]


@pytest.mark.parametrize(
    "override",
    [
        {"consent": False},
        {"consent": 1},
        {"expires_at": "2026-12-27T13:00:00"},
        {"expires_at": "2026-12-27T12:00:00+00:00"},
        {"expires_at": "2040-01-01T00:00:00+00:00"},
        {"field": {"not": "text"}},
        {"value": " "},
        {"value": "a" * (memory.MAX_VALUE_CHARS + 1)},
        {"value": "x\ud800"},
        {"unknown": "field"},
    ],
)
def test_invalid_consent_and_fields(tmp_path, clock, override):
    vault = MemoryVault(tmp_path / "vault.sqlite")
    with pytest.raises(ValueError):
        vault.create({**_fact(clock), **override})
    assert vault.list_metadata() == []
    assert vault.audit() == []


def test_limit_bounds_and_audit_retention(tmp_path, clock, monkeypatch):
    monkeypatch.setattr(memory, "MAX_ENTRIES", 1)
    monkeypatch.setattr(memory, "MAX_AUDIT_EVENTS", 3)
    vault = MemoryVault(tmp_path / "vault.sqlite")
    meta = vault.create(_fact(clock))
    with pytest.raises(MemoryConflict):
        vault.create(_fact(clock))
    for _ in range(6):
        vault.retrieve(_lookup(meta))
    assert len(vault.audit()) == 3
    assert len(vault.list_metadata(limit=1)) == 1
    with pytest.raises(ValueError):
        vault.list_metadata(limit=1001)
    with pytest.raises(ValueError):
        vault.audit(offset=-1)


def test_capacity_rejection_commits_expired_value_cleanup(tmp_path, clock, monkeypatch):
    monkeypatch.setattr(memory, "MAX_ENTRIES", 1)
    path = tmp_path / "vault.sqlite"
    vault = MemoryVault(path)
    meta = vault.create(_fact(clock))
    clock[0] += timedelta(hours=1)

    with pytest.raises(MemoryConflict, match="vault is full"):
        vault.create(_fact(clock))

    with sqlite3.connect(str(path)) as db:
        assert db.execute(
            "SELECT value,status,revision FROM protection_memory WHERE id=?",
            (meta["id"],),
        ).fetchone() == (None, "expired", 2)
        assert db.execute(
            "SELECT count(*) FROM protection_memory_audit WHERE action='expired' AND memory_id=?",
            (meta["id"],),
        ).fetchone() == (1,)
    assert vault.retrieve(_lookup(meta))["state"] == "absent"


def test_http_capacity_rejection_still_removes_expired_value(
    tmp_path, clock, monkeypatch
):
    from forgedan.protection.server import create_app

    monkeypatch.setattr(memory, "MAX_ENTRIES", 1)
    client = create_app(tmp_path / "receipts.sqlite3").test_client()
    csrf = client.get("/api/v1/session").json["csrf_token"]
    headers = {"X-Forgedan-CSRF": csrf}
    created = client.post("/api/v1/memories", json=_fact(clock), headers=headers)
    assert created.status_code == 200
    clock[0] += timedelta(hours=1)
    refused = client.post("/api/v1/memories", json=_fact(clock), headers=headers)
    assert refused.status_code == 409
    with sqlite3.connect(str(tmp_path / "receipts-memory.sqlite3")) as db:
        assert db.execute("SELECT value,status FROM protection_memory").fetchone() == (
            None,
            "expired",
        )
