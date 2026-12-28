"""Independent worker for deterministic, evidence-based task evaluations."""

import json
import logging
import os
import sqlite3
from pathlib import Path
import time
from uuid import uuid4

from .store import PlatformDenied, PlatformStore

LOG = logging.getLogger(__name__)
NEGATIVE_CONCLUSIONS = {
    "failure",
    "cancelled",
    "timed_out",
    "action_required",
    "startup_failure",
    "stale",
}
MATCH_FIELDS = ("repository_id", "sha", "run_id", "attempt")


def evaluate_context(context):
    """A task claim can be linked to CI, but cannot establish the outcome itself."""
    events = context["events"]
    criteria = []
    for criterion in context["task"]["criteria"]:
        observations = [
            event
            for event in events
            if event["event_type"] == "ci.observed"
            and all(
                event["attributes"].get(key) == criterion[key] for key in MATCH_FIELDS
            )
        ]
        successful = [
            event
            for event in observations
            if event["attributes"]["status"] == "completed"
            and event["attributes"]["conclusion"] == "success"
        ]
        negative = [
            event
            for event in observations
            if event["attributes"]["status"] == "completed"
            and event["attributes"]["conclusion"] in NEGATIVE_CONCLUSIONS
        ]
        if successful and not negative:
            status, references = "supported", successful
        elif negative and not successful:
            status, references = "contradicted", negative
        else:
            status, references = "insufficient", observations
        criteria.append(
            {
                "criterion_id": criterion["criterion_id"],
                "status": status,
                "evidence_ids": [event["event_id"] for event in references],
            }
        )
    states = {criterion["status"] for criterion in criteria}
    if "contradicted" in states:
        verdict, reason = "failed", "Required CI execution did not succeed."
    elif states == {"supported"}:
        verdict, reason = (
            "accepted",
            "Every required CI execution has independently observed success.",
        )
    else:
        verdict, reason = (
            "insufficient",
            "Exact CI execution evidence is missing, incomplete or conflicting.",
        )
    return {
        "verdict": verdict,
        "reason": reason,
        "criteria": criteria,
        "context_digest": context["context_digest"],
        "task_revision": context["task_revision"],
    }


def run_once(store, worker_id):
    lease = store.claim_job(worker_id, lease_seconds=30)
    if lease is None:
        return False
    try:
        context = store.job_context(lease)
        store.complete_job(lease, evaluate_context(context))
    except PlatformDenied:
        # A concurrent revocation or reclaimed lease makes this work obsolete.
        LOG.info("Evaluation lease no longer current")
    except Exception:
        # Persist only a bounded error classification, never application content.
        LOG.exception("Task evaluation failed")
        store.fail_job(lease, "evaluation_error", retryable=True)
    return True


def run_worker(database, *, once=False, poll_seconds=1):
    path = Path(database).expanduser().resolve()
    store = PlatformStore(path.with_name(path.stem + "-platform2.sqlite3"))
    worker_id = f"worker-{os.getpid()}-{uuid4().hex}"
    if once:
        processed = 0
        while run_once(store, worker_id):
            processed += 1
        print(json.dumps({"jobs_processed": processed}), flush=True)
        return
    print(f"FORGEDAN task evaluation worker: {worker_id}", flush=True)
    try:
        while True:
            try:
                if run_once(store, worker_id):
                    continue
            except sqlite3.OperationalError:
                LOG.warning(
                    "Platform storage temporarily unavailable; evaluation will retry"
                )
            time.sleep(poll_seconds)
    except KeyboardInterrupt:
        return
