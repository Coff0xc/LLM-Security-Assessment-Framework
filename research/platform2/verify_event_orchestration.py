"""FORGEDAN 2.0 architecture-only SQLite self-check.

Synthetic records only. No production imports, real data sources, network,
model calls, repository processing, dynamic job dispatch, or external actions.
Run with the Python standard library; temporary fixture databases are removed.
"""

from __future__ import annotations

import argparse
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import hashlib
import json
import multiprocessing
from pathlib import Path
import sqlite3
import sys
import tempfile
import time
from uuid import uuid4

SCHEMA = """
CREATE TABLE projects (
    project_id TEXT PRIMARY KEY,
    active INTEGER NOT NULL CHECK(active IN (0,1))
);
CREATE TABLE sources (
    project_id TEXT NOT NULL,
    source_id TEXT NOT NULL UNIQUE,
    active INTEGER NOT NULL CHECK(active IN (0,1)),
    auth_revision INTEGER NOT NULL CHECK(auth_revision > 0),
    PRIMARY KEY(project_id, source_id),
    FOREIGN KEY(project_id) REFERENCES projects(project_id)
);
CREATE TABLE events (
    project_id TEXT NOT NULL,
    source_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    source_event_id TEXT NOT NULL,
    digest TEXT NOT NULL,
    PRIMARY KEY(project_id, event_id),
    UNIQUE(project_id, source_id, event_id),
    UNIQUE(project_id, source_id, source_event_id),
    FOREIGN KEY(project_id, source_id) REFERENCES sources(project_id, source_id)
);
CREATE TABLE conflicts (
    project_id TEXT NOT NULL,
    source_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    submitted_digest TEXT NOT NULL,
    PRIMARY KEY(project_id, source_id, event_id, submitted_digest),
    FOREIGN KEY(project_id, source_id, event_id)
        REFERENCES events(project_id, source_id, event_id)
);
CREATE TABLE jobs (
    project_id TEXT NOT NULL,
    source_id TEXT NOT NULL,
    job_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    auth_revision INTEGER NOT NULL,
    state TEXT NOT NULL CHECK(state IN ('queued','running','completed')),
    attempt INTEGER NOT NULL DEFAULT 0,
    max_attempts INTEGER NOT NULL DEFAULT 3,
    epoch INTEGER NOT NULL DEFAULT 0,
    available_at INTEGER NOT NULL,
    owner TEXT,
    lease_expires_at INTEGER,
    PRIMARY KEY(project_id, job_id),
    UNIQUE(project_id, source_id, job_id),
    UNIQUE(project_id, source_id, event_id),
    UNIQUE(project_id, idempotency_key),
    FOREIGN KEY(project_id, source_id, event_id)
        REFERENCES events(project_id, source_id, event_id)
);
CREATE TABLE results (
    project_id TEXT NOT NULL,
    source_id TEXT NOT NULL,
    job_id TEXT NOT NULL,
    epoch INTEGER NOT NULL,
    outcome TEXT NOT NULL CHECK(outcome IN ('synthetic_verified','synthetic_denied')),
    PRIMARY KEY(project_id, job_id),
    FOREIGN KEY(project_id, source_id, job_id)
        REFERENCES jobs(project_id, source_id, job_id)
);
CREATE TABLE repositories (
    project_id TEXT NOT NULL,
    source_id TEXT NOT NULL,
    repository_id INTEGER NOT NULL,
    PRIMARY KEY(project_id, source_id, repository_id),
    FOREIGN KEY(project_id, source_id) REFERENCES sources(project_id, source_id)
);
CREATE TABLE ci_claims (
    project_id TEXT NOT NULL,
    claim_id TEXT NOT NULL,
    source_id TEXT NOT NULL,
    repository_id INTEGER NOT NULL,
    exact_sha TEXT NOT NULL CHECK(length(exact_sha)=40),
    run_id INTEGER NOT NULL,
    attempt INTEGER NOT NULL,
    PRIMARY KEY(project_id, claim_id),
    FOREIGN KEY(project_id, source_id, repository_id)
        REFERENCES repositories(project_id, source_id, repository_id)
);
CREATE TABLE ci_evidence (
    project_id TEXT NOT NULL,
    source_id TEXT NOT NULL,
    repository_id INTEGER NOT NULL,
    exact_sha TEXT NOT NULL CHECK(length(exact_sha)=40),
    run_id INTEGER NOT NULL,
    attempt INTEGER NOT NULL,
    completed INTEGER NOT NULL CHECK(completed IN (0,1)),
    conclusion TEXT NOT NULL CHECK(conclusion IN ('success','failure','pending')),
    complete_scope INTEGER NOT NULL CHECK(complete_scope IN (0,1)),
    PRIMARY KEY(project_id, source_id, repository_id, exact_sha, run_id, attempt),
    FOREIGN KEY(project_id, source_id, repository_id)
        REFERENCES repositories(project_id, source_id, repository_id)
);
"""


