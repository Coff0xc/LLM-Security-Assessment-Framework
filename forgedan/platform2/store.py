"""Versioned, local SQLite storage for FORGEDAN platform 2.0.

The platform database is separate from 1.5. Only typed metadata is accepted;
job kinds are fixed, and the store never executes external work. Source bearer
credentials authorize event intake, not project queries or worker publication.
"""

from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import time
from uuid import uuid4

SCHEMA_VERSION = 1
MAX_BATCH_EVENTS = 100
MAX_CRITERIA = 64
MAX_TASK_EVENTS = 2000
MAX_ACTIVE_JOBS_PER_PROJECT = 1000
MAX_CONFLICTS_PER_EVENT = 16
MAX_ATTEMPTS = 3
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}\Z")
_SHA = re.compile(r"[0-9a-f]{40}\Z")
_DIGEST = re.compile(r"[0-9a-f]{64}\Z")
_REPO = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_.-]{1,100}\Z")
_ERROR = re.compile(r"[a-z][a-z0-9_]{0,63}\Z")
_AGENT_EVENTS = frozenset(
    {
        "task.started",
        "task.ended",
        "agent.claim",
        "agent.span",
        "artifact.observed",
        "guard.decision.recorded",
    }
)
_ANALYSIS_EVENTS = frozenset(
    {"task.started", "task.ended", "agent.claim", "ci.observed", "artifact.observed"}
)
_CI_STATUSES = frozenset(
    {"queued", "in_progress", "completed", "waiting", "requested", "pending"}
)
_CI_NEGATIVES = frozenset(
    {"failure", "cancelled", "timed_out", "action_required", "startup_failure", "stale"}
)
_CI_CONCLUSIONS = _CI_NEGATIVES | {"success", "neutral", "skipped"}

