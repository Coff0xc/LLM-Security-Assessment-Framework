"""A local, single-workspace memory vault with explicit purpose-bound consent.

Values remain in the operator's SQLite database while authorized. Expiry,
revocation and deletion prevent further retrieval through this vault and clear
the live value on the next vault operation. SQLite pages, WAL files and backups
may retain older data. This service makes no statement about other systems.
"""

from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4, UUID
import json
import os
import sqlite3
from unicodedata import category

from .core import _date, _text, _object

MAX_ENTRIES = 1000
MAX_VALUE_CHARS = 16384
MAX_AUDIT_EVENTS = 10000
MAX_EXPIRY_DAYS = 3660


class MemoryNotFound(ValueError):
    """No entry exists with the requested identifier."""


class MemoryConflict(ValueError):
    """The entry changed or no longer permits the requested mutation."""


def _now():
    return datetime.now(timezone.utc)


def _id(value):
    if type(value) is not str:
        raise ValueError("Memory id must be a canonical UUID")
    try:
        parsed = UUID(value)
    except (ValueError, AttributeError):
        raise ValueError("Memory id must be a canonical UUID") from None
    if str(parsed) != value:
        raise ValueError("Memory id must be a canonical UUID")
    return value


def _revision(value):
    if type(value) is not int or not 1 <= value <= 1_000_000_000:
        raise ValueError("expected_revision must be a positive integer")
    return value


def _pagination(limit, offset):
    if type(limit) is not int or not 1 <= limit <= 1000:
        raise ValueError("limit must be between 1 and 1000")
    if type(offset) is not int or not 0 <= offset <= MAX_AUDIT_EVENTS:
        raise ValueError("offset is outside the supported range")


def _validate_fact(payload, now):
    _object(
        payload,
        "memory",
        ("field", "value", "scope", "purpose", "expires_at", "consent"),
    )
    for name in ("field", "scope", "purpose"):
        _text(payload[name], "memory." + name)
    value = payload["value"]
    if (
        type(value) is not str
        or not value.strip()
        or len(value) > MAX_VALUE_CHARS
        or any(category(c) == "Cs" or c == "\x00" for c in value)
    ):
        raise ValueError(
            f"memory.value must be valid nonempty text, up to {MAX_VALUE_CHARS} characters"
        )
    if payload["consent"] is not True:
        raise ValueError("Explicit consent is required to store or update a memory")
    expiry = _date(payload["expires_at"], "memory.expires_at")
    if not now < expiry <= now + timedelta(days=MAX_EXPIRY_DAYS):
        raise ValueError("Memory expiry must be in the future, within ten years")
    return expiry.isoformat()


_METADATA = (
    "id,field,scope,purpose,expires_at,created_at,updated_at,consent_at,revision,status"
)
_METADATA_KEYS = _METADATA.split(",")


def _metadata(row):
    return dict(zip(_METADATA_KEYS, row))


def _cipher_for_key(key):
    if key is None:
        return None
    try:
        from cryptography.fernet import Fernet
    except ImportError:
        raise ValueError(
            "Memory encryption requires the protection dependencies"
        ) from None
    try:
        if not isinstance(key, (str, bytes)):
            raise ValueError()
        return Fernet(key.encode("ascii") if isinstance(key, str) else key)
    except (ValueError, UnicodeError, TypeError):
        raise ValueError("Invalid memory encryption key format") from None


_BINDING_FIELDS = ("id", "field", "scope", "purpose", "expires_at", "revision")
_KEY_MARKER = b"forgedan-memory-vault-key-v1"


def _seal_value(cipher, value, metadata):
    if cipher is None:
        return value
    bound = {key: metadata[key] for key in _BINDING_FIELDS}
    bound["value"] = value
    return cipher.encrypt(
        json.dumps(bound, ensure_ascii=False, sort_keys=True).encode("utf-8")
    ).decode("ascii")