class ScopeDenied(ValueError):
    """The synthetic caller is outside the source binding."""


class InjectedFailure(RuntimeError):
    """A test fault before commit."""


@dataclass(frozen=True)
class Lease:
    project_id: str
    source_id: str
    job_id: str
    worker: str
    epoch: int
    attempt: int
    lease_expires_at: int


def connect(path):
    db = sqlite3.connect(path, timeout=10, isolation_level=None)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA synchronous=FULL")
    return db


@contextmanager
def transaction(path):
    db = connect(path)
    try:
        db.execute("BEGIN IMMEDIATE")
        yield db
        db.execute("COMMIT")
    except BaseException:
        if db.in_transaction:
            db.execute("ROLLBACK")
        raise
    finally:
        db.close()


@contextmanager
def reader(path):
    db = connect(path)
    try:
        yield db
    finally:
        db.close()


def new_fixture(path):
    with reader(path) as db:
        mode = db.execute("PRAGMA journal_mode=WAL").fetchone()[0]
        assert mode == "wal"
        db.executescript(SCHEMA)
    with transaction(path) as db:
        db.executemany(
            "INSERT INTO projects VALUES (?,1)", [("project-a",), ("project-b",)]
        )
        db.executemany(
            "INSERT INTO sources VALUES (?,?,1,1)",
            [
                ("project-a", "source-a1"),
                ("project-a", "source-a2"),
                ("project-b", "source-b1"),
            ],
        )
    return path


def synthetic_digest(payload):
    # The input only contains synthetic enum/boolean metadata. Real sensitive
    # payloads must use the separately designed minimization policy.
    encoded = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), allow_nan=False
    )
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def receive(
    path, source_id, claimed_project, source_event_id, payload, now=100, *, fault=None
):
    """Atomically receive synthetic metadata and queue a fixed fixture job."""
    digest = synthetic_digest(payload)
    with transaction(path) as db:
        source = db.execute(
            """
            SELECT s.project_id, s.auth_revision
            FROM sources s JOIN projects p USING(project_id)
            WHERE s.source_id=? AND s.active=1 AND p.active=1
            """,
            (source_id,),
        ).fetchone()
        if source is None or source["project_id"] != claimed_project:
            raise ScopeDenied("source binding does not authorize project")

        prior = db.execute(
            """SELECT e.event_id,e.digest,j.job_id
            FROM events e JOIN jobs j USING(project_id,source_id,event_id)
            WHERE e.project_id=? AND e.source_id=? AND e.source_event_id=?""",
            (claimed_project, source_id, source_event_id),
        ).fetchone()
        if prior is not None:
            if prior["digest"] == digest:
                return dict(
                    status="duplicate",
                    event_id=prior["event_id"],
                    job_id=prior["job_id"],
                )
            db.execute(
                "INSERT OR IGNORE INTO conflicts VALUES (?,?,?,?)",
                (claimed_project, source_id, prior["event_id"], digest),
            )
            return dict(
                status="conflict", event_id=prior["event_id"], job_id=prior["job_id"]
            )

        event_id, job_id = uuid4().hex, uuid4().hex
        db.execute(
            "INSERT INTO events VALUES (?,?,?,?,?)",
            (claimed_project, source_id, event_id, source_event_id, digest),
        )
        if fault == "after_event":
            raise InjectedFailure("before queue insert")
        idem = synthetic_digest({"event_id": event_id, "handler": "fixture-v1"})
        db.execute(
            """INSERT INTO jobs(
              project_id,source_id,job_id,event_id,idempotency_key,auth_revision,state,available_at
              ) VALUES (?,?,?,?,?,?,'queued',?)""",
            (
                claimed_project,
                source_id,
                job_id,
                event_id,
                idem,
                source["auth_revision"],
                now,
            ),
        )
        if fault == "after_job":
            raise InjectedFailure("before transaction commit")
        return dict(status="accepted", event_id=event_id, job_id=job_id)


