"""Explicit source-only SDK collection and platform loopback verification."""

from copy import deepcopy
from hashlib import sha256
from threading import Thread

import pytest
from werkzeug.serving import make_server

from forgedan.protection.client import ProtectionClient, ProtectionError
from forgedan.protection.gateway import GuardedTextExchange

TOKEN = "a" * 48
SOURCE_TOKEN = "b" * 48
AT = "2026-12-27T10:00:00+00:00"


def collector(client):
    return client.event_collector(
        project_id="project-a",
        source_id="source-a",
        source_token=SOURCE_TOKEN,
        task_id="task-a",
        session_id="session-a",
        trace_id="trace-a",
    )


def receipt(events, status="accepted"):
    counts = {name: 0 for name in ("accepted", "duplicate", "conflict", "rejected")}
    counts[status] = len(events)
    return {
        "items": [
            {
                "source_event_id": event["source_event_id"],
                "status": status,
                "event_id": "stored-" + str(index),
                "job_id": None,
            }
            for index, event in enumerate(events)
        ],
        "counts": counts,
    }


def test_collector_requires_explicit_submission_and_minimizes_review(monkeypatch):
    client = ProtectionClient(token=TOKEN)
    calls = []

    def request(method, path, data=None, *, source_token=None):
        calls.append((method, path, deepcopy(data), source_token))
        return receipt(data["events"], "accepted" if len(calls) == 1 else "duplicate")

    monkeypatch.setattr(client, "_request", request)
    source = collector(client)
    events = [
        source.task_started("start", occurred_at=AT),
        source.claim("claim", criterion_id="ci", asserted="completed", occurred_at=AT),
        source.span("span", span_id="span-a", operation="model", status="completed"),
        source.artifact_observed("artifact", artifact_id="draft-a", sha256="a" * 64),
        source.guard_review(
            "review",
            stage="input",
            review={
                "decision": "hold",
                "coverage": {"complete": False, "reason": "uncollected private text"},
                "release_text": "uncollected private text",
                "counts": {"email": 1},
            },
            span_id="span-a",
        ),
        source.task_ended("end"),
    ]
    assert not calls
    assert events[4]["attributes"] == {
        "stage": "input",
        "decision": "hold",
        "coverage_complete": False,
    }
    assert source.submit(events)["counts"]["accepted"] == 6
    assert source.submit(events)["counts"]["duplicate"] == 6
    assert calls[0] == calls[1]
    assert calls[0][:2] == ("POST", "/api/v2/platform/events/batch")
    assert calls[0][3] == SOURCE_TOKEN
    assert SOURCE_TOKEN not in str(calls[0][2])
    assert "uncollected private text" not in str(calls[0][2])

    for invalid in (
        {**events[0], "task_id": "different"},
        {**events[0], "session_id": "different"},
        {**events[0], "raw": "uncollected private text"},
        {**events[0], "attributes": {"raw": "uncollected private text"}},
    ):
        with pytest.raises(ValueError):
            source.submit([invalid])
    with pytest.raises(ValueError):
        source.task_started("invalid\n")
    with pytest.raises(ValueError):
        source.span("span-2", span_id="span-2", operation="unknown", status="completed")
    with pytest.raises(ValueError):
        source.task_started("bad-date", occurred_at="2026-12-27T10:00:00")
    assert len(calls) == 2


def test_collector_does_not_retry_uncertain_transmission_or_trust_bad_receipt(
    monkeypatch,
):
    client = ProtectionClient()
    source = collector(client)
    event = source.task_started("start")
    attempts = []

    def unavailable(method, path, payload, *, source_token):
        attempts.append(deepcopy(payload))
        raise ProtectionError("Connection unavailable")

    monkeypatch.setattr(client, "_request", unavailable)
    with pytest.raises(ProtectionError):
        source.submit([event])
    assert len(attempts) == 1

    def inconsistent(method, path, payload, *, source_token):
        attempts.append(deepcopy(payload))
        return {**receipt(payload["events"]), "counts": {"accepted": 1}}

    monkeypatch.setattr(client, "_request", inconsistent)
    with pytest.raises(ProtectionError):
        source.submit([event])
    assert attempts[0] == attempts[1]


