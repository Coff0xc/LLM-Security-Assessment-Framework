"""Local-only verification of the platform metadata store and durable queue."""

from concurrent.futures import ThreadPoolExecutor
import sqlite3

import pytest

from forgedan.platform2 import (
    PlatformConflict,
    PlatformDenied,
    PlatformNotFound,
    PlatformStore,
)
from forgedan.platform2.worker import evaluate_context, run_once


def provision(store):
    project = store.create_project("Synthetic project")
    project_id = project["project_id"]
    github = store.create_source(project_id, "github", "CI", 7, "fixture/example")
    agent = store.create_source(project_id, "agent", "Collector")
    task = store.create_task(
        project_id,
        "Confirm execution",
        [
            {
                "criterion_id": "ci",
                "kind": "ci_success",
                "repository_id": 7,
                "sha": "a" * 40,
                "run_id": 9,
                "attempt": 2,
            }
        ],
    )
    return project_id, github, agent, task["task_id"]


def event(task_id, name, kind, attributes, **metadata):
    return {
        "task_id": task_id,
        "source_event_id": name,
        "event_type": kind,
        "attributes": attributes,
        **metadata,
    }


def agent_submit(store, agent, *events):
    return store.ingest_batch(
        agent["project_id"], agent["source_id"], agent["token"], list(events)
    )["items"]


def ci_submit(store, github, task_id, name, **overrides):
    attrs = {
        "repository_id": 7,
        "sha": "a" * 40,
        "run_id": 9,
        "attempt": 2,
        "status": "completed",
        "conclusion": "success",
        **overrides,
    }
    return store.ingest_trusted(
        github["project_id"],
        github["source_id"],
        [event(task_id, name, "ci.observed", attrs)],
    )["items"][0]


def drain(store):
    while run_once(store, "fixture-worker"):
        pass


def test_projects_source_authorization_and_typed_events(tmp_path):
    store = PlatformStore(tmp_path / "v2.sqlite3")
    project, github, agent, task = provision(store)
    other_project, _, other_agent, other_task = provision(store)
    assert (
        store.get_source(project, agent["source_id"])
        .keys()
        .isdisjoint({"token", "token_hash"})
    )
    with pytest.raises(PlatformConflict):
        store.create_source(project, "github", "Duplicate", 7, "fixture/example")
    with pytest.raises(PlatformNotFound):
        store.get_task(other_project, task)
    with pytest.raises(PlatformNotFound):
        store.ingest_batch(other_project, agent["source_id"], agent["token"], [{}])
    with pytest.raises(PlatformDenied):
        store.ingest_batch(project, agent["source_id"], "incorrect-token", [{}])
    with pytest.raises(PlatformDenied):
        store.ingest_trusted(project, agent["source_id"], [{}])
    with pytest.raises(PlatformDenied):
        store.ingest_batch(project, github["source_id"], agent["token"], [{}])
    fixture = event(
        task,
        "span",
        "agent.span",
        {"operation": "model", "status": "completed"},
        session_id="session",
        trace_id="trace",
        span_id="span",
    )
    valid, invalid, cross_project, spoof = agent_submit(
        store,
        agent,
        fixture,
        event(
            task, "secret-input", "task.started", {"input": "discard synthetic fixture"}
        ),
        event(other_task, "cross-task", "task.started", {}),
        event(task, "fake-ci", "ci.observed", {}),
    )
    assert valid["status"] == "accepted" and valid["job_id"] is None
    assert [invalid["status"], cross_project["status"], spoof["status"]] == [
        "rejected"
    ] * 3
    assert (
        agent_submit(store, other_agent, {**fixture, "task_id": other_task})[0][
            "status"
        ]
        == "accepted"
    )
    detail = store.get_task(project, task)
    assert len(detail["sessions"]) == len(detail["traces"]) == len(detail["spans"]) == 1
    assert detail["events"][0]["source_id"] == agent["source_id"]
    assert (
        ci_submit(store, github, task, "other-repo", repository_id=8)["status"]
        == "rejected"
    )