def read_event(path, project_id, source_id, event_id):
    # This read is scoped in the application query; SQLite does not provide
    # row-level read security merely because composite foreign keys exist.
    with reader(path) as db:
        row = db.execute(
            "SELECT * FROM events WHERE project_id=? AND source_id=? AND event_id=?",
            (project_id, source_id, event_id),
        ).fetchone()
        return dict(row) if row else None


def claim(path, worker, now, duration=10):
    """Atomically acquire queued work or replace a logically expired lease."""
    with transaction(path) as db:
        row = db.execute(
            """
            SELECT j.* FROM jobs j
            JOIN sources s ON j.project_id=s.project_id AND j.source_id=s.source_id
            JOIN projects p ON j.project_id=p.project_id
            WHERE p.active=1 AND s.active=1 AND s.auth_revision=j.auth_revision
              AND j.attempt<j.max_attempts
              AND ((j.state='queued' AND j.available_at<=?)
                  OR (j.state='running' AND j.lease_expires_at<=?))
            ORDER BY j.available_at, j.job_id LIMIT 1
            """,
            (now, now),
        ).fetchone()
        if row is None:
            return None
        lease = Lease(
            row["project_id"],
            row["source_id"],
            row["job_id"],
            worker,
            row["epoch"] + 1,
            row["attempt"] + 1,
            now + duration,
        )
        updated = db.execute(
            """UPDATE jobs SET state='running',owner=?,epoch=?,attempt=?,lease_expires_at=?
               WHERE project_id=? AND source_id=? AND job_id=? AND epoch=?""",
            (
                lease.worker,
                lease.epoch,
                lease.attempt,
                lease.lease_expires_at,
                lease.project_id,
                lease.source_id,
                lease.job_id,
                row["epoch"],
            ),
        )
        assert updated.rowcount == 1
        return lease


def complete(path, lease, now, outcome="synthetic_verified"):
    """Only let a current and authorized lease commit its fixture outcome."""
    with transaction(path) as db:
        changed = db.execute(
            """
            UPDATE jobs SET state='completed',owner=NULL,lease_expires_at=NULL
            WHERE project_id=? AND source_id=? AND job_id=?
              AND state='running' AND owner=? AND epoch=? AND lease_expires_at>?
              AND EXISTS (
                SELECT 1 FROM sources s JOIN projects p USING(project_id)
                WHERE s.project_id=jobs.project_id AND s.source_id=jobs.source_id
                AND s.active=1 AND p.active=1 AND s.auth_revision=jobs.auth_revision
              )
            """,
            (
                lease.project_id,
                lease.source_id,
                lease.job_id,
                lease.worker,
                lease.epoch,
                now,
            ),
        )
        if changed.rowcount != 1:
            return False
        db.execute(
            "INSERT INTO results VALUES (?,?,?,?,?)",
            (lease.project_id, lease.source_id, lease.job_id, lease.epoch, outcome),
        )
        return True


