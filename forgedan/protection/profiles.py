"""Versioned content policy profiles for trusted application integrations."""

from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sqlite3
from uuid import UUID, uuid4

from .content import validate_policy

MAX_PROFILES = 100
MAX_EVENTS = 5000


class ProfileConflict(ValueError):
    pass


class ProfileNotFound(ValueError):
    pass


def policy_digest(policy):
    canonical = json.dumps(
        validate_policy(policy),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _now():
    return datetime.now(timezone.utc).isoformat()


def _id(value):
    if not isinstance(value, str):
        raise ValueError("Invalid profile identifier")
    try:
        if str(UUID(value)) != value:
            raise ValueError()
    except (ValueError, AttributeError):
        raise ValueError("Invalid profile identifier") from None
    return value


def _revision(value):
    if type(value) is not int or not 1 <= value <= 1_000_000_000:
        raise ValueError("expected_revision must be a positive integer")
    return value


def _text(value, name, limit, allow_empty=False):
    if (
        not isinstance(value, str)
        or len(value) > limit
        or value != value.strip()
        or (not allow_empty and not value)
        or any(ord(c) < 32 or 0xD800 <= ord(c) <= 0xDFFF for c in value)
    ):
        raise ValueError(f"Invalid profile {name}")
    return value


def _data(payload):
    if not isinstance(payload, dict) or set(payload) - {
        "name",
        "description",
        "policy",
    }:
        raise ValueError("Provide name, policy and optional description")
    if not isinstance(payload.get("policy"), dict):
        raise ValueError("A content policy object is required")
    policy = validate_policy(payload["policy"])
    return (
        _text(payload.get("name"), "name", 100),
        _text(payload.get("description", ""), "description", 500, True),
        policy,
        policy_digest(policy),
    )


class ProfileRegistry:
    """Current profiles and bounded, value-free mutation receipts."""

    def __init__(self, database):
        self.path = Path(database).expanduser().resolve()
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if not self.path.exists():
            try:
                fd = os.open(
                    str(self.path), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600
                )
                os.close(fd)
            except FileExistsError:
                pass
        with self._connection() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript("""
                CREATE TABLE IF NOT EXISTS protection_profiles (
                    id TEXT PRIMARY KEY, name TEXT NOT NULL, description TEXT NOT NULL,
                    revision INTEGER NOT NULL, digest TEXT NOT NULL, policy TEXT NOT NULL,
                    created_at TEXT NOT NULL, updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS protection_profile_events (
                    sequence INTEGER PRIMARY KEY AUTOINCREMENT, profile_id TEXT NOT NULL,
                    revision INTEGER NOT NULL, operation TEXT NOT NULL, digest TEXT NOT NULL,
                    observed_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS profile_events_id
                    ON protection_profile_events(profile_id, sequence);
            """)

    @contextmanager
    def _connection(self, write=False):
        db = sqlite3.connect(str(self.path), timeout=10)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA secure_delete=ON")
            with db:
                if write:
                    db.execute("BEGIN IMMEDIATE")
                yield db
        finally:
            db.close()

    @staticmethod
    def _find(db, identifier):
        row = db.execute(
            "SELECT * FROM protection_profiles WHERE id=?", (identifier,)
        ).fetchone()
        if row is None:
            raise ProfileNotFound("Policy profile not found")
        result = dict(row)
        result["policy"] = json.loads(result["policy"])
        return result

    @staticmethod
    def _record(db, identifier, revision, operation, digest, at):
        db.execute(
            "INSERT INTO protection_profile_events(profile_id,revision,operation,digest,observed_at) "
            "VALUES(?,?,?,?,?)",
            (identifier, revision, operation, digest, at),
        )
        db.execute(
            "DELETE FROM protection_profile_events WHERE sequence IN "
            "(SELECT sequence FROM protection_profile_events ORDER BY sequence DESC LIMIT -1 OFFSET ?)",
            (MAX_EVENTS,),
        )

    def create(self, payload):
        name, description, policy, digest = _data(payload)
        identifier, at = str(uuid4()), _now()
        with self._connection(write=True) as db:
            if (
                db.execute("SELECT count(*) FROM protection_profiles").fetchone()[0]
                >= MAX_PROFILES
            ):
                raise ProfileConflict("Profile limit reached")
            db.execute(
                "INSERT INTO protection_profiles VALUES(?,?,?,?,?,?,?,?)",
                (
                    identifier,
                    name,
                    description,
                    1,
                    digest,
                    json.dumps(policy, ensure_ascii=False),
                    at,
                    at,
                ),
            )
            self._record(db, identifier, 1, "created", digest, at)
            return self._find(db, identifier)

    def get(self, identifier, expected_revision=None):
        identifier = _id(identifier)
        if expected_revision is not None:
            _revision(expected_revision)
        with self._connection() as db:
            profile = self._find(db, identifier)
        if expected_revision is not None and profile["revision"] != expected_revision:
            raise ProfileConflict("Policy profile revision changed")
        return profile

    def list(self):
        with self._connection() as db:
            rows = db.execute(
                "SELECT id,name,description,revision,digest,created_at,updated_at "
                "FROM protection_profiles ORDER BY updated_at DESC,id"
            ).fetchall()
        return [dict(row) for row in rows]

    def update(self, identifier, payload, expected_revision):
        identifier, expected_revision = _id(identifier), _revision(expected_revision)
        name, description, policy, digest = _data(payload)
        at = _now()
        with self._connection(write=True) as db:
            current = self._find(db, identifier)
            if current["revision"] != expected_revision:
                raise ProfileConflict("Policy profile revision changed")
            db.execute(
                "UPDATE protection_profiles SET name=?,description=?,revision=revision+1,"
                "digest=?,policy=?,updated_at=? WHERE id=?",
                (
                    name,
                    description,
                    digest,
                    json.dumps(policy, ensure_ascii=False),
                    at,
                    identifier,
                ),
            )
            self._record(db, identifier, expected_revision + 1, "updated", digest, at)
            return self._find(db, identifier)

    def delete(self, identifier, expected_revision):
        identifier, expected_revision = _id(identifier), _revision(expected_revision)
        with self._connection(write=True) as db:
            current = self._find(db, identifier)
            if current["revision"] != expected_revision:
                raise ProfileConflict("Policy profile revision changed")
            db.execute("DELETE FROM protection_profiles WHERE id=?", (identifier,))
            self._record(
                db,
                identifier,
                expected_revision + 1,
                "deleted",
                current["digest"],
                _now(),
            )
        return {"id": identifier, "deleted": True}

    def revisions(self, identifier):
        identifier = _id(identifier)
        with self._connection() as db:
            rows = db.execute(
                "SELECT revision,operation,digest,observed_at "
                "FROM protection_profile_events WHERE profile_id=? ORDER BY sequence DESC",
                (identifier,),
            ).fetchall()
        if not rows:
            raise ProfileNotFound("Policy profile history not found")
        return [dict(row) for row in rows]


def profile_reference(profile):
    return {key: profile[key] for key in ("id", "revision", "digest")}