_SCHEMA = """
CREATE TABLE IF NOT EXISTS platform_schema (
  version INTEGER PRIMARY KEY CHECK(version=1), created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS projects (
  project_id TEXT PRIMARY KEY, name TEXT NOT NULL,
  active INTEGER NOT NULL CHECK(active IN (0,1)), created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sources (
  project_id TEXT NOT NULL, source_id TEXT NOT NULL UNIQUE,
  kind TEXT NOT NULL CHECK(kind IN ('agent','github')), name TEXT NOT NULL,
  repository_id INTEGER, repo TEXT, repo_key TEXT, token_hash TEXT,
  active INTEGER NOT NULL CHECK(active IN (0,1)),
  revision INTEGER NOT NULL CHECK(revision>=1), created_at TEXT NOT NULL,
  PRIMARY KEY(project_id,source_id),
  FOREIGN KEY(project_id) REFERENCES projects(project_id),
  CHECK((kind='agent' AND repository_id IS NULL AND repo IS NULL
      AND repo_key IS NULL AND token_hash IS NOT NULL)
      OR (kind='github' AND repository_id IS NOT NULL AND repo IS NOT NULL
      AND repo_key IS NOT NULL AND token_hash IS NULL))
);
CREATE UNIQUE INDEX IF NOT EXISTS active_repository_id
  ON sources(project_id,repository_id) WHERE active=1 AND kind='github';
CREATE UNIQUE INDEX IF NOT EXISTS active_repository_name
  ON sources(project_id,repo_key) WHERE active=1 AND kind='github';
CREATE TABLE IF NOT EXISTS tasks (
  project_id TEXT NOT NULL, task_id TEXT NOT NULL,
  title TEXT NOT NULL, task_revision INTEGER NOT NULL CHECK(task_revision>=1),
  created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
  PRIMARY KEY(project_id,task_id),
  FOREIGN KEY(project_id) REFERENCES projects(project_id)
);
CREATE TABLE IF NOT EXISTS criteria (
  project_id TEXT NOT NULL, task_id TEXT NOT NULL,
  criterion_id TEXT NOT NULL, kind TEXT NOT NULL CHECK(kind='ci_success'),
  repository_id INTEGER NOT NULL, sha TEXT NOT NULL, run_id INTEGER NOT NULL,
  attempt INTEGER NOT NULL, position INTEGER NOT NULL,
  PRIMARY KEY(project_id,task_id,criterion_id),
  FOREIGN KEY(project_id,task_id) REFERENCES tasks(project_id,task_id)
);
CREATE INDEX IF NOT EXISTS criteria_repository ON criteria(project_id,repository_id);
CREATE TABLE IF NOT EXISTS sessions (
  project_id TEXT NOT NULL, source_id TEXT NOT NULL, session_id TEXT NOT NULL,
  created_at TEXT NOT NULL,
  PRIMARY KEY(project_id,source_id,session_id),
  FOREIGN KEY(project_id,source_id) REFERENCES sources(project_id,source_id)
);
CREATE TABLE IF NOT EXISTS traces (
  project_id TEXT NOT NULL, source_id TEXT NOT NULL, trace_id TEXT NOT NULL,
  session_id TEXT, created_at TEXT NOT NULL,
  PRIMARY KEY(project_id,source_id,trace_id),
  FOREIGN KEY(project_id,source_id) REFERENCES sources(project_id,source_id),
  FOREIGN KEY(project_id,source_id,session_id)
    REFERENCES sessions(project_id,source_id,session_id)
);
CREATE TABLE IF NOT EXISTS spans (
  project_id TEXT NOT NULL, source_id TEXT NOT NULL, trace_id TEXT NOT NULL,
  span_id TEXT NOT NULL, created_at TEXT NOT NULL,
  PRIMARY KEY(project_id,source_id,trace_id,span_id),
  FOREIGN KEY(project_id,source_id,trace_id)
    REFERENCES traces(project_id,source_id,trace_id)
);
CREATE TABLE IF NOT EXISTS events (
  sequence INTEGER PRIMARY KEY AUTOINCREMENT,
  project_id TEXT NOT NULL, source_id TEXT NOT NULL, task_id TEXT NOT NULL,
  event_id TEXT NOT NULL, source_event_id TEXT NOT NULL,
  schema_version INTEGER NOT NULL CHECK(schema_version=1),
  event_type TEXT NOT NULL, source_revision INTEGER NOT NULL,
  occurred_at TEXT, received_at TEXT NOT NULL,
  session_id TEXT, trace_id TEXT, span_id TEXT,
  attributes TEXT NOT NULL, digest TEXT NOT NULL,
  UNIQUE(project_id,event_id),
  UNIQUE(project_id,source_id,event_id,task_id),
  UNIQUE(project_id,source_id,source_event_id),
  FOREIGN KEY(project_id,source_id) REFERENCES sources(project_id,source_id),
  FOREIGN KEY(project_id,task_id) REFERENCES tasks(project_id,task_id),
  FOREIGN KEY(project_id,source_id,session_id)
    REFERENCES sessions(project_id,source_id,session_id),
  FOREIGN KEY(project_id,source_id,trace_id)
    REFERENCES traces(project_id,source_id,trace_id),
  FOREIGN KEY(project_id,source_id,trace_id,span_id)
    REFERENCES spans(project_id,source_id,trace_id,span_id),
  CHECK(span_id IS NULL OR trace_id IS NOT NULL)
);
CREATE INDEX IF NOT EXISTS event_task ON events(project_id,task_id,sequence);
CREATE INDEX IF NOT EXISTS event_source ON events(project_id,source_id,sequence);
CREATE TABLE IF NOT EXISTS conflicts (
  project_id TEXT NOT NULL, source_id TEXT NOT NULL, source_event_id TEXT NOT NULL,
  submitted_digest TEXT NOT NULL, received_at TEXT NOT NULL,
  PRIMARY KEY(project_id,source_id,source_event_id,submitted_digest),
  FOREIGN KEY(project_id,source_id,source_event_id)
    REFERENCES events(project_id,source_id,source_event_id)
);
CREATE TABLE IF NOT EXISTS jobs (
  project_id TEXT NOT NULL, source_id TEXT NOT NULL, task_id TEXT NOT NULL,
  job_id TEXT NOT NULL, event_id TEXT NOT NULL,
  job_type TEXT NOT NULL CHECK(job_type='task.evaluate'),
  source_revision INTEGER NOT NULL,
  status TEXT NOT NULL CHECK(status IN
    ('queued','running','retry_wait','completed','failed','cancelled')),
  attempt INTEGER NOT NULL CHECK(attempt>=0),
  max_attempts INTEGER NOT NULL CHECK(max_attempts>0),
  lease_epoch INTEGER NOT NULL CHECK(lease_epoch>=0),
  lease_owner TEXT, lease_expires_at INTEGER, available_at INTEGER NOT NULL,
  created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
  result_ref TEXT, error_class TEXT,
  PRIMARY KEY(project_id,job_id),
  UNIQUE(project_id,source_id,event_id),
  UNIQUE(project_id,task_id,job_id),
  FOREIGN KEY(project_id,source_id,event_id,task_id)
    REFERENCES events(project_id,source_id,event_id,task_id)
);
CREATE INDEX IF NOT EXISTS job_ready ON jobs(status,available_at,created_at,job_id);
CREATE INDEX IF NOT EXISTS job_task ON jobs(project_id,task_id,created_at,job_id);
CREATE TABLE IF NOT EXISTS evaluations (
  project_id TEXT NOT NULL, task_id TEXT NOT NULL, job_id TEXT NOT NULL,
  evaluation_id TEXT NOT NULL, task_revision INTEGER NOT NULL,
  context_digest TEXT NOT NULL, verdict TEXT NOT NULL
    CHECK(verdict IN ('accepted','failed','insufficient')),
  criteria TEXT NOT NULL, reason TEXT NOT NULL, created_at TEXT NOT NULL,
  PRIMARY KEY(project_id,evaluation_id), UNIQUE(project_id,job_id),
  FOREIGN KEY(project_id,task_id,job_id)
    REFERENCES jobs(project_id,task_id,job_id)
);
CREATE INDEX IF NOT EXISTS evaluation_task
  ON evaluations(project_id,task_id,created_at,evaluation_id);
"""


class PlatformNotFound(ValueError):
    pass


class PlatformConflict(ValueError):
    pass


class PlatformDenied(ValueError):
    pass


def _identity(value, name):
    if not isinstance(value, str) or not _ID.fullmatch(value):
        raise ValueError(f"Invalid {name}")
    return value


def _label(value, name, length=160):
    if (
        not isinstance(value, str)
        or not value
        or len(value) > length
        or value != value.strip()
        or any(ord(c) < 32 or ord(c) == 127 for c in value)
    ):
        raise ValueError(f"Invalid {name}")
    value.encode("utf-8")
    return value


def _number(value, name, minimum=1, maximum=2**63 - 1):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError(f"Invalid {name}")
    return value


def _choice(value, options, name):
    if not isinstance(value, str) or value not in options:
        raise ValueError(f"Invalid {name}")
    return value


def _sha(value, pattern, name):
    if not isinstance(value, str) or not pattern.fullmatch(value):
        raise ValueError(f"Invalid {name}")
    return value


def _json(value):
    return json.dumps(
        value, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False
    )


def _digest(value):
    return hashlib.sha256(_json(value).encode("ascii")).hexdigest()


def _time(value):
    if value is None:
        return None
    if not isinstance(value, str) or len(value) > 48:
        raise ValueError("Invalid occurred_at")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            raise ValueError("Expected a timezone")
        return parsed.astimezone(timezone.utc).isoformat()
    except (ValueError, OverflowError):
        raise ValueError("Invalid occurred_at") from None