def state(path, job_id):
    with reader(path) as db:
        return dict(
            db.execute("SELECT * FROM jobs WHERE job_id=?", (job_id,)).fetchone()
        )


def counts(path):
    with reader(path) as db:
        return {
            table: db.execute("SELECT COUNT(*) FROM " + table).fetchone()[0]
            for table in ("events", "jobs", "conflicts", "results")
        }


def _must_reject_fk(path, sql, values):
    try:
        with transaction(path) as db:
            db.execute(sql, values)
    except sqlite3.IntegrityError as error:
        assert "FOREIGN KEY" in str(error).upper()
    else:
        raise AssertionError("cross-scope relation accepted by database")


def _worker_claim(path, worker, now, mailbox, barrier=None):
    if barrier is not None:
        barrier.wait(timeout=15)
    lease = claim(path, worker, now)
    mailbox.put(asdict(lease) if lease else None)


def _claim_processes(path, workers, now):
    # Workers are known fixture functions launched only by this self-test.
    # Event contents and queued records are never used to dispatch code.
    context = multiprocessing.get_context("spawn")
    mailbox = context.Queue()
    barrier = context.Barrier(len(workers)) if len(workers) > 1 else None
    processes = [
        context.Process(
            target=_worker_claim, args=(str(path), worker, now, mailbox, barrier)
        )
        for worker in workers
    ]
    try:
        for process in processes:
            process.start()
        result = [mailbox.get(timeout=25) for _ in processes]
        for process in processes:
            process.join(timeout=15)
            assert not process.is_alive() and process.exitcode == 0
        return [Lease(**item) if item else None for item in result]
    finally:
        for process in processes:
            if process.is_alive():
                process.terminate()
                process.join(timeout=5)
        mailbox.close()
        mailbox.join_thread()


def case_isolation(path):
    a1 = receive(path, "source-a1", "project-a", "same-id", {"kind": "synthetic"})
    a2 = receive(path, "source-a2", "project-a", "same-id", {"kind": "synthetic"})
    b1 = receive(path, "source-b1", "project-b", "same-id", {"kind": "synthetic"})
    assert all(row["status"] == "accepted" for row in (a1, a2, b1))
    assert len({row["event_id"] for row in (a1, a2, b1)}) == 3
    assert read_event(path, "project-a", "source-a1", a1["event_id"])
    assert read_event(path, "project-a", "source-a2", a1["event_id"]) is None
    assert read_event(path, "project-b", "source-b1", a1["event_id"]) is None
    try:
        receive(path, "source-a1", "project-b", "forged-project", {"kind": "synthetic"})
    except ScopeDenied:
        pass
    else:
        raise AssertionError("source identity authorized another project")

    _must_reject_fk(
        path,
        "INSERT INTO events VALUES (?,?,?,?,?)",
        ("project-b", "source-a1", "other-event", "cross-scope", "x"),
    )
    _must_reject_fk(
        path,
        """INSERT INTO jobs(project_id,source_id,job_id,event_id,idempotency_key,auth_revision,state,available_at)
           VALUES (?,?,?,?,?,1,'queued',100)""",
        ("project-a", "source-a2", "foreign-job", a1["event_id"], "cross-source"),
    )
    _must_reject_fk(
        path,
        """INSERT INTO jobs(project_id,source_id,job_id,event_id,idempotency_key,auth_revision,state,available_at)
           VALUES (?,?,?,?,?,1,'queued',100)""",
        ("project-b", "source-b1", "foreign-job", a1["event_id"], "cross-project"),
    )
    _must_reject_fk(
        path,
        "INSERT INTO results VALUES (?,?,?,1,'synthetic_verified')",
        ("project-b", "source-b1", a1["job_id"]),
    )
    assert counts(path) == {"events": 3, "jobs": 3, "conflicts": 0, "results": 0}
    return {
        "cross_scope_foreign_key_rejections": 4,
        "source_binding_rejection": True,
        "scoped_reads_isolated": True,
        "distinct_source_events": 3,
        "row_counts": counts(path),
    }