def _open_value(cipher, stored, metadata):
    if cipher is None:
        return stored
    from cryptography.fernet import InvalidToken

    try:
        decoded = json.loads(cipher.decrypt(stored.encode("ascii")))
        if (
            not isinstance(decoded, dict)
            or not isinstance(decoded.get("value"), str)
            or any(decoded.get(key) != metadata[key] for key in _BINDING_FIELDS)
        ):
            raise ValueError()
        return decoded["value"]
    except (InvalidToken, ValueError, UnicodeError, AttributeError):
        raise MemoryConflict("Memory integrity verification failed") from None


class MemoryVault:
    """Manage explicitly authorized values for one operator-controlled workspace."""

    def __init__(self, path, *, key=None):
        self.path = Path(path).expanduser().resolve()
        self._cipher = _cipher_for_key(key)
        self._config_signature = None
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
            # Secure-delete can reduce residual data in SQLite database pages.
            # It cannot guarantee erasure of WAL, backups or storage media.
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript("""
                CREATE TABLE IF NOT EXISTS protection_memory (
                    id TEXT PRIMARY KEY,
                    field TEXT NOT NULL,
                    value TEXT,
                    scope TEXT NOT NULL,
                    purpose TEXT NOT NULL,
                    expires_at TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    consent_at TEXT NOT NULL,
                    revision INTEGER NOT NULL CHECK(revision > 0),
                    status TEXT NOT NULL CHECK(status IN ('active','expired','revoked')),
                    CHECK((status='active' AND value IS NOT NULL) OR
                          (status IN ('expired','revoked') AND value IS NULL))
                );
                CREATE INDEX IF NOT EXISTS protection_memory_expiry
                    ON protection_memory(status,expires_at);
                CREATE TABLE IF NOT EXISTS protection_memory_audit (
                    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    memory_id TEXT NOT NULL,
                    action TEXT NOT NULL,
                    revision INTEGER NOT NULL,
                    observed_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS protection_memory_config (
                    slot INTEGER PRIMARY KEY CHECK(slot=1),
                    mode TEXT NOT NULL CHECK(mode IN ('plaintext','fernet-v1')),
                    key_check TEXT NOT NULL
                );
            """)
        with self._transaction() as db:
            config = db.execute(
                "SELECT mode,key_check FROM protection_memory_config WHERE slot=1"
            ).fetchone()
            if config is None:
                active_count = db.execute(
                    "SELECT count(*) FROM protection_memory WHERE status='active'"
                ).fetchone()[0]
                if self._cipher is not None and active_count:
                    raise ValueError(
                        "Existing plaintext memory requires explicit migration before enabling encryption"
                    )
                config = self._new_config(self._cipher)
                db.execute("INSERT INTO protection_memory_config VALUES(1,?,?)", config)
            expected_mode, key_check = config
            if expected_mode == "plaintext" and self._cipher is not None:
                raise ValueError(
                    "Existing plaintext memory requires explicit migration before enabling encryption"
                )
            if expected_mode == "fernet-v1":
                if self._cipher is None:
                    raise ValueError("Encrypted memory requires its configured key")
                from cryptography.fernet import InvalidToken

                try:
                    if self._cipher.decrypt(key_check.encode("ascii")) != _KEY_MARKER:
                        raise InvalidToken()
                except (InvalidToken, ValueError, UnicodeError):
                    raise ValueError("Memory vault key does not match") from None
            self._config_signature = tuple(config)
            self._expire(db, _now().isoformat())

    @property
    def encryption(self):
        return self._config_signature[0]

    def verify_configuration(self):
        """Check readiness without returning values or changing memory state."""
        with self._connection() as db:
            current = db.execute(
                "SELECT mode,key_check FROM protection_memory_config WHERE slot=1"
            ).fetchone()
            if current != self._config_signature:
                raise MemoryConflict(
                    "Memory encryption configuration changed; reopen the vault"
                )
            db.execute("SELECT id FROM protection_memory LIMIT 1").fetchone()

    @staticmethod
    def _new_config(cipher):
        if cipher is None:
            return "plaintext", ""
        return "fernet-v1", cipher.encrypt(_KEY_MARKER).decode("ascii")

    @contextmanager
    def _connection(self):
        db = sqlite3.connect(str(self.path), timeout=10)
        try:
            db.execute("PRAGMA secure_delete=ON")
            yield db
        finally:
            db.close()

    @contextmanager
    def _transaction(self):
        # Serialize expiry, CAS checks, writes and audit so no request observes
        # a partially updated row or resurrects a concurrently revoked value.
        with self._connection() as db:
            with db:
                db.execute("BEGIN IMMEDIATE")
                if self._config_signature is not None:
                    current = db.execute(
                        "SELECT mode,key_check FROM protection_memory_config WHERE slot=1"
                    ).fetchone()
                    if current != self._config_signature:
                        raise MemoryConflict(
                            "Memory encryption configuration changed; reopen the vault"
                        )
                yield db

    def encrypt_or_rotate(self, new_key):
        """Explicit, transactional migration or key rotation while the service is stopped."""
        new_cipher = _cipher_for_key(new_key)
        if new_cipher is None:
            raise ValueError("A new encryption key is required")
        config = self._new_config(new_cipher)
        with self._transaction() as db:
            now = _now().isoformat()
            self._expire(db, now)
            rows = db.execute(
                f"SELECT {_METADATA},value FROM protection_memory WHERE status='active'"
            ).fetchall()
            for row in rows:
                metadata = _metadata(row[:-1])
                value = _open_value(self._cipher, row[-1], metadata)
                sealed = _seal_value(new_cipher, value, metadata)
                db.execute(
                    "UPDATE protection_memory SET value=? WHERE id=?",
                    (sealed, metadata["id"]),
                )
                self._audit(
                    db,
                    metadata["id"],
                    "encrypted" if self._cipher is None else "rekeyed",
                    metadata["revision"],
                    now,
                )
            db.execute(
                "UPDATE protection_memory_config SET mode=?,key_check=? WHERE slot=1",
                config,
            )
        self._cipher = new_cipher
        self._config_signature = config
        return {"encryption": config[0], "active_values_reencrypted": len(rows)}

    @staticmethod
    def _audit(db, identifier, action, revision, now):
        db.execute(
            "INSERT INTO protection_memory_audit(memory_id,action,revision,observed_at) VALUES(?,?,?,?)",
            (identifier, action, revision, now),
        )
        db.execute(
            """
            DELETE FROM protection_memory_audit WHERE event_id IN
            (SELECT event_id FROM protection_memory_audit ORDER BY event_id DESC LIMIT -1 OFFSET ?)
        """,
            (MAX_AUDIT_EVENTS,),
        )

    def _expire(self, db, now):
        # All stored timestamps have identical UTC offsets and ISO format.
        # Use datetime comparisons to handle optional fractional seconds.
        cutoff = _date(now, "now")
        rows = db.execute(
            "SELECT id,revision,expires_at FROM protection_memory WHERE status='active'"
        ).fetchall()
        for identifier, revision, expiry in rows:
            if _date(expiry, "expires_at") > cutoff:
                continue
            db.execute(
                """
                UPDATE protection_memory
                SET status='expired',value=NULL,revision=revision+1,updated_at=? WHERE id=?
            """,
                (now, identifier),
            )
            self._audit(db, identifier, "expired", revision + 1, now)

    @staticmethod
    def _lookup(db, identifier):
        row = db.execute(
            f"SELECT {_METADATA} FROM protection_memory WHERE id=?", (identifier,)
        ).fetchone()
        if row is None:
            raise MemoryNotFound("Memory entry not found")
        return _metadata(row)

    @staticmethod
    def _require_revision(metadata, expected_revision):
        if metadata["revision"] != expected_revision:
            raise MemoryConflict("Memory changed. Reload metadata before modifying it.")

    def create(self, payload):
        """Record a new fact with an explicit, bounded consent lifetime."""
        with self._transaction() as db:
            now = _now()
            timestamp = now.isoformat()
            expiry = _validate_fact(payload, now)
            self._expire(db, timestamp)
            if (
                db.execute("SELECT count(*) FROM protection_memory").fetchone()[0]
                < MAX_ENTRIES
            ):
                identifier = str(uuid4())
                metadata = {
                    **payload,
                    "id": identifier,
                    "expires_at": expiry,
                    "revision": 1,
                }
                stored_value = _seal_value(self._cipher, payload["value"], metadata)
                db.execute(
                    """
                    INSERT INTO protection_memory
                    (id,field,value,scope,purpose,expires_at,created_at,updated_at,consent_at,revision,status)
                    VALUES(?,?,?,?,?,?,?,?,?,1,'active')
                    """,
                    (
                        identifier,
                        payload["field"],
                        stored_value,
                        payload["scope"],
                        payload["purpose"],
                        expiry,
                        timestamp,
                        timestamp,
                        timestamp,
                    ),
                )
                self._audit(db, identifier, "created", 1, timestamp)
                return self._lookup(db, identifier)
        # A valid request can discover expired entries even when it cannot
        # allocate a new record. Commit their cleanup before reporting capacity.
        raise MemoryConflict(
            "Memory vault is full. Delete obsolete entries before adding another."
        )

    def update(self, identifier, payload, expected_revision):
        """Replace an active fact and explicitly renew its consent."""
        identifier, expected_revision = _id(identifier), _revision(expected_revision)
        deferred = None
        with self._transaction() as db:
            now = _now()
            timestamp = now.isoformat()
            expiry = _validate_fact(payload, now)
            self._expire(db, timestamp)
            try:
                metadata = self._lookup(db, identifier)
                self._require_revision(metadata, expected_revision)
                if metadata["status"] != "active":
                    raise MemoryConflict(
                        "Memory is no longer active. Create a newly authorized entry if needed."
                    )
            except (MemoryConflict, MemoryNotFound) as exc:
                # Persist expiry even when the requested mutation has become invalid.
                deferred = exc
            else:
                binding = {
                    **payload,
                    "id": identifier,
                    "expires_at": expiry,
                    "revision": expected_revision + 1,
                }
                stored_value = _seal_value(self._cipher, payload["value"], binding)
                cursor = db.execute(
                    """
                    UPDATE protection_memory SET field=?,value=?,scope=?,purpose=?,expires_at=?,
                        updated_at=?,consent_at=?,revision=revision+1
                    WHERE id=? AND revision=? AND status='active'
                """,
                    (
                        payload["field"],
                        stored_value,
                        payload["scope"],
                        payload["purpose"],
                        expiry,
                        timestamp,
                        timestamp,
                        identifier,
                        expected_revision,
                    ),
                )
                if cursor.rowcount != 1:
                    raise MemoryConflict("Memory revision changed.")
                self._audit(db, identifier, "updated", expected_revision + 1, timestamp)
                result = self._lookup(db, identifier)
        if deferred is not None:
            raise deferred
        return result

    def list_metadata(self, limit=100, offset=0):
        """Return only the metadata and effective consent state of bounded entries."""
        _pagination(limit, offset)
        with self._transaction() as db:
            self._expire(db, _now().isoformat())
            rows = db.execute(
                f"SELECT {_METADATA} FROM protection_memory ORDER BY created_at DESC,id DESC LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()
            return [_metadata(row) for row in rows]

    def retrieve(self, payload):
        """Request one value under exactly the consented scope and purpose."""
        _object(payload, "memory retrieval", ("id", "scope", "purpose"))
        identifier = _id(payload["id"])
        _text(payload["scope"], "memory.scope")
        _text(payload["purpose"], "memory.purpose")
        with self._transaction() as db:
            now = _now().isoformat()
            self._expire(db, now)
            result = {
                "id": identifier,
                "authorized": False,
                "observed_at": now,
                "state": "unknown",
            }
            try:
                metadata = self._lookup(db, identifier)
            except MemoryNotFound:
                return {**result, "reason": "Memory entry not found"}
            if (payload["scope"], payload["purpose"]) != (
                metadata["scope"],
                metadata["purpose"],
            ):
                self._audit(db, identifier, "denied", metadata["revision"], now)
                return {
                    **result,
                    "reason": "Requested use is outside the consented scope or purpose",
                }
            if metadata["status"] != "active":
                self._audit(db, identifier, "denied", metadata["revision"], now)
                return {
                    **result,
                    "state": "absent",
                    "metadata": metadata,
                    "reason": f"Memory is {metadata['status']}",
                }
            value = db.execute(
                "SELECT value FROM protection_memory WHERE id=? AND status='active'",
                (identifier,),
            ).fetchone()[0]
            try:
                value = _open_value(self._cipher, value, metadata)
            except MemoryConflict:
                self._audit(
                    db, identifier, "integrity_failed", metadata["revision"], now
                )
                return {**result, "reason": "Memory integrity verification failed"}
            # Opening a value can take time. Verify consent again at the point
            # of release while the same transaction still owns the entry.
            release_time = _now()
            now = release_time.isoformat()
            result["observed_at"] = now
            if _date(metadata["expires_at"], "expires_at") <= release_time:
                self._expire(db, now)
                metadata = self._lookup(db, identifier)
                self._audit(db, identifier, "denied", metadata["revision"], now)
                return {
                    **result,
                    "state": "absent",
                    "metadata": metadata,
                    "reason": "Memory is expired",
                }
            self._audit(db, identifier, "retrieved", metadata["revision"], now)
            return {
                **result,
                "authorized": True,
                "state": "present",
                "reason": "Current explicit consent covers this use",
                "metadata": metadata,
                "value": value,
            }

    def revoke(self, identifier, expected_revision):
        """Withdraw current consent, clearing the live value while retaining metadata."""
        return self._remove(identifier, expected_revision, delete=False)

    def delete(self, identifier, expected_revision):
        """Delete the entry from the live vault."""
        return self._remove(identifier, expected_revision, delete=True)

    def _remove(self, identifier, expected_revision, *, delete):
        identifier, expected_revision = _id(identifier), _revision(expected_revision)
        deferred = None
        with self._transaction() as db:
            now = _now().isoformat()
            self._expire(db, now)
            try:
                metadata = self._lookup(db, identifier)
                self._require_revision(metadata, expected_revision)
                if metadata["status"] != "active" and not delete:
                    raise MemoryConflict("Memory is no longer active")
            except (MemoryNotFound, MemoryConflict) as exc:
                deferred = exc
            else:
                if delete:
                    cursor = db.execute(
                        "DELETE FROM protection_memory WHERE id=? AND revision=?",
                        (identifier, expected_revision),
                    )
                else:
                    cursor = db.execute(
                        """
                        UPDATE protection_memory
                        SET status='revoked',value=NULL,revision=revision+1,updated_at=?
                        WHERE id=? AND revision=? AND status='active'
                    """,
                        (now, identifier, expected_revision),
                    )
                if cursor.rowcount != 1:
                    raise MemoryConflict("Memory revision changed.")
                self._audit(
                    db,
                    identifier,
                    "deleted" if delete else "revoked",
                    expected_revision + 1,
                    now,
                )
                result = (
                    {"id": identifier, "deleted": True}
                    if delete
                    else self._lookup(db, identifier)
                )
        if deferred is not None:
            raise deferred
        return result

    def audit(self, limit=100, offset=0):
        """Return bounded lifecycle/access records without stored values or descriptive fields."""
        _pagination(limit, offset)
        with self._transaction() as db:
            self._expire(db, _now().isoformat())
            rows = db.execute(
                """
                SELECT memory_id,action,revision,observed_at FROM protection_memory_audit
                ORDER BY event_id DESC LIMIT ? OFFSET ?
            """,
                (limit, offset),
            ).fetchall()
            return [
                dict(zip(("id", "action", "revision", "observed_at"), row))
                for row in rows
            ]