def _exact_keys(value, names, name):
    if not isinstance(value, dict) or set(value) != set(names):
        raise ValueError(f"Invalid {name}")


def _criteria(value):
    if not isinstance(value, list) or not 1 <= len(value) <= MAX_CRITERIA:
        raise ValueError("Invalid criteria")
    result = []
    seen = set()
    for criterion in value:
        _exact_keys(
            criterion,
            {"criterion_id", "kind", "repository_id", "sha", "run_id", "attempt"},
            "criterion",
        )
        identifier = _identity(criterion["criterion_id"], "criterion_id")
        if identifier in seen:
            raise ValueError("Duplicate criterion_id")
        seen.add(identifier)
        _choice(criterion["kind"], {"ci_success"}, "criterion kind")
        _number(criterion["repository_id"], "repository_id")
        _sha(criterion["sha"], _SHA, "sha")
        _number(criterion["run_id"], "run_id")
        _number(criterion["attempt"], "attempt")
        result.append(dict(criterion))
    return result


def _event(value, source_kind):
    required = {"source_event_id", "event_type", "task_id", "attributes"}
    optional = {"schema_version", "occurred_at", "session_id", "trace_id", "span_id"}
    if (
        not isinstance(value, dict)
        or not required <= set(value)
        or set(value) - required - optional
    ):
        raise ValueError("Invalid event envelope")
    version = value.get("schema_version", 1)
    _number(version, "schema_version", 1, 1)
    event_type = _choice(
        value["event_type"],
        _AGENT_EVENTS if source_kind == "agent" else {"ci.observed"},
        "event_type",
    )
    event = {
        "schema_version": version,
        "source_event_id": _identity(value["source_event_id"], "source_event_id"),
        "event_type": event_type,
        "task_id": _identity(value["task_id"], "task_id"),
        "occurred_at": _time(value.get("occurred_at")),
    }
    for key in ("session_id", "trace_id", "span_id"):
        event[key] = None if value.get(key) is None else _identity(value[key], key)
    if event["span_id"] and not event["trace_id"]:
        raise ValueError("span_id requires trace_id")
    if event_type == "agent.span" and not (event["trace_id"] and event["span_id"]):
        raise ValueError("agent.span requires trace_id and span_id")
    attrs = value["attributes"]
    if event_type in {"task.started", "task.ended"}:
        _exact_keys(attrs, set(), "attributes")
    elif event_type == "agent.claim":
        _exact_keys(attrs, {"criterion_id", "asserted"}, "attributes")
        _identity(attrs["criterion_id"], "criterion_id")
        _choice(attrs["asserted"], {"completed", "failed"}, "asserted")
    elif event_type == "agent.span":
        _exact_keys(attrs, {"operation", "status"}, "attributes")
        _choice(attrs["operation"], {"model", "tool", "test", "other"}, "operation")
        _choice(
            attrs["status"], {"started", "completed", "failed", "unknown"}, "status"
        )
    elif event_type == "artifact.observed":
        _exact_keys(attrs, {"artifact_id", "sha256"}, "attributes")
        _identity(attrs["artifact_id"], "artifact_id")
        _sha(attrs["sha256"], _DIGEST, "sha256")
    elif event_type == "guard.decision.recorded":
        _exact_keys(attrs, {"stage", "decision", "coverage_complete"}, "attributes")
        _choice(attrs["stage"], {"input", "output"}, "stage")
        _choice(attrs["decision"], {"allow", "redact", "block", "hold"}, "decision")
        if type(attrs["coverage_complete"]) is not bool:
            raise ValueError("Invalid coverage_complete")
    else:
        _exact_keys(
            attrs,
            {"repository_id", "sha", "run_id", "attempt", "status", "conclusion"},
            "attributes",
        )
        _number(attrs["repository_id"], "repository_id")
        _sha(attrs["sha"], _SHA, "sha")
        _number(attrs["run_id"], "run_id")
        _number(attrs["attempt"], "attempt")
        if attrs["status"] is not None:
            _choice(attrs["status"], _CI_STATUSES, "status")
        if attrs["conclusion"] is not None:
            _choice(attrs["conclusion"], _CI_CONCLUSIONS, "conclusion")
    event["attributes"] = dict(attrs)
    return event


