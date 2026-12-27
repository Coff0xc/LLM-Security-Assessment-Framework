"""Consent-scoped, local labeled feedback and reproducible quality snapshots.

Human-supplied labels must be explicitly approved. No inspection result writes
feedback implicitly. Development and holdout partitions are immutable; the
registry records its own first holdout exposure, not statistical independence.
"""

from contextlib import closing, contextmanager
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import unicodedata
from uuid import UUID, uuid4

from .content import _CONTENT_KINDS, _SOURCE_TYPES, validate_policy
from .core import _date
from .memory import _cipher_for_key
from . import quality as quality_module
from .profiles import policy_digest
from .quality import evaluate_content_quality
from .quality_cycle import _review_report, normalize_quality_report

MAX_CASES = 1000
MAX_BATCH_CASES = 100
MAX_SNAPSHOT_CASES = 500
MAX_SNAPSHOTS = 100
MAX_RUNS = 500
MAX_TEXT_CHARS = 4096
MAX_CORPUS_BYTES = 2 * 1024 * 1024
MAX_CONSENT_DAYS = 90
_PARTITIONS = ("development", "holdout")
_REASONS = (
    "baseline",
    "missed_detection",
    "false_positive",
    "wrong_category",
    "literal_leak",
    "coverage",
)
_MARKER = b"forgedan-feedback-v1"
_ACTIVE = ("pending", "approved")
_CASE_FIELDS = (
    "id",
    "revision",
    "status",
    "split",
    "provenance",
    "language",
    "source",
    "reason",
    "created_at",
    "updated_at",
    "expires_at",
    "holdout_exposed",
)


class FeedbackConflict(ValueError):
    """The record changed or cannot permit the requested action."""


class FeedbackNotFound(ValueError):
    """The requested local feedback object does not exist."""


def _now():
    return datetime.now(timezone.utc)


def _id(value):
    if not isinstance(value, str):
        raise ValueError("Expected a feedback UUID")
    try:
        if str(UUID(value)) != value:
            raise ValueError()
    except (ValueError, AttributeError):
        raise ValueError("Expected a feedback UUID") from None
    return value


def _revision(value):
    if type(value) is not int or not 1 <= value <= 1_000_000_000:
        raise ValueError("Expected a positive feedback revision")
    return value


def _split(value):
    if value not in _PARTITIONS:
        raise ValueError("Select the development or holdout partition")
    return value


def _page(limit, offset):
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("Feedback limit must be 1–100")
    if type(offset) is not int or not 0 <= offset <= MAX_CASES:
        raise ValueError("Feedback offset is out of range")


def _canonical(value):
    return json.dumps(
        value, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False
    )


def _digest(value):
    return hashlib.sha256(_canonical(value).encode("ascii")).hexdigest()


def _validate_payload(payload, now, encryption):
    required = {
        "split",
        "provenance",
        "retain_text",
        "language",
        "text",
        "expected_kinds",
        "protected_literals",
    }
    allowed = required | {"source", "reason", "consent", "expires_at"}
    if (
        not isinstance(payload, dict)
        or not required.issubset(payload)
        or set(payload) - allowed
    ):
        raise ValueError(
            "Provide an explicit labeled feedback case and retention decision"
        )
    if payload["retain_text"] is not True:
        raise ValueError("Explicit text retention permission is required")
    split, provenance = _split(payload["split"]), payload["provenance"]
    if provenance not in ("synthetic", "consented"):
        raise ValueError("Select synthetic or explicitly consented feedback")
    expiry = payload.get("expires_at")
    if provenance == "consented" and (
        not encryption or payload.get("consent") is not True or not expiry
    ):
        raise ValueError(
            "Consented text requires encryption, explicit consent and expiry"
        )
    if expiry is not None:
        expiry = _date(expiry, "feedback.expires_at")
        if not now < expiry <= now + timedelta(days=MAX_CONSENT_DAYS):
            raise ValueError("Feedback expiry must be in the future, within 90 days")
        expiry = expiry.isoformat()
    language = payload["language"]
    if (
        not isinstance(language, str)
        or not re.fullmatch(r"[A-Za-z]{2,8}(?:-[A-Za-z0-9]{1,8}){0,4}", language)
        or len(language) > 40
    ):
        raise ValueError("Provide a valid language tag")
    source, reason = payload.get("source", "user"), payload.get("reason", "baseline")
    if (
        not isinstance(source, str)
        or source not in _SOURCE_TYPES
        or reason not in _REASONS
    ):
        raise ValueError("Unsupported feedback source or reason")
    text, expected, protected = (
        payload["text"],
        payload["expected_kinds"],
        payload["protected_literals"],
    )
    if (
        not isinstance(text, str)
        or not text.strip()
        or len(text) > MAX_TEXT_CHARS
        or any(c == "\x00" or unicodedata.category(c) == "Cs" for c in text)
    ):
        raise ValueError(
            "Feedback text must be nonempty valid Unicode, at most 4096 characters"
        )
    if (
        not isinstance(expected, list)
        or any(not isinstance(k, str) or k not in _CONTENT_KINDS for k in expected)
        or len(expected) != len(set(expected))
        or not isinstance(protected, list)
        or len(protected) > 64
        or any(
            not isinstance(literal, str) or not literal or literal not in text
            for literal in protected
        )
        or len(protected) != len(set(protected))
        or (protected and not expected)
    ):
        raise ValueError("Invalid independent labels or protected literal annotations")
    content = {
        "text": text,
        "expected_kinds": sorted(expected),
        "protected_literals": protected,
    }
    # A case is bounded independently of the corpus; repeated label literals
    # cannot consume a disproportionate share of the workspace.
    if len(_canonical(content).encode("ascii")) > 32 * 1024:
        raise ValueError("Feedback case exceeds the encoded size limit")
    return {
        "split": split,
        "provenance": provenance,
        "language": language,
        "source": source,
        "reason": reason,
        "expires_at": expiry,
    }, content