def case_idempotency(path):
    first = receive(
        path, "source-a1", "project-a", "evt", {"kind": "synthetic", "ok": True}
    )
    duplicate = receive(
        path, "source-a1", "project-a", "evt", {"ok": True, "kind": "synthetic"}
    )
    conflict = receive(
        path, "source-a1", "project-a", "evt", {"kind": "synthetic", "ok": False}
    )
    assert first["status"] == "accepted"
    assert duplicate == {**first, "status": "duplicate"}
    assert conflict == {**first, "status": "conflict"}
    retained = read_event(path, "project-a", "source-a1", first["event_id"])
    assert retained["digest"] == synthetic_digest({"kind": "synthetic", "ok": True})
    assert counts(path) == {"events": 1, "jobs": 1, "conflicts": 1, "results": 0}
    return {
        "outcomes": [first["status"], duplicate["status"], conflict["status"]],
        "original_digest_retained": True,
        "row_counts": counts(path),
    }


def case_atomic_rollback(path):
    checkpoints = []
    for fault in ("after_event", "after_job"):
        try:
            receive(
                path,
                "source-a1",
                "project-a",
                "evt",
                {"kind": "synthetic"},
                fault=fault,
            )
        except InjectedFailure:
            pass
        else:
            raise AssertionError("expected injected fault")
        observed = counts(path)
        assert observed == {"events": 0, "jobs": 0, "conflicts": 0, "results": 0}
        checkpoints.append({"fault": fault, "rolled_back": True, **observed})
    assert (
        receive(path, "source-a1", "project-a", "evt", {"kind": "synthetic"})["status"]
        == "accepted"
    )
    assert counts(path) == {"events": 1, "jobs": 1, "conflicts": 0, "results": 0}
    return {"faults": checkpoints, "retry": counts(path)}


def case_concurrent_claim(path):
    job = receive(path, "source-a1", "project-a", "evt", {"kind": "synthetic"})[
        "job_id"
    ]
    claims = _claim_processes(path, ["worker-1", "worker-2"], 100)
    valid = [item for item in claims if item]
    assert len(valid) == 1
    assert valid[0].job_id == job and valid[0].attempt == 1 and valid[0].epoch == 1
    assert state(path, job)["owner"] == valid[0].worker
    assert complete(path, valid[0], 101)
    assert counts(path)["results"] == 1
    return {
        "worker_processes": 2,
        "valid_leases": len(valid),
        "observed_attempt": valid[0].attempt,
        "committed_results": counts(path)["results"],
        "final_state": state(path, job)["state"],
    }


def case_restart_and_fencing(path):
    job = receive(path, "source-a1", "project-a", "evt", {"kind": "synthetic"})[
        "job_id"
    ]
    original = _claim_processes(path, ["before-restart"], 100)[0]
    assert original and state(path, job)["state"] == "running"
    assert _claim_processes(path, ["before-expiry"], 109)[0] is None
    replacement = _claim_processes(path, ["after-restart"], 111)[0]
    assert replacement and replacement.job_id == original.job_id
    assert (original.epoch, replacement.epoch) == (1, 2)
    assert (original.attempt, replacement.attempt) == (1, 2)
    assert not complete(path, original, 112)
    assert counts(path)["results"] == 0
    assert complete(path, replacement, 112)
    assert not complete(path, original, 113)
    assert not complete(path, replacement, 113)
    assert counts(path)["results"] == 1 and state(path, job)["state"] == "completed"
    assert _claim_processes(path, ["reopened-worker"], 200)[0] is None
    return {
        "lease_epochs": [original.epoch, replacement.epoch],
        "attempts": [original.attempt, replacement.attempt],
        "old_result_rejected": True,
        "duplicate_completion_rejected": True,
        "worker_process_reopen": True,
        "committed_results": counts(path)["results"],
    }