class PlatformStore:
    def __init__(self, path, *, clock=None):
        self.path = Path(path).expanduser().resolve()
        self.clock = clock or time.time
        self.path.parent.mkdir(parents=True, exist_ok=True)
        try:
            descriptor = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            pass
        else:
            os.close(descriptor)
        db = self._connect()
        try:
            db.execute("BEGIN IMMEDIATE")
            tables = {
                row[0]
                for row in db.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
                )
            }
            if tables and "platform_schema" not in tables:
                raise ValueError("Expected a dedicated FORGEDAN platform database")
            if "platform_schema" in tables:
                versions = [
                    row[0] for row in db.execute("SELECT version FROM platform_schema")
                ]
                if versions != [SCHEMA_VERSION]:
                    raise ValueError("Unsupported platform database version")
            db.execute("COMMIT")
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript("BEGIN IMMEDIATE; " + _SCHEMA)
            db.execute(
                "INSERT OR IGNORE INTO platform_schema VALUES(?,?)",
                (SCHEMA_VERSION, self._at()),
            )
            db.execute("COMMIT")
        finally:
            if db.in_transaction:
                db.rollback()
            db.close()

    def _now(self):
        return int(self.clock())

    def _at(self):
        return datetime.fromtimestamp(self.clock(), timezone.utc).isoformat()

    def _connect(self):
        db = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA synchronous=FULL")
        db.execute("PRAGMA secure_delete=ON")
        return db

    @contextmanager
    def _db(self, write=False):
        db = self._connect()
        try:
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    @staticmethod
    def _page(limit, offset):
        return _number(limit, "limit", 1, 200), _number(offset, "offset", 0)

    @staticmethod
    def _project(db, project_id):
        row = db.execute(
            "SELECT * FROM projects WHERE project_id=?",
            (_identity(project_id, "project_id"),),
        ).fetchone()
        if row is None:
            raise PlatformNotFound("Project not found")
        result = dict(row)
        result["active"] = bool(result["active"])
        return result

    @staticmethod
    def _source_row(db, project_id, source_id):
        row = db.execute(
            "SELECT * FROM sources WHERE project_id=? AND source_id=?",
            (project_id, _identity(source_id, "source_id")),
        ).fetchone()
        if row is None:
            raise PlatformNotFound("Source not found")
        return row

    @staticmethod
    def _source_public(row):
        result = dict(row)
        del result["token_hash"]
        del result["repo_key"]
        result["active"] = bool(result["active"])
        return result

    @staticmethod
    def _task_row(db, project_id, task_id):
        row = db.execute(
            "SELECT * FROM tasks WHERE project_id=? AND task_id=?",
            (project_id, _identity(task_id, "task_id")),
        ).fetchone()
        if row is None:
            raise PlatformNotFound("Task not found")
        return row

    @staticmethod
    def _evaluation_public(row, current_revision):
        result = dict(row)
        result["criteria"] = json.loads(result["criteria"])
        result["stale"] = row["task_revision"] != current_revision
        result["current"] = not result["stale"]
        return result

    def _task_public(self, db, row):
        result = dict(row)
        key = (row["project_id"], row["task_id"])
        result["criteria"] = [
            dict(item)
            for item in db.execute(
                "SELECT criterion_id,kind,repository_id,sha,run_id,attempt FROM criteria "
                "WHERE project_id=? AND task_id=? ORDER BY position",
                key,
            )
        ]
        latest = db.execute(
            "SELECT evaluation_id,verdict,created_at,task_revision FROM evaluations "
            "WHERE project_id=? AND task_id=? ORDER BY rowid DESC LIMIT 1",
            key,
        ).fetchone()
        if latest:
            latest = dict(latest)
            latest["stale"] = latest["task_revision"] != row["task_revision"]
            latest["current"] = not latest["stale"]
        result["latest_evaluation"] = latest
        return result

    @staticmethod
    def _event_public(row):
        result = dict(row)
        result["attributes"] = json.loads(result["attributes"])
        result["source_active"] = bool(result["source_active"])
        return result

    def create_project(self, name):
        project_id = uuid4().hex
        with self._db(write=True) as db:
            db.execute(
                "INSERT INTO projects VALUES(?,?,1,?)",
                (project_id, _label(name, "name"), self._at()),
            )
            return self._project(db, project_id)

    def get_project(self, project_id):
        with self._db() as db:
            return self._project(db, project_id)

    def list_projects(self, limit=100, offset=0):
        with self._db() as db:
            rows = db.execute(
                "SELECT * FROM projects ORDER BY rowid LIMIT ? OFFSET ?",
                self._page(limit, offset),
            )
            return [{**dict(row), "active": bool(row["active"])} for row in rows]

    def create_source(self, project_id, kind, name, repository_id=None, repo=None):
        kind = _choice(kind, {"agent", "github"}, "source kind")
        name = _label(name, "name")
        token = None
        if kind == "github":
            _number(repository_id, "repository_id")
            _sha(repo, _REPO, "repo")
        else:
            if repository_id is not None or repo is not None:
                raise ValueError("Agent source cannot bind a repository")
            token = secrets.token_urlsafe(32)
        source_id = uuid4().hex
        token_hash = (
            hashlib.sha256(token.encode("ascii")).hexdigest() if token else None
        )
        with self._db(write=True) as db:
            if not self._project(db, project_id)["active"]:
                raise PlatformDenied("Project is inactive")
            try:
                db.execute(
                    "INSERT INTO sources VALUES(?,?,?,?,?,?,?,?,1,1,?)",
                    (
                        project_id,
                        source_id,
                        kind,
                        name,
                        repository_id,
                        repo,
                        repo.casefold() if repo else None,
                        token_hash,
                        self._at(),
                    ),
                )
            except sqlite3.IntegrityError:
                raise PlatformConflict(
                    "An active source already binds this repository"
                ) from None
            result = self._source_public(self._source_row(db, project_id, source_id))
            if token:
                result["token"] = token
            return result

    def get_source(self, project_id, source_id):
        with self._db() as db:
            self._project(db, project_id)
            return self._source_public(self._source_row(db, project_id, source_id))

    def list_sources(self, project_id, limit=100, offset=0):
        with self._db() as db:
            self._project(db, project_id)
            return [
                self._source_public(row)
                for row in db.execute(
                    "SELECT * FROM sources WHERE project_id=? ORDER BY rowid LIMIT ? OFFSET ?",
                    (project_id, *self._page(limit, offset)),
                )
            ]

    def revoke_source(self, project_id, source_id):
        with self._db(write=True) as db:
            self._project(db, project_id)
            source = self._source_row(db, project_id, source_id)
            if source["active"]:
                now = self._at()
                db.execute(
                    "UPDATE sources SET active=0, revision=revision+1 "
                    "WHERE project_id=? AND source_id=?",
                    (project_id, source_id),
                )
                db.execute(
                    "UPDATE jobs SET status='cancelled',lease_owner=NULL,"
                    "lease_expires_at=NULL,error_class='source_revoked',updated_at=? "
                    "WHERE project_id=? AND source_id=? "
                    "AND status IN ('queued','running','retry_wait')",
                    (now, project_id, source_id),
                )
                kinds = sorted(_ANALYSIS_EVENTS)
                placeholders = ",".join("?" for _ in kinds)
                db.execute(
                    "UPDATE tasks SET task_revision=task_revision+1,updated_at=? "
                    "WHERE project_id=? AND task_id IN ("
                    "SELECT task_id FROM events WHERE project_id=? AND source_id=? "
                    f"AND event_type IN ({placeholders}) "
                    "UNION SELECT task_id FROM criteria WHERE project_id=? AND repository_id=?)",
                    (
                        now,
                        project_id,
                        project_id,
                        source_id,
                        *kinds,
                        project_id,
                        source["repository_id"],
                    ),
                )
            return self._source_public(self._source_row(db, project_id, source_id))

    def create_task(self, project_id, title, criteria):
        title = _label(title, "title", 240)
        requirements = _criteria(criteria)
        task_id = uuid4().hex
        now = self._at()
        with self._db(write=True) as db:
            if not self._project(db, project_id)["active"]:
                raise PlatformDenied("Project is inactive")
            for requirement in requirements:
                if not db.execute(
                    "SELECT 1 FROM sources WHERE project_id=? AND kind='github' "
                    "AND active=1 AND repository_id=?",
                    (project_id, requirement["repository_id"]),
                ).fetchone():
                    raise PlatformDenied("Criterion requires an authorized repository")
            db.execute(
                "INSERT INTO tasks VALUES(?,?,?,1,?,?)",
                (project_id, task_id, title, now, now),
            )
            db.executemany(
                "INSERT INTO criteria VALUES(?,?,?,?,?,?,?,?,?)",
                [
                    (
                        project_id,
                        task_id,
                        item["criterion_id"],
                        item["kind"],
                        item["repository_id"],
                        item["sha"],
                        item["run_id"],
                        item["attempt"],
                        index,
                    )
                    for index, item in enumerate(requirements)
                ],
            )
            return self._task_public(db, self._task_row(db, project_id, task_id))

    def list_tasks(self, project_id, limit=100, offset=0):
        with self._db() as db:
            self._project(db, project_id)
            return [
                self._task_public(db, row)
                for row in db.execute(
                    "SELECT * FROM tasks WHERE project_id=? ORDER BY rowid LIMIT ? OFFSET ?",
                    (project_id, *self._page(limit, offset)),
                )
            ]

    def _events(self, db, project_id, task_id, current_only=False):
        query = (
            "SELECT e.*,s.kind AS source_kind,"
            "(s.active=1 AND s.revision=e.source_revision) AS source_active "
            "FROM events e JOIN sources s ON s.project_id=e.project_id "
            "AND s.source_id=e.source_id WHERE e.project_id=? AND e.task_id=?"
        )
        params = [project_id, task_id]
        if current_only:
            kinds = sorted(_ANALYSIS_EVENTS)
            query += (
                " AND s.active=1 AND s.revision=e.source_revision "
                "AND e.event_type IN (" + ",".join("?" for _ in kinds) + ")"
            )
            params.extend(kinds)
        return [
            self._event_public(row)
            for row in db.execute(query + " ORDER BY e.sequence", params)
        ]

    @staticmethod
    def _related(db, project_id, task_id, table):
        keys = {
            "sessions": ("session_id",),
            "traces": ("trace_id",),
            "spans": ("trace_id", "span_id"),
        }[table]
        on = " AND ".join(f"r.{key}=e.{key}" for key in keys)
        return [
            dict(row)
            for row in db.execute(
                f"SELECT DISTINCT r.* FROM {table} r JOIN events e ON "
                "r.project_id=e.project_id AND r.source_id=e.source_id AND "
                + on
                + " WHERE e.project_id=? AND e.task_id=? ORDER BY r.created_at",
                (project_id, task_id),
            )
        ]

    @staticmethod
    def _projections(events):
        return {
            "events": events,
            "claims": [
                event for event in events if event["event_type"] == "agent.claim"
            ],
            "evidence": [
                event for event in events if event["event_type"] == "ci.observed"
            ],
            "artifacts": [
                event for event in events if event["event_type"] == "artifact.observed"
            ],
        }

    def get_task(self, project_id, task_id):
        with self._db() as db:
            task = self._task_public(db, self._task_row(db, project_id, task_id))
            result = {
                "task": task,
                **self._projections(self._events(db, project_id, task_id)),
            }
            result["evaluations"] = [
                self._evaluation_public(row, task["task_revision"])
                for row in db.execute(
                    "SELECT * FROM evaluations WHERE project_id=? AND task_id=? "
                    "ORDER BY rowid DESC LIMIT 100",
                    (project_id, task_id),
                )
            ]
            for table in ("sessions", "traces", "spans"):
                result[table] = self._related(db, project_id, task_id, table)
            result["jobs"] = [
                dict(row)
                for row in db.execute(
                    "SELECT * FROM jobs WHERE project_id=? AND task_id=? "
                    "ORDER BY rowid DESC LIMIT 200",
                    (project_id, task_id),
                )
            ]
            return result

    def _authorize(self, db, project_id, source_id, token, trusted):
        project = self._project(db, project_id)
        source = self._source_row(db, project_id, source_id)
        if not project["active"] or not source["active"]:
            raise PlatformDenied("Source is inactive")
        if trusted:
            if source["kind"] != "github":
                raise PlatformDenied("Expected an authorized GitHub source")
        else:
            if (
                source["kind"] != "agent"
                or not isinstance(token, str)
                or len(token) > 128
            ):
                raise PlatformDenied("Invalid source credential")
            try:
                digest = hashlib.sha256(token.encode("ascii")).hexdigest()
            except UnicodeEncodeError:
                raise PlatformDenied("Invalid source credential") from None
            if not hmac.compare_digest(source["token_hash"], digest):
                raise PlatformDenied("Invalid source credential")
        return source

    def _bind_context(self, db, project_id, source_id, event, now):
        scope = (project_id, source_id)
        session = event["session_id"]
        trace = event["trace_id"]
        span = event["span_id"]
        if session:
            db.execute(
                "INSERT OR IGNORE INTO sessions VALUES(?,?,?,?)", (*scope, session, now)
            )
        if trace:
            db.execute(
                "INSERT OR IGNORE INTO traces VALUES(?,?,?,?,?)",
                (*scope, trace, session, now),
            )
            saved = db.execute(
                "SELECT session_id FROM traces WHERE project_id=? "
                "AND source_id=? AND trace_id=?",
                (*scope, trace),
            ).fetchone()[0]
            if session and saved and saved != session:
                raise PlatformConflict("Trace is already bound to another session")
            if session and saved is None:
                db.execute(
                    "UPDATE traces SET session_id=? WHERE project_id=? AND source_id=? "
                    "AND trace_id=?",
                    (session, *scope, trace),
                )
        if span:
            db.execute(
                "INSERT OR IGNORE INTO spans VALUES(?,?,?,?,?)",
                (*scope, trace, span, now),
            )

    def _accept_event(self, db, source, event):
        project_id, source_id = source["project_id"], source["source_id"]
        scope = (project_id, source_id)
        digest = _digest(event)
        now = self._at()
        previous = db.execute(
            "SELECT e.event_id,e.digest,j.job_id FROM events e LEFT JOIN jobs j "
            "ON j.project_id=e.project_id AND j.source_id=e.source_id AND j.event_id=e.event_id "
            "WHERE e.project_id=? AND e.source_id=? AND e.source_event_id=?",
            (*scope, event["source_event_id"]),
        ).fetchone()
        result = {"source_event_id": event["source_event_id"]}
        if previous:
            status = "duplicate" if previous["digest"] == digest else "conflict"
            if status == "conflict":
                key = (*scope, event["source_event_id"])
                db.execute(
                    "INSERT OR IGNORE INTO conflicts SELECT ?,?,?,?,? WHERE "
                    "(SELECT count(*) FROM conflicts WHERE project_id=? AND source_id=? "
                    "AND source_event_id=?)<?",
                    (*key, digest, now, *key, MAX_CONFLICTS_PER_EVENT),
                )
            return {
                **result,
                "status": status,
                "event_id": previous["event_id"],
                "job_id": previous["job_id"],
            }

        task_id = event["task_id"]
        self._task_row(db, project_id, task_id)
        event_type, attrs = event["event_type"], event["attributes"]
        task_key = (project_id, task_id)
        if (
            event_type == "agent.claim"
            and not db.execute(
                "SELECT 1 FROM criteria WHERE project_id=? AND task_id=? AND criterion_id=?",
                (*task_key, attrs["criterion_id"]),
            ).fetchone()
        ):
            raise ValueError("Claim requires an existing task criterion")
        if event_type == "ci.observed" and (
            attrs["repository_id"] != source["repository_id"]
            or not db.execute(
                "SELECT 1 FROM criteria WHERE project_id=? AND task_id=? AND repository_id=?",
                (*task_key, attrs["repository_id"]),
            ).fetchone()
        ):
            raise PlatformDenied(
                "CI observation is outside the authorized task repository"
            )
        if (
            db.execute(
                "SELECT count(*) FROM events WHERE project_id=? AND task_id=?", task_key
            ).fetchone()[0]
            >= MAX_TASK_EVENTS
        ):
            raise ValueError("Task event capacity reached")
        schedule = event_type in _ANALYSIS_EVENTS
        if (
            schedule
            and db.execute(
                "SELECT count(*) FROM jobs WHERE project_id=? "
                "AND status IN ('queued','running','retry_wait')",
                (project_id,),
            ).fetchone()[0]
            >= MAX_ACTIVE_JOBS_PER_PROJECT
        ):
            raise ValueError("Project job capacity reached")

        self._bind_context(db, *scope, event, now)
        event_id = uuid4().hex
        db.execute(
            "INSERT INTO events(project_id,source_id,task_id,event_id,source_event_id,"
            "schema_version,event_type,source_revision,occurred_at,received_at,session_id,"
            "trace_id,span_id,attributes,digest) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                *scope,
                task_id,
                event_id,
                event["source_event_id"],
                event["schema_version"],
                event_type,
                source["revision"],
                event["occurred_at"],
                now,
                event["session_id"],
                event["trace_id"],
                event["span_id"],
                _json(attrs),
                digest,
            ),
        )
        job_id = None
        if schedule:
            job_id = uuid4().hex
            db.execute(
                "INSERT INTO jobs(project_id,source_id,task_id,job_id,event_id,job_type,"
                "source_revision,status,attempt,max_attempts,lease_epoch,available_at,"
                "created_at,updated_at) VALUES(?,?,?,?,?,'task.evaluate',?,'queued',0,?,0,?,?,?)",
                (
                    *scope,
                    task_id,
                    job_id,
                    event_id,
                    source["revision"],
                    MAX_ATTEMPTS,
                    self._now(),
                    now,
                    now,
                ),
            )
        db.execute(
            "UPDATE tasks SET task_revision=task_revision+?,updated_at=? "
            "WHERE project_id=? AND task_id=?",
            (int(schedule), now, *task_key),
        )
        return {**result, "status": "accepted", "event_id": event_id, "job_id": job_id}

    def _ingest(self, project_id, source_id, events, token=None, trusted=False):
        if not isinstance(events, list) or not 1 <= len(events) <= MAX_BATCH_EVENTS:
            raise ValueError("Invalid event batch")
        with self._db() as db:
            self._authorize(db, project_id, source_id, token, trusted)
        counts = {"accepted": 0, "duplicate": 0, "conflict": 0, "rejected": 0}
        items = []
        for submitted in events:
            raw_id = (
                submitted.get("source_event_id")
                if isinstance(submitted, dict)
                else None
            )
            if not isinstance(raw_id, str) or not _ID.fullmatch(raw_id):
                raw_id = None
            try:
                with self._db(write=True) as db:
                    source = self._authorize(db, project_id, source_id, token, trusted)
                    event = _event(submitted, source["kind"])
                    result = self._accept_event(db, source, event)
            except ValueError as exc:
                result = {
                    "source_event_id": raw_id,
                    "status": "rejected",
                    "error": str(exc),
                }
            counts[result["status"]] += 1
            items.append(result)
        return {"items": items, "counts": counts}

    def ingest_batch(self, project_id, source_id, token, events):
        return self._ingest(project_id, source_id, events, token=token)

    def ingest_trusted(self, project_id, source_id, events):
        return self._ingest(project_id, source_id, events, trusted=True)

    def get_job(self, project_id, job_id):
        with self._db() as db:
            self._project(db, project_id)
            row = db.execute(
                "SELECT * FROM jobs WHERE project_id=? AND job_id=?",
                (project_id, _identity(job_id, "job_id")),
            ).fetchone()
            if not row:
                raise PlatformNotFound("Job not found")
            return dict(row)

    def list_jobs(self, project_id, limit=100, offset=0):
        with self._db() as db:
            self._project(db, project_id)
            return [
                dict(row)
                for row in db.execute(
                    "SELECT * FROM jobs WHERE project_id=? ORDER BY rowid LIMIT ? OFFSET ?",
                    (project_id, *self._page(limit, offset)),
                )
            ]

    def claim_job(self, worker_id, *, lease_seconds=30):
        worker_id = _identity(worker_id, "worker_id")
        lease_seconds = _number(lease_seconds, "lease_seconds", 1, 600)
        with self._db(write=True) as db:
            now, at = self._now(), self._at()
            db.execute(
                "UPDATE jobs SET status=CASE WHEN attempt>=max_attempts THEN 'failed' "
                "ELSE 'retry_wait' END,lease_owner=NULL,lease_expires_at=NULL,available_at=?,"
                "error_class='lease_expired',updated_at=? WHERE status='running' "
                "AND lease_expires_at<=?",
                (now, at, now),
            )
            db.execute(
                "UPDATE jobs SET status='cancelled',lease_owner=NULL,lease_expires_at=NULL,"
                "error_class='source_revoked',updated_at=? "
                "WHERE status IN ('queued','retry_wait','running') AND NOT EXISTS ("
                "SELECT 1 FROM sources s JOIN projects p ON p.project_id=s.project_id "
                "WHERE s.project_id=jobs.project_id AND s.source_id=jobs.source_id "
                "AND s.active=1 AND s.revision=jobs.source_revision AND p.active=1)",
                (at,),
            )
            job = db.execute(
                "SELECT * FROM jobs WHERE status IN ('queued','retry_wait') "
                "AND available_at<=? AND attempt<max_attempts "
                "ORDER BY available_at,created_at,rowid LIMIT 1",
                (now,),
            ).fetchone()
            if job is None:
                return None
            key = (job["project_id"], job["job_id"])
            db.execute(
                "UPDATE jobs SET status='running',attempt=attempt+1,"
                "lease_epoch=lease_epoch+1,lease_owner=?,lease_expires_at=?,"
                "updated_at=?,error_class=NULL WHERE project_id=? AND job_id=?",
                (worker_id, now + lease_seconds, at, *key),
            )
            return dict(
                db.execute(
                    "SELECT * FROM jobs WHERE project_id=? AND job_id=?", key
                ).fetchone()
            )

    def _lease_row(self, db, lease, now):
        if not isinstance(lease, dict):
            raise ValueError("Invalid lease")
        key = (
            _identity(lease.get("project_id"), "project_id"),
            _identity(lease.get("source_id"), "source_id"),
            _identity(lease.get("job_id"), "job_id"),
            _identity(lease.get("lease_owner"), "lease_owner"),
            _number(lease.get("lease_epoch"), "lease_epoch"),
        )
        return db.execute(
            "SELECT j.* FROM jobs j JOIN sources s ON s.project_id=j.project_id "
            "AND s.source_id=j.source_id JOIN projects p ON p.project_id=j.project_id "
            "WHERE j.project_id=? AND j.source_id=? AND j.job_id=? AND j.lease_owner=? "
            "AND j.lease_epoch=? AND j.status='running' AND j.lease_expires_at>? "
            "AND s.active=1 AND s.revision=j.source_revision AND p.active=1",
            (*key, now),
        ).fetchone()

    def renew_job(self, lease, *, lease_seconds=30):
        lease_seconds = _number(lease_seconds, "lease_seconds", 1, 600)
        with self._db(write=True) as db:
            now = self._now()
            row = self._lease_row(db, lease, now)
            if row is None:
                return False
            db.execute(
                "UPDATE jobs SET lease_expires_at=?,updated_at=? "
                "WHERE project_id=? AND job_id=?",
                (
                    max(now + lease_seconds, row["lease_expires_at"]),
                    self._at(),
                    row["project_id"],
                    row["job_id"],
                ),
            )
            return True

    def _context(self, db, job):
        project_id, task_id = job["project_id"], job["task_id"]
        task = self._task_public(db, self._task_row(db, project_id, task_id))
        events = self._events(db, project_id, task_id, current_only=True)
        digest = _digest(
            {
                "project_id": project_id,
                "task_id": task_id,
                "task_revision": task["task_revision"],
                "criteria": task["criteria"],
                "events": [
                    {
                        "event_id": e["event_id"],
                        "digest": e["digest"],
                        "source_revision": e["source_revision"],
                    }
                    for e in events
                ],
            }
        )
        return {
            "task": task,
            **self._projections(events),
            "context_digest": digest,
            "task_revision": task["task_revision"],
        }

    def job_context(self, lease):
        with self._db() as db:
            row = self._lease_row(db, lease, self._now())
            if row is None:
                raise PlatformDenied("Job lease is inactive")
            return self._context(db, row)

    def _failure(self, db, row, error_class, retryable):
        retry = retryable and row["attempt"] < row["max_attempts"]
        available_at = (
            self._now() + min(60, 2 ** row["attempt"]) if retry else self._now()
        )
        db.execute(
            "UPDATE jobs SET status=?,available_at=?,updated_at=?,error_class=?,"
            "lease_owner=NULL,lease_expires_at=NULL WHERE project_id=? AND job_id=?",
            (
                "retry_wait" if retry else "failed",
                available_at,
                self._at(),
                error_class,
                row["project_id"],
                row["job_id"],
            ),
        )

    def fail_job(self, lease, error_class, *, retryable=True):
        _sha(error_class, _ERROR, "error_class")
        if type(retryable) is not bool:
            raise ValueError("Invalid retryable")
        with self._db(write=True) as db:
            row = self._lease_row(db, lease, self._now())
            if row is None:
                return False
            self._failure(db, row, error_class, retryable)
            return True

    @staticmethod
    def _assessment(evaluation, context):
        _exact_keys(
            evaluation,
            {"verdict", "criteria", "reason", "context_digest", "task_revision"},
            "evaluation",
        )
        verdict = _choice(
            evaluation["verdict"], {"accepted", "failed", "insufficient"}, "verdict"
        )
        _label(evaluation["reason"], "reason", 500)
        criteria = {item["criterion_id"]: item for item in context["task"]["criteria"]}
        observations = {item["event_id"]: item for item in context["evidence"]}
        reported = evaluation["criteria"]
        if not isinstance(reported, list) or len(reported) != len(criteria):
            raise ValueError("Evaluation criteria must match task")
        statuses = {}
        for item in reported:
            _exact_keys(
                item, {"criterion_id", "status", "evidence_ids"}, "evaluation criterion"
            )
            identifier = _identity(item["criterion_id"], "criterion_id")
            if identifier in statuses or identifier not in criteria:
                raise ValueError("Evaluation criteria must match task")
            status = _choice(
                item["status"],
                {"supported", "contradicted", "insufficient"},
                "criterion status",
            )
            evidence_ids = item["evidence_ids"]
            if (
                not isinstance(evidence_ids, list)
                or len(evidence_ids) > MAX_TASK_EVENTS
            ):
                raise ValueError("Invalid evidence_ids")
            selected = {_identity(eid, "evidence_id") for eid in evidence_ids}
            if (
                len(selected) != len(evidence_ids)
                or not selected <= observations.keys()
            ):
                raise ValueError("Evidence is unavailable in the current task context")
            criterion = criteria[identifier]
            positives, negatives = set(), set()
            for event_id, observation in observations.items():
                attrs = observation["attributes"]
                if (
                    any(
                        attrs[key] != criterion[key]
                        for key in ("repository_id", "sha", "run_id", "attempt")
                    )
                    or attrs["status"] != "completed"
                ):
                    continue
                if attrs["conclusion"] == "success":
                    positives.add(event_id)
                elif attrs["conclusion"] in _CI_NEGATIVES:
                    negatives.add(event_id)
            if status == "supported" and (
                not selected or not selected <= positives or negatives
            ):
                raise ValueError("Support requires exact, uncontradicted CI success")
            if status == "contradicted" and (
                not selected or not selected <= negatives or positives
            ):
                raise ValueError(
                    "Contradiction requires exact, uncontradicted CI failure"
                )
            statuses[identifier] = status
        expected = (
            "failed"
            if "contradicted" in statuses.values()
            else (
                "accepted"
                if all(status == "supported" for status in statuses.values())
                else "insufficient"
            )
        )
        if verdict != expected:
            raise ValueError("Evaluation verdict does not match criteria")

    def complete_job(self, lease, evaluation):
        if not isinstance(evaluation, dict):
            raise ValueError("Invalid evaluation")
        _sha(evaluation.get("context_digest"), _DIGEST, "context_digest")
        _number(evaluation.get("task_revision"), "task_revision")
        with self._db(write=True) as db:
            row = self._lease_row(db, lease, self._now())
            if row is None:
                return False
            context = self._context(db, row)
            if (
                evaluation["context_digest"] != context["context_digest"]
                or evaluation["task_revision"] != context["task_revision"]
            ):
                self._failure(db, row, "context_changed", True)
                return False
            self._assessment(evaluation, context)
            now = self._at()
            criteria_json = _json(evaluation["criteria"])
            reuse_key = (
                row["project_id"],
                row["task_id"],
                context["task_revision"],
                context["context_digest"],
                evaluation["verdict"],
                criteria_json,
                evaluation["reason"],
            )
            existing = db.execute(
                "SELECT evaluation_id FROM evaluations WHERE project_id=? AND task_id=? "
                "AND task_revision=? AND context_digest=? AND verdict=? AND criteria=? "
                "AND reason=? ORDER BY rowid DESC LIMIT 1",
                reuse_key,
            ).fetchone()
            if existing:
                evaluation_id = existing["evaluation_id"]
            else:
                evaluation_id = uuid4().hex
                db.execute(
                    "INSERT INTO evaluations VALUES(?,?,?,?,?,?,?,?,?,?)",
                    (
                        row["project_id"],
                        row["task_id"],
                        row["job_id"],
                        evaluation_id,
                        context["task_revision"],
                        context["context_digest"],
                        evaluation["verdict"],
                        criteria_json,
                        evaluation["reason"],
                        now,
                    ),
                )
            db.execute(
                "UPDATE jobs SET status='completed',result_ref=?,updated_at=?,"
                "lease_owner=NULL,lease_expires_at=NULL,error_class=NULL "
                "WHERE project_id=? AND job_id=?",
                (evaluation_id, now, row["project_id"], row["job_id"]),
            )
            return True
