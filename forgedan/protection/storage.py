"""Persist bounded, privacy-minimized evaluation receipts and local policy."""

from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import hmac
import json
from pathlib import Path
import secrets
import sqlite3
from uuid import uuid4

AXES = ("claim", "memory", "flow", "recovery", "budget", "policy", "coverage")
STATES = ("pass", "fail", "unknown")
DEFAULT_POLICY = {
    "content": {"mode": "redact", "blocked_kinds": [], "custom_terms": []}
}


def utc_now():
    return datetime.now(timezone.utc).isoformat()


class RevisionConflict(ValueError):
    pass


class ReceiptStore:
    def __init__(self, path, limit=1000):
        self.path = Path(path).expanduser().resolve()
        self.limit = limit
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        # Create with restrictive permissions before SQLite opens the file.
        if not self.path.exists():
            import os

            try:
                fd = os.open(
                    str(self.path), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600
                )
                os.close(fd)
            except FileExistsError:
                pass
        with self.connection() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript("""
                CREATE TABLE IF NOT EXISTS receipts (
                    id TEXT PRIMARY KEY, created_at TEXT NOT NULL, body TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS receipt_time ON receipts(created_at, id);
                CREATE TABLE IF NOT EXISTS configuration (
                    slot INTEGER PRIMARY KEY CHECK(slot=1), revision INTEGER NOT NULL, body TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            """)
            db.execute(
                "INSERT OR IGNORE INTO configuration VALUES(1,0,?)",
                (json.dumps(DEFAULT_POLICY),),
            )
            db.execute(
                "INSERT OR IGNORE INTO metadata VALUES('receipt_key',?)",
                (secrets.token_hex(32),),
            )
            db.execute(
                """
                DELETE FROM receipts WHERE id IN
                (SELECT id FROM receipts ORDER BY created_at DESC,id DESC LIMIT -1 OFFSET ?)
            """,
                (self.limit,),
            )

    @contextmanager
    def connection(self):
        db = sqlite3.connect(str(self.path), timeout=10)
        try:
            db.execute("PRAGMA secure_delete=ON")
            with db:
                yield db
        finally:
            db.close()

    def policy(self):
        with self.connection() as db:
            revision, body = db.execute(
                "SELECT revision,body FROM configuration WHERE slot=1"
            ).fetchone()
        return {"revision": revision, "policy": json.loads(body)}

    def set_policy(self, policy, expected_revision):
        with self.connection() as db:
            result = db.execute(
                "UPDATE configuration SET revision=revision+1,body=? WHERE slot=1 AND revision=?",
                (json.dumps(policy, ensure_ascii=False), expected_revision),
            )
            if result.rowcount != 1:
                raise RevisionConflict("Policy changed. Reload it before saving.")
        return {"revision": expected_revision + 1, "policy": policy}

    @staticmethod
    def _alias(key, tag, value):
        return (
            tag
            + "-"
            + hmac.new(key, str(value).encode("utf-8"), hashlib.sha256).hexdigest()[:24]
        )

    def append(self, result):
        """Never store raw claims, identities, input text, evidence or filenames."""
        evaluation_id = str(uuid4())
        created = utc_now()
        with self.connection() as db:
            secret = bytes.fromhex(
                db.execute(
                    "SELECT value FROM metadata WHERE key='receipt_key'"
                ).fetchone()[0]
            )
            checks = []
            for check in result.get("checks", []):
                axis = check.get("axis")
                status = check.get("status")
                if axis not in AXES or status not in STATES:
                    continue
                checks.append(
                    {
                        "id": self._alias(
                            secret, "check", [result["task_id"], check["id"]]
                        ),
                        "axis": axis,
                        "status": status,
                        "summary": {
                            "pass": "Observed condition satisfied",
                            "fail": "Observed condition conflicts with policy or evidence",
                            "unknown": "Insufficient evidence",
                        }[status],
                        "details": {},
                        "recommendation": "",
                    }
                )
            counts = {
                status: sum(c["status"] == status for c in checks) for status in STATES
            }
            axes = {}
            for axis in AXES:
                statuses = [c["status"] for c in checks if c["axis"] == axis]
                axes[axis] = (
                    "fail"
                    if "fail" in statuses
                    else "unknown" if not statuses or "unknown" in statuses else "pass"
                )
            receipt = {
                "evaluation_id": evaluation_id,
                "task_id": self._alias(secret, "task", result["task_id"]),
                "created_at": created,
                "as_of": result["as_of"],
                "verdict": result["verdict"],
                "counts": counts,
                "checks": checks,
                "axes": axes,
                "metrics": {},
                "recovery": {
                    "decision": "recorded",
                    "reason": "View original evaluation for guidance",
                },
                "retention": "privacy-minimized",
            }
            db.execute(
                "INSERT INTO receipts VALUES(?,?,?)",
                (evaluation_id, created, json.dumps(receipt)),
            )
            db.execute(
                """
                DELETE FROM receipts WHERE id IN
                (SELECT id FROM receipts ORDER BY created_at DESC,id DESC LIMIT -1 OFFSET ?)
            """,
                (self.limit,),
            )
        return {"evaluation_id": evaluation_id, "created_at": created}

    def list(self, limit=100, offset=0):
        with self.connection() as db:
            rows = db.execute(
                "SELECT body FROM receipts ORDER BY created_at DESC,id DESC LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()
        keys = ("evaluation_id", "task_id", "created_at", "verdict", "counts")
        return [
            {key: item[key] for key in keys}
            for (body,) in rows
            for item in [json.loads(body)]
        ]

    def get(self, evaluation_id):
        with self.connection() as db:
            row = db.execute(
                "SELECT body FROM receipts WHERE id=?", (evaluation_id,)
            ).fetchone()
        return json.loads(row[0]) if row else None

    def delete(self, evaluation_id):
        with self.connection() as db:
            return (
                db.execute("DELETE FROM receipts WHERE id=?", (evaluation_id,)).rowcount
                == 1
            )
