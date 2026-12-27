"""Operator-selected GitHub repositories and privacy-bounded review receipts."""

from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
import threading
import time
from uuid import uuid4


class GitHubRegistry:
    MAX_REPOSITORIES = 100
    MAX_REVIEWS = 100
    MAX_REVIEW_BYTES = 3 * 1024 * 1024

    def __init__(self, path):
        self.path = Path(path).expanduser().resolve()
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
                CREATE TABLE IF NOT EXISTS github_registrations (
                    repo_key TEXT PRIMARY KEY, repo_id INTEGER NOT NULL, name TEXT NOT NULL,
                    source_sync_allowed INTEGER NOT NULL CHECK(source_sync_allowed IN (0,1)),
                    registered_at TEXT NOT NULL, account_mode TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS github_reviews (
                    id TEXT PRIMARY KEY, repo_key TEXT NOT NULL, created_at TEXT NOT NULL, body TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS github_review_date ON github_reviews(created_at,id);
                CREATE TABLE IF NOT EXISTS github_events (
                    delivery_id TEXT PRIMARY KEY, repo_key TEXT NOT NULL, received_at TEXT NOT NULL, body TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS github_event_date ON github_events(received_at,delivery_id);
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
    def _record(row):
        if row is None:
            return None
        return {
            "repo": row["name"],
            "repository_id": row["repo_id"],
            "source_sync_allowed": bool(row["source_sync_allowed"]),
            "registered_at": row["registered_at"],
            "account_mode": row["account_mode"],
        }

    def list(self):
        with self._connection() as db:
            rows = db.execute(
                "SELECT * FROM github_registrations ORDER BY name COLLATE NOCASE"
            ).fetchall()
        return [self._record(row) for row in rows]

    def get(self, repo):
        with self._connection() as db:
            row = db.execute(
                "SELECT * FROM github_registrations WHERE repo_key=?",
                (repo.casefold(),),
            ).fetchone()
        return self._record(row)

    def register(self, repository, *, source_sync_allowed, account_mode):
        name, identifier = repository["full_name"], repository["id"]
        if (
            type(identifier) is not int
            or identifier <= 0
            or account_mode not in ("user", "installation")
        ):
            raise ValueError(
                "GitHub registration requires verified repository and account identity"
            )
        timestamp = datetime.now(timezone.utc).isoformat()
        with self._connection(write=True) as db:
            existing = db.execute(
                "SELECT repo_id FROM github_registrations WHERE repo_key=?",
                (name.casefold(),),
            ).fetchone()
            if existing and existing["repo_id"] != identifier:
                raise ValueError(
                    "GitHub repository identity changed; disconnect the old registration"
                )
            if (
                not existing
                and db.execute("SELECT count(*) FROM github_registrations").fetchone()[
                    0
                ]
                >= self.MAX_REPOSITORIES
            ):
                raise ValueError("Repository registration limit reached")
            db.execute(
                """
                INSERT INTO github_registrations VALUES(?,?,?,?,?,?)
                ON CONFLICT(repo_key) DO UPDATE SET source_sync_allowed=excluded.source_sync_allowed,
                account_mode=excluded.account_mode,registered_at=excluded.registered_at
            """,
                (
                    name.casefold(),
                    identifier,
                    name,
                    int(source_sync_allowed),
                    timestamp,
                    account_mode,
                ),
            )
            return self._record(
                db.execute(
                    "SELECT * FROM github_registrations WHERE repo_key=?",
                    (name.casefold(),),
                ).fetchone()
            )

    def remove(self, repo):
        with self._connection(write=True) as db:
            return (
                db.execute(
                    "DELETE FROM github_registrations WHERE repo_key=?",
                    (repo.casefold(),),
                ).rowcount
                == 1
            )

    def save_review(self, repo, base_sha, head_sha, pull, report):
        identifier, timestamp = str(uuid4()), datetime.now(timezone.utc).isoformat()
        receipt = {
            "id": identifier,
            "repo": repo,
            "base_sha": base_sha,
            "head_sha": head_sha,
            "created_at": timestamp,
            "report_sha256": report.get("report_sha256"),
            "status": report.get("status", "unknown"),
            "pull_request": pull,
            "report": report,
        }
        body = json.dumps(
            receipt, ensure_ascii=False, separators=(",", ":"), allow_nan=False
        )
        if len(body.encode("utf-8")) > self.MAX_REVIEW_BYTES:
            raise ValueError("Review receipt exceeds local retention size limit")
        with self._connection(write=True) as db:
            db.execute(
                "INSERT INTO github_reviews VALUES(?,?,?,?)",
                (identifier, repo.casefold(), timestamp, body),
            )
            db.execute(
                "DELETE FROM github_reviews WHERE id IN "
                "(SELECT id FROM github_reviews ORDER BY created_at DESC,id DESC LIMIT -1 OFFSET ?)",
                (self.MAX_REVIEWS,),
            )
        return identifier

    def reviews(self, limit=100, offset=0):
        with self._connection() as db:
            rows = db.execute(
                "SELECT body FROM github_reviews ORDER BY created_at DESC,id DESC LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()
        keys = (
            "id",
            "repo",
            "base_sha",
            "head_sha",
            "created_at",
            "report_sha256",
            "status",
        )
        return [
            {key: receipt[key] for key in keys}
            for row in rows
            for receipt in [json.loads(row["body"])]
        ]

    def review(self, identifier):
        with self._connection() as db:
            row = db.execute(
                "SELECT body FROM github_reviews WHERE id=?", (identifier,)
            ).fetchone()
        return json.loads(row["body"]) if row else None

    def delete_review(self, identifier):
        with self._connection(write=True) as db:
            return (
                db.execute(
                    "DELETE FROM github_reviews WHERE id=?", (identifier,)
                ).rowcount
                == 1
            )

    def record_event(self, event):
        with self._connection(write=True) as db:
            row = db.execute(
                "INSERT OR IGNORE INTO github_events VALUES(?,?,?,?)",
                (
                    event["delivery_id"],
                    event["repo"].casefold(),
                    event["observed_at"],
                    json.dumps(event, ensure_ascii=False, separators=(",", ":")),
                ),
            )
            accepted = row.rowcount == 1
            db.execute(
                "DELETE FROM github_events WHERE delivery_id IN "
                "(SELECT delivery_id FROM github_events ORDER BY received_at DESC,delivery_id DESC "
                "LIMIT -1 OFFSET 1000)"
            )
        return accepted

    def events(self, repo=None, limit=100, offset=0):
        with self._connection() as db:
            if repo:
                rows = db.execute(
                    "SELECT body FROM github_events WHERE repo_key=? "
                    "ORDER BY received_at DESC,delivery_id DESC LIMIT ? OFFSET ?",
                    (repo.casefold(), limit, offset),
                ).fetchall()
            else:
                rows = db.execute(
                    "SELECT body FROM github_events ORDER BY received_at DESC,delivery_id DESC "
                    "LIMIT ? OFFSET ?",
                    (limit, offset),
                ).fetchall()
        return [json.loads(row["body"]) for row in rows]


class GitHubReviewJobs:
    """Bound long-running review work to two workers and four active jobs.

    Execution state and temporary results are process-local. An explicitly
    retained finished review is saved separately in the registry.
    """

    def __init__(self):
        self._lock = threading.Lock()
        self._pool = ThreadPoolExecutor(
            max_workers=2, thread_name_prefix="forgedan-review"
        )
        self._jobs = {}

    def _prune(self):
        now = time.monotonic()
        for ident, job in list(self._jobs.items()):
            if job["status"] in ("completed", "failed") and now - job["_time"] > 1800:
                del self._jobs[ident]
        completed = [
            ident
            for ident, job in self._jobs.items()
            if job["status"] in ("completed", "failed")
        ]
        while len(self._jobs) >= 16 and completed:
            del self._jobs[completed.pop(0)]

    def submit(self, callback):
        with self._lock:
            self._prune()
            if (
                sum(j["status"] in ("queued", "running") for j in self._jobs.values())
                >= 4
            ):
                raise ValueError("Four GitHub review jobs are already active")
            ident = str(uuid4())
            self._jobs[ident] = {
                "job_id": ident,
                "status": "queued",
                "_time": time.monotonic(),
            }
        self._pool.submit(self._run, ident, callback)
        return {"job_id": ident, "status": "queued"}

    def _run(self, ident, callback):
        with self._lock:
            self._jobs[ident]["status"] = "running"
        try:
            result = callback()
            state = {"status": "completed", "result": result}
        except ValueError as exc:
            state = {"status": "failed", "error": str(exc)[:500]}
        except Exception:
            state = {
                "status": "failed",
                "error": "Review could not collect or verify the requested evidence",
            }
        with self._lock:
            self._jobs[ident].update(state, _time=time.monotonic())

    def get(self, ident):
        with self._lock:
            self._prune()
            job = self._jobs.get(ident)
            return (
                {key: value for key, value in job.items() if key != "_time"}
                if job
                else None
            )