def test_actual_platform_api_over_loopback(tmp_path):
    # The existing platform fixture uses a synthetic read-only GitHub identity.
    # All ingestion, authorization, storage and query paths are the real app.
    from flask import request
    from forgedan.platform2.worker import run_once
    from forgedan.protection.server import create_app

    repo = "example/workspace"
    service_token = "t" * 48

    class GitHubFixture:
        def repository(self, selected):
            assert selected == repo
            return {
                "status": "known",
                "repository": {"id": 10, "full_name": repo, "disabled": False},
            }

    app = create_app(
        tmp_path / "collector.sqlite3",
        token=service_token,
        github_repositories=[repo],
        github_integration=GitHubFixture(),
    )
    wire = []

    @app.before_request
    def capture_source_header_presence():
        if request.path == "/api/v2/platform/events/batch":
            wire.append(
                {
                    "source": "X-Forgedan-Source-Token" in request.headers,
                    "authorization": "Authorization" in request.headers,
                    "cookie": "Cookie" in request.headers,
                }
            )

    local = app.test_client()

    def provision(path, payload):
        response = local.post(
            path, json=payload, headers={"Authorization": "Bearer " + service_token}
        )
        assert response.status_code == 201, response.json
        return response.json

    project = provision("/api/v2/platform/projects", {"name": "Collector test"})
    root = "/api/v2/platform/projects/" + project["project_id"]
    provision(root + "/sources", {"kind": "github", "repo": repo})
    agent = provision(root + "/sources", {"kind": "agent", "name": "Synthetic host"})
    task = provision(
        root + "/tasks",
        {
            "title": "Verify configured CI run",
            "criteria": [
                {
                    "criterion_id": "ci",
                    "kind": "ci_success",
                    "repository_id": 10,
                    "sha": "a" * 40,
                    "run_id": 42,
                    "attempt": 1,
                }
            ],
        },
    )
    server = make_server("127.0.0.1", 0, app)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        admin = ProtectionClient(
            "http://127.0.0.1:" + str(server.server_port), token=service_token
        )
        host = admin.event_collector(
            project_id=agent["project_id"],
            source_id=agent["source_id"],
            source_token=agent["token"],
            task_id=task["task_id"],
            session_id="collector-session",
            trace_id="collector-trace",
        )
        guard = GuardedTextExchange()
        actual = guard.run(
            "Sample contact sample@example.test", lambda _: "Not invoked"
        )
        assert not actual["model_invoked"]
        batch = [
            host.task_started("sdk-start", occurred_at=AT),
            host.claim(
                "sdk-claim", criterion_id="ci", asserted="completed", occurred_at=AT
            ),
            host.span(
                "sdk-span", span_id="span-1", operation="other", status="completed"
            ),
            host.artifact_observed(
                "sdk-artifact",
                artifact_id="artifact-1",
                sha256=sha256(b"Synthetic artifact").hexdigest(),
            ),
            host.guard_review(
                "sdk-guard",
                stage="input",
                review=actual["input_review"],
                span_id="span-1",
            ),
            host.task_ended("sdk-end"),
        ]
        first = host.submit(batch)
        assert first["counts"]["accepted"] == len(batch)
        assert host.submit(batch)["counts"]["duplicate"] == len(batch)
        conflict = host.claim(
            "sdk-claim", criterion_id="ci", asserted="failed", occurred_at=AT
        )
        assert host.submit([conflict])["counts"]["conflict"] == 1
        wrong = admin.event_collector(
            project_id=agent["project_id"],
            source_id=agent["source_id"],
            source_token=agent["token"],
            task_id="unknown-task",
        )
        assert (
            wrong.submit([wrong.task_started("wrong-task")])["counts"]["rejected"] == 1
        )
        assert wire and all(
            item == {"source": True, "authorization": False, "cookie": False}
            for item in wire
        )
        invalid = admin.event_collector(
            project_id=agent["project_id"],
            source_id=agent["source_id"],
            source_token=SOURCE_TOKEN,
            task_id=task["task_id"],
        )
        with pytest.raises(ProtectionError):
            invalid.submit([invalid.task_started("wrong-token")])
        store = app.extensions["forgedan_platform2"]
        for _ in range(100):
            if not run_once(store, "collector-worker"):
                break
        else:
            raise AssertionError("worker did not become idle")
        detail = admin._request("GET", root + "/tasks/" + task["task_id"])
        assert detail["evaluations"]
        assert all(item["verdict"] == "insufficient" for item in detail["evaluations"])
        assert "sample@example.test" not in str(detail)
    finally:
        server.shutdown()
        thread.join(timeout=10)
        server.server_close()


def test_observe_span_records_real_callback_completion_and_failure():
    source = collector(ProtectionClient())
    events = []
    output = []
    with source.observe_span(
        events,
        started_event_id="start-1",
        outcome_event_id="end-1",
        span_id="model-1",
        operation="model",
    ):
        output.append("Actual local result")
    assert output == ["Actual local result"]
    with pytest.raises(RuntimeError, match="private failure"):
        with source.observe_span(
            events,
            started_event_id="start-2",
            outcome_event_id="end-2",
            span_id="model-2",
            operation="model",
        ):
            raise RuntimeError("private failure")
    assert [event["attributes"]["status"] for event in events] == [
        "started",
        "completed",
        "started",
        "failed",
    ]
    assert "private failure" not in str(events)