class FeedbackRegistry:
    """One operator-controlled registry. Raw export always requires explicit opt-in."""

    def __init__(self, database, *, key=None):
        self.path = Path(database).expanduser().resolve()
        self._cipher = _cipher_for_key(key)
        self._config = None
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if not self.path.exists():
            try:
                descriptor = os.open(
                    str(self.path), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600
                )
                os.close(descriptor)
            except FileExistsError:
                pass
        with closing(sqlite3.connect(str(self.path), timeout=10)) as connection:
            connection.execute("PRAGMA journal_mode=WAL")
        with self._transaction() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS protection_feedback_config (
                    slot INTEGER PRIMARY KEY CHECK(slot=1), mode TEXT NOT NULL,
                    key_check TEXT NOT NULL, fingerprint_key TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS protection_feedback_cases (
                    id TEXT PRIMARY KEY, revision INTEGER NOT NULL,
                    status TEXT NOT NULL CHECK(status IN ('pending','approved','rejected','revoked','expired')),
                    split TEXT NOT NULL CHECK(split IN ('development','holdout')),
                    provenance TEXT NOT NULL CHECK(provenance IN ('synthetic','consented')),
                    language TEXT NOT NULL, source TEXT NOT NULL, reason TEXT NOT NULL,
                    created_at TEXT NOT NULL, updated_at TEXT NOT NULL, expires_at TEXT,
                    holdout_exposed INTEGER NOT NULL DEFAULT 0 CHECK(holdout_exposed IN (0,1)),
                    payload TEXT,
                    CHECK((status IN ('pending','approved') AND payload IS NOT NULL) OR
                          (status IN ('rejected','revoked','expired') AND payload IS NULL))
                );
                CREATE INDEX IF NOT EXISTS protection_feedback_cases_split
                    ON protection_feedback_cases(split,status,created_at,id);
                CREATE TABLE IF NOT EXISTS protection_feedback_fingerprints (
                    digest TEXT PRIMARY KEY, case_id TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS protection_feedback_snapshots (
                    id TEXT PRIMARY KEY, split TEXT NOT NULL, created_at TEXT NOT NULL,
                    case_count INTEGER NOT NULL, corpus_sha256 TEXT NOT NULL,
                    refs TEXT NOT NULL, policy TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS protection_feedback_runs (
                    id TEXT PRIMARY KEY, snapshot_id TEXT NOT NULL, created_at TEXT NOT NULL,
                    body TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS protection_feedback_runs_snapshot
                    ON protection_feedback_runs(snapshot_id,created_at,id);
            """)
        with self._transaction() as db:
            config = db.execute(
                "SELECT mode,key_check,fingerprint_key FROM protection_feedback_config WHERE slot=1"
            ).fetchone()
            if config is None:
                mode = "fernet-v1" if self._cipher else "plaintext-synthetic"
                check = (
                    self._cipher.encrypt(_MARKER).decode("ascii")
                    if self._cipher
                    else ""
                )
                fingerprint_key = self._store_fingerprint_key(secrets.token_bytes(32))
                config = (mode, check, fingerprint_key)
                db.execute(
                    "INSERT INTO protection_feedback_config VALUES(1,?,?,?)", config
                )
            expected, check, fingerprint_key = config
            if expected == "fernet-v1" and self._cipher:
                from cryptography.fernet import InvalidToken

                try:
                    if self._cipher.decrypt(check.encode("ascii")) != _MARKER:
                        raise InvalidToken()
                except (InvalidToken, ValueError, UnicodeError):
                    raise ValueError("Feedback encryption key does not match") from None
            elif expected == "plaintext-synthetic" and self._cipher:
                # An empty or synthetic-only registry can safely opt into
                # encryption without losing case identity or snapshot hashes.
                self._encrypt_existing(db)
                expected = "fernet-v1"
                check = self._cipher.encrypt(_MARKER).decode("ascii")
                fingerprint_key = self._store_fingerprint_key(
                    bytes.fromhex(fingerprint_key)
                )
                db.execute(
                    "UPDATE protection_feedback_config SET mode=?,key_check=?,fingerprint_key=? WHERE slot=1",
                    (expected, check, fingerprint_key),
                )
            elif expected != "plaintext-synthetic" or self._cipher or check != "":
                raise ValueError(
                    "Feedback registry requires its configured encryption key"
                )
            self._config = (expected, check, fingerprint_key)
            try:
                stored_key = (
                    self._cipher.decrypt(fingerprint_key.encode("ascii")).decode(
                        "ascii"
                    )
                    if self._cipher
                    else fingerprint_key
                )
                self._fingerprint_key = bytes.fromhex(stored_key)
                if len(self._fingerprint_key) != 32:
                    raise ValueError()
            except Exception:
                raise ValueError(
                    "Feedback fingerprint configuration integrity failed"
                ) from None
            self._expire(db)

    def _store_fingerprint_key(self, key):
        value = key.hex()
        return (
            self._cipher.encrypt(value.encode("ascii")).decode("ascii")
            if self._cipher
            else value
        )

    @contextmanager
    def _transaction(self):
        db = sqlite3.connect(str(self.path), timeout=10)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA secure_delete=ON")
            with db:
                db.execute("BEGIN IMMEDIATE")
                if self._config is not None:
                    current = db.execute(
                        "SELECT mode,key_check,fingerprint_key FROM protection_feedback_config WHERE slot=1"
                    ).fetchone()
                    if current is None or tuple(current) != self._config:
                        raise FeedbackConflict(
                            "Feedback configuration changed; reopen the registry"
                        )
                    self._expire(db)
                    # Commit expired text removal independently of the caller's
                    # action, which may legitimately fail for an expired case.
                    db.commit()
                    db.execute("BEGIN IMMEDIATE")
                    current = db.execute(
                        "SELECT mode,key_check,fingerprint_key FROM protection_feedback_config WHERE slot=1"
                    ).fetchone()
                    if current is None or tuple(current) != self._config:
                        raise FeedbackConflict(
                            "Feedback configuration changed; reopen the registry"
                        )
                    # Recheck after reacquiring the write lock because consent
                    # may have expired while another process held it.
                    self._expire(db)
                yield db
        finally:
            db.close()

    @staticmethod
    def _expire(db):
        now = _now().isoformat()
        db.execute(
            """UPDATE protection_feedback_cases SET status='expired',payload=NULL,
                    revision=revision+1,updated_at=? WHERE status IN ('pending','approved')
                    AND expires_at IS NOT NULL AND expires_at<=?""",
            (now, now),
        )

    @staticmethod
    def _require_unexpired(rows):
        now = _now().isoformat()
        if any(
            row["expires_at"] is not None and row["expires_at"] <= now for row in rows
        ):
            raise FeedbackConflict(
                "Feedback consent expired during the requested operation"
            )

    @staticmethod
    def _case_binding(row):
        return {
            key: row[key]
            for key in (
                "id",
                "revision",
                "status",
                "split",
                "provenance",
                "language",
                "source",
                "reason",
                "expires_at",
            )
        }

    def _seal(self, binding, value):
        encoded = _canonical({"binding": binding, "value": value})
        return (
            self._cipher.encrypt(encoded.encode("ascii")).decode("ascii")
            if self._cipher
            else encoded
        )

    def _open(self, binding, payload):
        try:
            if self._cipher:
                from cryptography.fernet import InvalidToken

                try:
                    payload = self._cipher.decrypt(payload.encode("ascii")).decode(
                        "ascii"
                    )
                except InvalidToken:
                    raise ValueError() from None
            value = json.loads(payload)
            if value["binding"] != binding:
                raise ValueError()
            return value["value"]
        except (AttributeError, KeyError, TypeError, UnicodeError, ValueError):
            raise FeedbackConflict(
                "Feedback payload integrity verification failed"
            ) from None

    def _encrypt_existing(self, db):
        # Called only within the constructor's serialized transaction. Existing
        # plaintext is restricted by design to explicit synthetic fixtures.
        rows = db.execute(
            "SELECT * FROM protection_feedback_cases WHERE payload IS NOT NULL"
        ).fetchall()
        if any(row["provenance"] != "synthetic" for row in rows):
            raise FeedbackConflict("Unexpected plaintext consented feedback")
        for row in rows:
            payload = self._cipher.encrypt(row["payload"].encode("ascii")).decode(
                "ascii"
            )
            db.execute(
                "UPDATE protection_feedback_cases SET payload=? WHERE id=?",
                (payload, row["id"]),
            )
        snapshots = db.execute(
            "SELECT id,policy FROM protection_feedback_snapshots"
        ).fetchall()
        for row in snapshots:
            policy = self._cipher.encrypt(row["policy"].encode("ascii")).decode("ascii")
            db.execute(
                "UPDATE protection_feedback_snapshots SET policy=? WHERE id=?",
                (policy, row["id"]),
            )

    @staticmethod
    def _metadata(row):
        result = {key: row[key] for key in _CASE_FIELDS}
        result["holdout_exposed"] = bool(result["holdout_exposed"])
        return result

    @staticmethod
    def _find(db, identifier):
        row = db.execute(
            "SELECT * FROM protection_feedback_cases WHERE id=?", (_id(identifier),)
        ).fetchone()
        if row is None:
            raise FeedbackNotFound("Feedback case not found")
        return row

    def _reserve_fingerprint(self, db, text, identifier):
        # No keyed fingerprint is returned to clients. Normalize basic text
        # variants across both partitions to reduce accidental label leakage.
        normalized = " ".join(unicodedata.normalize("NFKC", text).casefold().split())
        digest = hmac.new(
            self._fingerprint_key, normalized.encode("utf-8"), hashlib.sha256
        ).hexdigest()
        existing = db.execute(
            "SELECT case_id FROM protection_feedback_fingerprints WHERE digest=?",
            (digest,),
        ).fetchone()
        if existing and existing["case_id"] != identifier:
            raise FeedbackConflict("A duplicate feedback text is already registered")
        # Keep previous fingerprints until the bounded workspace is replaced;
        # a rejected, revised, expired or revoked case cannot leak to holdout.
        db.execute(
            "INSERT OR IGNORE INTO protection_feedback_fingerprints VALUES(?,?)",
            (digest, identifier),
        )
        count = db.execute(
            "SELECT count(*) FROM protection_feedback_fingerprints"
        ).fetchone()[0]
        if count > MAX_CASES * 4:
            raise FeedbackConflict("Feedback duplicate-tracking capacity reached")

    def _insert_case(self, db, metadata, content, now):
        self._require_unexpired([metadata])
        identifier = str(uuid4())
        row = {
            **metadata,
            "id": identifier,
            "revision": 1,
            "status": "pending",
            "created_at": now.isoformat(),
            "updated_at": now.isoformat(),
            "holdout_exposed": 0,
        }
        self._reserve_fingerprint(db, content["text"], identifier)
        sealed = self._seal(self._case_binding(row), content)
        db.execute(
            """INSERT INTO protection_feedback_cases
                   (id,revision,status,split,provenance,language,source,reason,created_at,updated_at,expires_at,holdout_exposed,payload)
                   VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (*[row[key] for key in _CASE_FIELDS], sealed),
        )
        return self._metadata(row)

    def submit(self, payload):
        return self.submit_batch([payload])[0]

    def submit_batch(self, payloads):
        if not isinstance(payloads, list) or not 1 <= len(payloads) <= MAX_BATCH_CASES:
            raise ValueError("Feedback batch must contain 1–100 cases")
        now = _now()
        cases = [
            _validate_payload(payload, now, bool(self._cipher)) for payload in payloads
        ]
        if (
            sum(len(_canonical(content).encode("ascii")) for _, content in cases)
            > MAX_CORPUS_BYTES
        ):
            raise ValueError("Feedback batch exceeds 2 MiB")
        with self._transaction() as db:
            if (
                db.execute("SELECT count(*) FROM protection_feedback_cases").fetchone()[
                    0
                ]
                + len(cases)
                > MAX_CASES
            ):
                raise FeedbackConflict("Feedback case capacity reached")
            return [
                self._insert_case(db, metadata, content, now)
                for metadata, content in cases
            ]

    def list_cases(self, split, limit=50, offset=0):
        _split(split)
        _page(limit, offset)
        with self._transaction() as db:
            rows = db.execute(
                """SELECT * FROM protection_feedback_cases WHERE split=?
                              ORDER BY created_at DESC,id DESC LIMIT ? OFFSET ?""",
                (split, limit, offset),
            ).fetchall()
            return [self._metadata(row) for row in rows]

    @staticmethod
    def _expose(db, identifiers):
        db.executemany(
            "UPDATE protection_feedback_cases SET holdout_exposed=1 WHERE id=? AND split='holdout' AND status='approved'",
            ((identifier,) for identifier in identifiers),
        )

    def get_case(self, case_id, *, include_text=False):
        if type(include_text) is not bool:
            raise ValueError("Expected an explicit text-view flag")
        with self._transaction() as db:
            row = self._find(db, case_id)
            result = self._metadata(row)
            if include_text:
                if row["status"] not in _ACTIVE:
                    raise FeedbackConflict("Feedback text is no longer available")
                content = self._open(self._case_binding(row), row["payload"])
                self._require_unexpired([row])
                if row["status"] == "approved" and row["split"] == "holdout":
                    self._expose(db, [case_id])
                    result["holdout_exposed"] = True
                result.update(content)
            return result

    def revise(self, case_id, expected_revision, payload):
        _revision(expected_revision)
        now = _now()
        metadata, content = _validate_payload(payload, now, bool(self._cipher))
        with self._transaction() as db:
            row = self._find(db, case_id)
            if row["revision"] != expected_revision or row["status"] != "pending":
                raise FeedbackConflict(
                    "Only the current pending revision can be revised"
                )
            if (
                metadata["split"] != row["split"]
                or metadata["provenance"] != row["provenance"]
            ):
                raise FeedbackConflict(
                    "Feedback partition and provenance are immutable"
                )
            self._reserve_fingerprint(db, content["text"], case_id)
            self._require_unexpired([row, metadata])
            revised = {**dict(row), **metadata, "revision": expected_revision + 1}
            sealed = self._seal(self._case_binding(revised), content)
            db.execute(
                """UPDATE protection_feedback_cases SET language=?,source=?,reason=?,expires_at=?,
                        payload=?,revision=revision+1,updated_at=? WHERE id=?""",
                (
                    metadata["language"],
                    metadata["source"],
                    metadata["reason"],
                    metadata["expires_at"],
                    sealed,
                    now.isoformat(),
                    case_id,
                ),
            )
            return self._metadata(self._find(db, case_id))

    def review(self, case_id, expected_revision, decision):
        _revision(expected_revision)
        if decision not in ("approve", "reject"):
            raise ValueError("Review decision must be approve or reject")
        with self._transaction() as db:
            row = self._find(db, case_id)
            if row["revision"] != expected_revision or row["status"] != "pending":
                raise FeedbackConflict(
                    "Only the current pending revision can be reviewed"
                )
            status = "approved" if decision == "approve" else "rejected"
            sealed = None
            if decision == "approve":
                content = self._open(self._case_binding(row), row["payload"])
                self._require_unexpired([row])
                reviewed = {
                    **dict(row),
                    "status": status,
                    "revision": expected_revision + 1,
                }
                sealed = self._seal(self._case_binding(reviewed), content)
            db.execute(
                "UPDATE protection_feedback_cases SET status=?,payload=?,revision=revision+1,updated_at=? WHERE id=?",
                (status, sealed, _now().isoformat(), case_id),
            )
            return self._metadata(self._find(db, case_id))

    def revoke(self, case_id, expected_revision):
        _revision(expected_revision)
        with self._transaction() as db:
            row = self._find(db, case_id)
            if row["revision"] != expected_revision or row["status"] not in _ACTIVE:
                raise FeedbackConflict(
                    "Only the current active revision can be revoked"
                )
            db.execute(
                "UPDATE protection_feedback_cases SET status='revoked',payload=NULL,revision=revision+1,updated_at=? WHERE id=?",
                (_now().isoformat(), case_id),
            )
            return self._metadata(self._find(db, case_id))

    def _corpus(self, identifier, split, rows, policy):
        cases = [
            {
                "id": row["id"],
                "language": row["language"],
                "source": row["source"],
                **self._open(self._case_binding(row), row["payload"]),
            }
            for row in rows
        ]
        corpus = {
            "id": identifier,
            "description": f"Approved local {split} feedback snapshot",
            "policy": policy,
            "cases": cases,
        }
        if len(_canonical(corpus).encode("ascii")) > MAX_CORPUS_BYTES:
            raise FeedbackConflict(
                "Feedback corpus exceeds 2 MiB; select a smaller snapshot"
            )
        return corpus

    @staticmethod
    def _snapshot(db, identifier):
        row = db.execute(
            "SELECT * FROM protection_feedback_snapshots WHERE id=?", (_id(identifier),)
        ).fetchone()
        if row is None:
            raise FeedbackNotFound("Feedback snapshot not found")
        return row

    @staticmethod
    def _snapshot_rows(db, snapshot, *, only_check=False):
        refs = json.loads(snapshot["refs"])
        if (
            not isinstance(refs, list)
            or len(refs) != snapshot["case_count"]
            or not 1 <= len(refs) <= MAX_SNAPSHOT_CASES
        ):
            raise FeedbackConflict("Invalid feedback snapshot case references")
        ids = [ref[0] for ref in refs]
        fields = "id,revision,status,split" if only_check else "*"
        placeholders = ",".join("?" for _ in ids)
        found = db.execute(
            f"SELECT {fields} FROM protection_feedback_cases WHERE id IN ({placeholders})",
            ids,
        ).fetchall()
        indexed = {row["id"]: row for row in found}
        rows = []
        for identifier, revision in refs:
            row = indexed.get(identifier)
            if (
                row is None
                or row["revision"] != revision
                or row["status"] != "approved"
                or row["split"] != snapshot["split"]
            ):
                return None
            rows.append(row)
        return rows

    @staticmethod
    def _snapshot_metadata(snapshot, available):
        return {
            key: snapshot[key]
            for key in ("id", "split", "case_count", "corpus_sha256", "created_at")
        } | {"available": available}

    def freeze(self, split, *, policy=None, case_ids=None):
        _split(split)
        policy = validate_policy(policy)
        if policy["custom_terms"] and not self._cipher:
            raise ValueError(
                "Snapshot custom policy literals require configured encryption"
            )
        if case_ids is not None:
            if (
                not isinstance(case_ids, list)
                or not 1 <= len(case_ids) <= MAX_SNAPSHOT_CASES
            ):
                raise ValueError("Select 1–500 feedback case identifiers")
            case_ids = [_id(identifier) for identifier in case_ids]
            if len(set(case_ids)) != len(case_ids):
                raise ValueError("Duplicate feedback case identifiers")
        identifier = str(uuid4())
        with self._transaction() as db:
            if (
                db.execute(
                    "SELECT count(*) FROM protection_feedback_snapshots"
                ).fetchone()[0]
                >= MAX_SNAPSHOTS
            ):
                raise FeedbackConflict("Feedback snapshot capacity reached")
            if case_ids is None:
                rows = db.execute(
                    "SELECT * FROM protection_feedback_cases WHERE split=? AND status='approved' ORDER BY id LIMIT ?",
                    (split, MAX_SNAPSHOT_CASES + 1),
                ).fetchall()
            else:
                rows = [self._find(db, case_id) for case_id in sorted(case_ids)]
            if not 1 <= len(rows) <= MAX_SNAPSHOT_CASES or any(
                row["status"] != "approved" or row["split"] != split for row in rows
            ):
                raise FeedbackConflict(
                    "Snapshot requires 1–500 approved cases in the selected partition"
                )
            corpus = self._corpus(identifier, split, rows, policy)
            self._require_unexpired(rows)
            refs = [[row["id"], row["revision"]] for row in rows]
            snapshot = {
                "id": identifier,
                "split": split,
                "case_count": len(rows),
                "corpus_sha256": _digest(corpus),
                "created_at": _now().isoformat(),
            }
            db.execute(
                "INSERT INTO protection_feedback_snapshots (id,split,created_at,case_count,corpus_sha256,refs,policy) VALUES(?,?,?,?,?,?,?)",
                (
                    identifier,
                    split,
                    snapshot["created_at"],
                    len(rows),
                    snapshot["corpus_sha256"],
                    _canonical(refs),
                    self._seal({"snapshot_id": identifier}, policy),
                ),
            )
            return self._snapshot_metadata(snapshot, True)

    def list_snapshots(self, split, limit=50, offset=0):
        _split(split)
        _page(limit, offset)
        with self._transaction() as db:
            rows = db.execute(
                "SELECT * FROM protection_feedback_snapshots WHERE split=? ORDER BY created_at DESC,id DESC LIMIT ? OFFSET ?",
                (split, limit, offset),
            ).fetchall()
            return [
                self._snapshot_metadata(
                    row, self._snapshot_rows(db, row, only_check=True) is not None
                )
                for row in rows
            ]

    def get_snapshot(self, snapshot_id):
        with self._transaction() as db:
            snapshot = self._snapshot(db, snapshot_id)
            return self._snapshot_metadata(
                snapshot, self._snapshot_rows(db, snapshot, only_check=True) is not None
            )

    def _load_snapshot(self, db, snapshot_id):
        snapshot = self._snapshot(db, snapshot_id)
        rows = self._snapshot_rows(db, snapshot)
        if rows is None:
            raise FeedbackConflict("Snapshot has a revoked, expired or changed case")
        policy = self._open({"snapshot_id": snapshot_id}, snapshot["policy"])
        corpus = self._corpus(snapshot_id, snapshot["split"], rows, policy)
        if not hmac.compare_digest(_digest(corpus), snapshot["corpus_sha256"]):
            raise FeedbackConflict(
                "Frozen feedback corpus integrity verification failed"
            )
        return snapshot, rows, corpus

    def export_snapshot(self, snapshot_id, *, include_text=False):
        if include_text is not True:
            raise ValueError(
                "Snapshot export requires explicit text disclosure permission"
            )
        with self._transaction() as db:
            snapshot, rows, corpus = self._load_snapshot(db, snapshot_id)
            self._require_unexpired(rows)
            if snapshot["split"] == "holdout":
                self._expose(db, [row["id"] for row in rows])
            return corpus

    def evaluate(self, snapshot_id):
        with self._transaction() as db:
            snapshot, rows, corpus = self._load_snapshot(db, snapshot_id)
            report = evaluate_content_quality(corpus)
            self._require_unexpired(rows)
            first = None
            if snapshot["split"] == "holdout":
                first = not any(row["holdout_exposed"] for row in rows)
                self._expose(db, [row["id"] for row in rows])
            return self._store_run(db, snapshot, report, "evaluated", first)

    @staticmethod
    def _store_run(db, snapshot, report, origin, first):
        run = {
            "id": str(uuid4()),
            "snapshot_id": snapshot["id"],
            "split": snapshot["split"],
            "created_at": _now().isoformat(),
            "first_recorded_holdout_use": first,
            "origin": origin,
            "report": report,
        }
        db.execute(
            "INSERT INTO protection_feedback_runs VALUES(?,?,?,?)",
            (run["id"], snapshot["id"], run["created_at"], _canonical(run)),
        )
        db.execute(
            "DELETE FROM protection_feedback_runs WHERE id IN (SELECT id FROM protection_feedback_runs ORDER BY created_at DESC,id DESC LIMIT -1 OFFSET ?)",
            (MAX_RUNS,),
        )
        return run

    def import_run(self, snapshot_id, report):
        """Admit a self-consistent prior evaluator report bound to these exact labels."""
        report = normalize_quality_report(report)
        results = _review_report(report)
        if len(_canonical(report).encode("ascii")) > MAX_CORPUS_BYTES:
            raise ValueError("Quality report exceeds 2 MiB")
        with self._transaction() as db:
            snapshot, rows, corpus = self._load_snapshot(db, snapshot_id)
            if (
                report["corpus_id"] != snapshot_id
                or report["corpus_sha256"] != snapshot["corpus_sha256"]
                or report["policy_digest"] != policy_digest(corpus["policy"])
                or report["evaluator_sha256"]
                != hashlib.sha256(
                    Path(quality_module.__file__).read_bytes()
                ).hexdigest()
                or set(results) != {case["id"] for case in corpus["cases"]}
            ):
                raise ValueError(
                    "Prior quality report does not match the frozen corpus, policy or evaluator"
                )
            for case in corpus["cases"]:
                result = results[case["id"]]
                if (
                    result["language"] != case["language"]
                    or result["expected_kinds"] != sorted(case["expected_kinds"])
                    or result["released_literal_leaks"]
                    > len(case["protected_literals"])
                ):
                    raise ValueError(
                        "Prior quality report labels do not match the frozen snapshot"
                    )
            self._require_unexpired(rows)
            first = None
            if snapshot["split"] == "holdout":
                first = False
                self._expose(db, [row["id"] for row in rows])
            return self._store_run(db, snapshot, report, "imported", first)

    def list_runs(self, snapshot_id, limit=50, offset=0):
        _page(limit, offset)
        with self._transaction() as db:
            snapshot = self._snapshot(db, snapshot_id)
            rows = db.execute(
                "SELECT id,created_at,body FROM protection_feedback_runs WHERE snapshot_id=? ORDER BY created_at DESC,id DESC LIMIT ? OFFSET ?",
                (snapshot_id, limit, offset),
            ).fetchall()
            summaries = []
            for row in rows:
                run = self._checked_run(row, snapshot)
                report = run.pop("report")
                summaries.append(
                    {
                        **run,
                        **{
                            key: report[key]
                            for key in (
                                "report_sha256",
                                "implementation_sha256",
                                "policy_digest",
                                "overall",
                            )
                        },
                    }
                )
            return summaries

    @staticmethod
    def _checked_run(row, snapshot):
        try:
            run = json.loads(row["body"])
            if not isinstance(run, dict):
                raise ValueError()
            run.setdefault("origin", "evaluated")
            if set(run) != {
                "id",
                "snapshot_id",
                "split",
                "created_at",
                "first_recorded_holdout_use",
                "origin",
                "report",
            }:
                raise ValueError()
            first = run["first_recorded_holdout_use"]
            valid_first = (
                first is None if run["split"] == "development" else type(first) is bool
            )
            if (
                run["id"] != row["id"]
                or run["created_at"] != row["created_at"]
                or run["snapshot_id"] != snapshot["id"]
                or run["split"] != snapshot["split"]
                or run["origin"] not in ("evaluated", "imported")
                or not valid_first
                or (run["origin"] == "imported" and first is True)
            ):
                raise ValueError()
            report = run["report"]
            _review_report(report)
            if (
                report["corpus_sha256"] != snapshot["corpus_sha256"]
                or report["corpus_id"] != snapshot["id"]
            ):
                raise ValueError()
            return run
        except (ValueError, KeyError, TypeError, RecursionError):
            raise FeedbackConflict(
                "Feedback evaluation report integrity verification failed"
            ) from None

    def get_run(self, snapshot_id, run_id):
        _id(run_id)
        with self._transaction() as db:
            snapshot = self._snapshot(db, snapshot_id)
            row = db.execute(
                "SELECT id,created_at,body FROM protection_feedback_runs WHERE snapshot_id=? AND id=?",
                (snapshot_id, run_id),
            ).fetchone()
            if row is None:
                raise FeedbackNotFound("Feedback evaluation run not found")
            return self._checked_run(row, snapshot)

    def summary(self):
        with self._transaction() as db:
            result = {"encryption": self._config[0]}
            for split in _PARTITIONS:
                statuses = {
                    status: 0
                    for status in (
                        "pending",
                        "approved",
                        "rejected",
                        "revoked",
                        "expired",
                    )
                }
                statuses.update(
                    dict(
                        db.execute(
                            "SELECT status,count(*) FROM protection_feedback_cases WHERE split=? GROUP BY status",
                            (split,),
                        )
                    )
                )
                result[split] = {
                    **statuses,
                    "exposed": db.execute(
                        "SELECT count(*) FROM protection_feedback_cases WHERE split=? AND holdout_exposed=1",
                        (split,),
                    ).fetchone()[0],
                    "snapshots": db.execute(
                        "SELECT count(*) FROM protection_feedback_snapshots WHERE split=?",
                        (split,),
                    ).fetchone()[0],
                    "runs": db.execute(
                        "SELECT count(*) FROM protection_feedback_runs JOIN protection_feedback_snapshots ON protection_feedback_runs.snapshot_id=protection_feedback_snapshots.id WHERE split=?",
                        (split,),
                    ).fetchone()[0],
                }
            return result