def case_revocation(path):
    job = receive(path, "source-a1", "project-a", "evt", {"kind": "synthetic"})[
        "job_id"
    ]
    lease = claim(path, "worker", 100)
    waiting = receive(path, "source-a1", "project-a", "waiting", {"kind": "synthetic"})[
        "job_id"
    ]
    assert lease and lease.job_id == job
    with transaction(path) as db:
        db.execute(
            "UPDATE sources SET active=0,auth_revision=auth_revision+1 WHERE source_id='source-a1'"
        )
    assert state(path, job)["state"] == "running" and lease.lease_expires_at > 101
    assert not complete(path, lease, 101) and counts(path)["results"] == 0
    assert claim(path, "worker-other", 101) is None
    assert state(path, waiting)["state"] == "queued"
    with transaction(path) as db:
        db.execute(
            "UPDATE sources SET active=1,auth_revision=auth_revision+1 WHERE source_id='source-a1'"
        )
    # Reauthorization cannot resurrect a job authorized by an old revision.
    assert not complete(path, lease, 102)
    assert claim(path, "worker-reopened", 102) is None
    new = receive(path, "source-a1", "project-a", "new", {"kind": "synthetic"})
    current = claim(path, "worker-new", 103)
    assert new["status"] == "accepted" and current and current.job_id == new["job_id"]
    assert complete(path, current, 104) and counts(path)["results"] == 1
    return {
        "revoked_active_job_rejected": True,
        "revoked_queued_job_unclaimable": True,
        "reauthorization_did_not_revive_old_revision": True,
        "fresh_authorized_result_count": counts(path)["results"],
    }


def ci_verdict(path, project_id, claim_id):
    with reader(path) as db:
        row = db.execute(
            """
            SELECT e.completed,e.conclusion,e.complete_scope
            FROM ci_claims c
            JOIN ci_evidence e ON c.project_id=e.project_id
              AND c.source_id=e.source_id AND c.repository_id=e.repository_id
              AND c.exact_sha=e.exact_sha AND c.run_id=e.run_id AND c.attempt=e.attempt
            JOIN sources s ON c.project_id=s.project_id AND c.source_id=s.source_id
            JOIN projects p ON c.project_id=p.project_id
            WHERE c.project_id=? AND c.claim_id=? AND s.active=1 AND p.active=1
            """,
            (project_id, claim_id),
        ).fetchone()
        if not row or not row["completed"] or not row["complete_scope"]:
            return "insufficient"
        if row["conclusion"] == "success":
            return "supported"
        if row["conclusion"] == "failure":
            return "failed"
        return "insufficient"


def case_ci_exact_binding(path):
    first_sha, second_sha = "a" * 40, "b" * 40
    cases = [
        ("exact_success", 101, first_sha, 11, 2, "supported"),
        ("exact_failure", 101, first_sha, 12, 1, "failed"),
        ("wrong_sha", 101, second_sha, 11, 2, "insufficient"),
        ("wrong_attempt", 101, first_sha, 11, 1, "insufficient"),
        ("wrong_run", 101, first_sha, 99, 2, "insufficient"),
        ("incomplete_scope", 101, first_sha, 13, 1, "insufficient"),
        ("pending", 101, first_sha, 14, 1, "insufficient"),
        ("other_project", 101, first_sha, 15, 1, "insufficient"),
        ("other_source", 101, first_sha, 16, 1, "insufficient"),
        ("other_repository", 202, first_sha, 11, 2, "insufficient"),
    ]
    with transaction(path) as db:
        db.executemany(
            "INSERT INTO repositories VALUES (?,?,?)",
            [
                ("project-a", "source-a1", 101),
                ("project-a", "source-a1", 202),
                ("project-a", "source-a2", 101),
                ("project-b", "source-b1", 101),
            ],
        )
        db.executemany(
            "INSERT INTO ci_claims VALUES (?,?,?,?,?,?,?)",
            [
                ("project-a", name, "source-a1", repo, sha, run, attempt)
                for name, repo, sha, run, attempt, _ in cases
            ],
        )
        db.executemany(
            "INSERT INTO ci_evidence VALUES (?,?,?,?,?,?,?,?,?)",
            [
                ("project-a", "source-a1", 101, first_sha, 11, 2, 1, "success", 1),
                ("project-a", "source-a1", 101, first_sha, 12, 1, 1, "failure", 1),
                ("project-a", "source-a1", 101, first_sha, 13, 1, 1, "success", 0),
                ("project-a", "source-a1", 101, first_sha, 14, 1, 0, "pending", 1),
                ("project-b", "source-b1", 101, first_sha, 15, 1, 1, "success", 1),
                ("project-a", "source-a2", 101, first_sha, 16, 1, 1, "success", 1),
            ],
        )
    _must_reject_fk(
        path,
        "INSERT INTO ci_evidence VALUES (?,?,?,?,?,?,1,'success',1)",
        ("project-b", "source-b1", 202, first_sha, 25, 1),
    )
    actual = {name: ci_verdict(path, "project-a", name) for name, *_ in cases}
    assert actual == {name: expected for name, _, _, _, _, expected in cases}
    # A caller scoped to the other project cannot obtain a claim's verdict.
    assert ci_verdict(path, "project-b", "exact_success") == "insufficient"
    return {
        "actual_verdicts": actual,
        "evidence_rows": 6,
        "cross_scope_fk_rejection": True,
    }