def test_idempotency_timestamps_conflict_and_atomic_rollback(tmp_path):
    path = tmp_path / "v2.sqlite3"
    store = PlatformStore(path)
    project, _, agent, task = provision(store)
    started = event(task, "started", "task.started", {})
    first = agent_submit(store, agent, started)[0]
    duplicate = agent_submit(store, agent, started)[0]
    conflict = agent_submit(store, agent, {**started, "event_type": "task.ended"})[0]
    assert first["status"] == "accepted"
    assert duplicate == {**first, "status": "duplicate"}
    assert conflict == {**first, "status": "conflict"}
    normalized = event(
        task,
        "claim",
        "agent.claim",
        {"criterion_id": "ci", "asserted": "completed"},
        occurred_at="2026-01-01T01:00:00+01:00",
    )
    first_claim = agent_submit(store, agent, normalized)[0]
    utc_claim = agent_submit(
        store, agent, {**normalized, "occurred_at": "2026-01-01T00:00:00Z"}
    )[0]
    assert utc_claim == {**first_claim, "status": "duplicate"}
    saved = store.get_task(project, task)
    assert len(saved["events"]) == len(saved["jobs"]) == 2
    assert saved["events"][0]["occurred_at"] is None
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT count(*) FROM conflicts").fetchone()[0] == 1
        db.execute(
            "CREATE TRIGGER fixture_interrupt BEFORE INSERT ON jobs "
            "BEGIN SELECT RAISE(ABORT,'synthetic write interruption'); END"
        )
    with pytest.raises(sqlite3.IntegrityError):
        agent_submit(
            store,
            agent,
            event(task, "interrupted", "task.ended", {}, session_id="rollback-session"),
        )
    after = store.get_task(project, task)
    assert after == saved
    with sqlite3.connect(path) as db:
        db.execute("DROP TRIGGER fixture_interrupt")
    assert (
        agent_submit(store, agent, event(task, "interrupted", "task.ended", {}))[0][
            "status"
        ]
        == "accepted"
    )


def test_worker_claim_fence_recovery_and_retry(tmp_path):
    path = tmp_path / "v2.sqlite3"
    now = [100]
    clock = lambda: now[0]
    store = PlatformStore(path, clock=clock)
    project, _, agent, task = provision(store)
    receipt = agent_submit(store, agent, event(task, "started", "task.started", {}))[0]

    def claim(worker):
        return PlatformStore(path, clock=clock).claim_job(worker, lease_seconds=5)

    with ThreadPoolExecutor(max_workers=2) as executor:
        leases = list(executor.map(claim, ["worker-a", "worker-b"]))
    (old,) = [lease for lease in leases if lease]
    assert old["lease_epoch"] == 1 and old["attempt"] == 1
    old_result = evaluate_context(store.job_context(old))
    now[0] += 4
    assert store.renew_job(old, lease_seconds=5)
    now[0] += 2
    assert store.claim_job("other-worker") is None
    now[0] += 4
    reopened = PlatformStore(path, clock=clock)
    new = reopened.claim_job("restarted-worker", lease_seconds=5)
    assert new["job_id"] == old["job_id"] and new["lease_epoch"] == 2
    assert not reopened.complete_job(old, old_result)
    assert not reopened.renew_job(old)
    with pytest.raises(PlatformDenied):
        reopened.job_context(old)
    assert reopened.fail_job(new, "fixture_interruption", retryable=True)
    assert reopened.get_job(project, receipt["job_id"])["status"] == "retry_wait"
    assert reopened.claim_job("new-worker") is None
    now[0] += 4
    last = reopened.claim_job("new-worker")
    assert last["lease_epoch"] == 3 and last["attempt"] == 3
    assert reopened.complete_job(last, evaluate_context(reopened.job_context(last)))
    assert not reopened.complete_job(last, old_result)
    detail = reopened.get_task(project, task)
    assert len(detail["evaluations"]) == 1
    assert detail["evaluations"][0]["verdict"] == "insufficient"
    assert detail["evaluations"][0]["current"]