CASES = (
    ("project_source_isolation", case_isolation),
    ("event_digest_idempotency_conflict", case_idempotency),
    ("event_job_atomic_rollback", case_atomic_rollback),
    ("concurrent_worker_claim", case_concurrent_claim),
    ("restart_lease_epoch_fencing", case_restart_and_fencing),
    ("revoked_source_rejects_publication", case_revocation),
    ("ci_exact_sha_attempt_binding", case_ci_exact_binding),
)


def main():
    if not __debug__:
        raise RuntimeError(
            "Run without Python optimization so the experiment checks are active"
        )
    parser = argparse.ArgumentParser(description=__doc__)
    default = (
        Path(__file__).resolve().parents[2]
        / "dist/forgedan-2.0/prototype/verification.json"
    )
    parser.add_argument("--output", type=Path, default=default)
    args = parser.parse_args()
    report = {
        "experiment": "forgedan-2.0-sqlite-platform-feasibility",
        "production_implementation": False,
        "synthetic_only": True,
        "executed_at": datetime.now(timezone.utc).isoformat(),
        "python": sys.version.split()[0],
        "sqlite": sqlite3.sqlite_version,
        "cases": [],
        "limitations": [
            "Synthetic metadata only; no external calls or arbitrary job execution.",
            "Composite foreign keys enforce relational scope, not row-level SELECT authorization; reads use explicitly scoped queries.",
            "Worker subprocesses and real concurrent connections are exercised, with a controlled logical clock for lease expiry.",
            "Rollback and process reopen are exercised; this is not a physical power-loss, load, or production security test.",
            "Source revocation and exact CI identity checks are fixture-only; no GitHub service, credential, model or production database is accessed.",
        ],
    }
    with tempfile.TemporaryDirectory(prefix="forgedan-platform2-") as tmp:
        for name, test in CASES:
            started = time.perf_counter()
            try:
                details = test(new_fixture(Path(tmp) / f"{name}.sqlite3"))
                result = {"id": name, "status": "pass", "observations": details}
            except Exception as error:
                result = {
                    "id": name,
                    "status": "fail",
                    "error": f"{type(error).__name__}: {error}",
                }
            result["elapsed_ms"] = round((time.perf_counter() - started) * 1000, 3)
            report["cases"].append(result)
            print(f"{result['status'].upper()} {name}")
    report["summary"] = {
        "passed": sum(row["status"] == "pass" for row in report["cases"]),
        "failed": sum(row["status"] == "fail" for row in report["cases"]),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Verification report: {args.output}")
    return int(report["summary"]["failed"] > 0)


if __name__ == "__main__":
    sys.exit(main())