def test_exact_evidence_and_revocation_fencing(tmp_path):
    now = [100]
    store = PlatformStore(tmp_path / "v2.sqlite3", clock=lambda: now[0])
    project, github, agent, task = provision(store)
    assert (
        ci_submit(store, github, task, "wrong-sha", sha="b" * 40)["status"]
        == "accepted"
    )
    assert (
        ci_submit(store, github, task, "wrong-attempt", attempt=1)["status"]
        == "accepted"
    )
    drain(store)
    assert (
        store.get_task(project, task)["task"]["latest_evaluation"]["verdict"]
        == "insufficient"
    )
    negative = ci_submit(store, github, task, "failed", conclusion="failure")
    assert negative["status"] == "accepted"
    drain(store)
    assert (
        store.get_task(project, task)["task"]["latest_evaluation"]["verdict"]
        == "failed"
    )
    positive = ci_submit(store, github, task, "success")
    drain(store)
    assert (
        store.get_task(project, task)["task"]["latest_evaluation"]["verdict"]
        == "insufficient"
    )
    new_agent = store.create_source(project, "agent", "Another collector")
    agent_submit(
        store,
        new_agent,
        event(
            task,
            "claimed",
            "agent.claim",
            {"criterion_id": "ci", "asserted": "completed"},
        ),
    )
    lease = store.claim_job("worker")
    context = store.job_context(lease)
    actual = evaluate_context(context)
    forged = {
        **actual,
        "verdict": "accepted",
        "criteria": [
            {
                "criterion_id": "ci",
                "status": "supported",
                "evidence_ids": [positive["event_id"]],
            }
        ],
    }
    with pytest.raises(ValueError, match="Support requires"):
        store.complete_job(lease, forged)
    fake_id = {
        **actual,
        "criteria": [
            {
                "criterion_id": "ci",
                "status": "insufficient",
                "evidence_ids": ["unknown"],
            }
        ],
    }
    with pytest.raises(ValueError, match="Evidence is unavailable"):
        store.complete_job(lease, fake_id)
    store.revoke_source(project, github["source_id"])
    assert not store.complete_job(lease, actual)
    assert store.get_job(project, lease["job_id"])["status"] == "retry_wait"
    assert not store.get_task(project, task)["task"]["latest_evaluation"]["current"]
    assert all(
        not item["source_active"] for item in store.get_task(project, task)["evidence"]
    )
    with pytest.raises(PlatformDenied):
        ci_submit(store, github, task, "after-revocation")
    now[0] += 2
    drain(store)
    assert store.get_task(project, task)["task"]["latest_evaluation"]["current"]
    assert (
        store.get_task(project, task)["task"]["latest_evaluation"]["verdict"]
        == "insufficient"
    )
    agent_submit(store, agent, event(task, "started", "task.started", {}))
    active = store.claim_job("worker")
    result = evaluate_context(store.job_context(active))
    store.revoke_source(project, agent["source_id"])
    assert not store.complete_job(active, result)
    assert store.get_job(project, active["job_id"])["status"] == "cancelled"


def test_dedicated_database_and_database_scoped_foreign_keys(tmp_path):
    original = tmp_path / "other.sqlite3"
    with sqlite3.connect(original) as db:
        db.execute("CREATE TABLE existing_data (id INTEGER)")
    with pytest.raises(ValueError, match="dedicated"):
        PlatformStore(original)
    path = tmp_path / "v2.sqlite3"
    store = PlatformStore(path)
    project, _, agent, _ = provision(store)
    foreign, _, _, _ = provision(store)
    with sqlite3.connect(path) as db:
        db.execute("PRAGMA foreign_keys=ON")
        with pytest.raises(sqlite3.IntegrityError):
            db.execute(
                "INSERT INTO sessions VALUES(?,?,?,?)",
                (foreign, agent["source_id"], "session", "timestamp"),
            )


def test_converged_jobs_reuse_one_current_evaluation(tmp_path):
    store = PlatformStore(tmp_path / "v2.sqlite3")
    project, github, agent, task = provision(store)
    agent_submit(
        store,
        agent,
        event(task, "started", "task.started", {}),
        event(task, "ended", "task.ended", {}),
    )
    ci_submit(store, github, task, "successful")
    drain(store)
    detail = store.get_task(project, task)
    assert len(detail["jobs"]) == 3 and all(
        job["status"] == "completed" for job in detail["jobs"]
    )
    (evaluation,) = detail["evaluations"]
    assert evaluation["verdict"] == "accepted" and evaluation["current"]
    assert {job["result_ref"] for job in detail["jobs"]} == {
        evaluation["evaluation_id"]
    }
    agent_submit(
        store,
        agent,
        event(
            task,
            "claim",
            "agent.claim",
            {"criterion_id": "ci", "asserted": "completed"},
        ),
    )
    drain(store)
    detail = store.get_task(project, task)
    assert len(detail["evaluations"]) == 2
    assert detail["evaluations"][0]["current"] and detail["evaluations"][1]["stale"]
    assert detail["evaluations"][0]["context_digest"] != evaluation["context_digest"]
