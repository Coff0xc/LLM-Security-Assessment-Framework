from concurrent.futures import ThreadPoolExecutor
import json
import subprocess
import sys
from xml.etree import ElementTree

import pytest

from forgedan.protection.gates import evaluate_gate, gate_junit
from forgedan.protection.profiles import (
    ProfileRegistry,
    ProfileConflict,
    ProfileNotFound,
)
from forgedan.protection.server import create_app

POLICY = {"mode": "block", "blocked_kinds": [], "custom_terms": ["synthetic-project"]}


def test_profile_lifecycle_and_version_conflict(tmp_path):
    db = tmp_path / "profiles.sqlite"
    registry = ProfileRegistry(db)
    created = registry.create({"name": "Customer drafts", "policy": POLICY})
    assert created["revision"] == 1 and len(created["digest"]) == 64
    assert "policy" not in registry.list()[0]
    assert registry.get(created["id"], 1) == created

    def update(name):
        try:
            return registry.update(created["id"], {"name": name, "policy": POLICY}, 1)[
                "revision"
            ]
        except ProfileConflict:
            return "conflict"

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(update, ["Updated A", "Updated B"]), key=str) == [
            2,
            "conflict",
        ]
    reopened = ProfileRegistry(db)
    assert reopened.get(created["id"])["revision"] == 2
    with pytest.raises(ProfileConflict):
        reopened.get(created["id"], 1)
    reopened.delete(created["id"], 2)
    assert reopened.list() == []
    with pytest.raises(ProfileNotFound):
        reopened.get(created["id"])
    history = reopened.revisions(created["id"])
    assert [event["operation"] for event in history] == [
        "deleted",
        "updated",
        "created",
    ]
    assert "synthetic-project" not in json.dumps(history)


def test_gate_status_decision_unknown_and_junit():
    cases = [
        {
            "id": "clean",
            "kind": "content",
            "input": {"text": "Draft summary"},
            "expected": "pass",
            "expected_decision": "allow",
        },
        {
            "id": "blocked",
            "kind": "content",
            "input": {"text": "synthetic-project"},
            "expected": "fail",
            "expected_decision": "block",
        },
        {
            "id": "partial",
            "kind": "content",
            "input": {"chunks": ["partial"]},
            "expected": "unknown",
            "expected_decision": "hold",
        },
    ]
    gate = evaluate_gate({"cases": cases, "content_policy": POLICY})
    assert gate["matched"] == 3 and gate["failed"] == 1 and gate["unknown"] == 1
    assert gate["cases"][2]["reason"] == "unknown_requires_review"
    assert "synthetic-project" not in json.dumps(gate)
    xml = ElementTree.fromstring(gate_junit(gate))
    assert xml.attrib["failures"] == "1" and len(xml.findall("testcase")) == 3
    assert evaluate_gate(
        {"cases": cases, "content_policy": POLICY, "unknown_is_failure": False}
    )["passed"]
    with pytest.raises(ValueError):
        evaluate_gate({"cases": cases + [cases[0]]})


def test_profile_bound_api_and_gate(tmp_path):
    app = create_app(tmp_path / "database.sqlite")
    client = app.test_client()
    csrf = client.get("/api/v1/session").json["csrf_token"]
    headers = {"X-Forgedan-CSRF": csrf}
    profile = client.post(
        "/api/v1/profiles",
        json={"name": "Release policy", "policy": POLICY},
        headers=headers,
    ).json
    identifier = profile["id"]
    path = f"/api/v1/profiles/{identifier}"
    check = client.post(
        path + "/check",
        json={"text": "synthetic-project", "expected_revision": 1},
        headers=headers,
    )
    assert check.json["decision"] == "block" and check.json["profile"]["revision"] == 1
    assert (
        client.post(
            path + "/check", headers=headers, json={"text": "fictional", "policy": {}}
        ).status_code
        == 400
    )
    gate = client.post(
        "/api/v1/gates/evaluate",
        headers=headers,
        json={
            "profile_id": identifier,
            "expected_profile_revision": 1,
            "cases": [
                {
                    "id": "fixture",
                    "kind": "content",
                    "input": {"text": "synthetic-project"},
                    "expected": "fail",
                    "expected_decision": "block",
                }
            ],
        },
    ).json
    assert gate["passed"] and gate["profile"]["digest"] == profile["digest"]
    updated = client.put(
        path,
        headers=headers,
        json={"name": "Changed", "policy": {"mode": "redact"}, "expected_revision": 1},
    ).json
    assert updated["revision"] == 2
    assert (
        client.post(
            path + "/check",
            headers=headers,
            json={"text": "fictional", "expected_revision": 1},
        ).status_code
        == 409
    )
    assert client.delete(path + "?revision=2", headers=headers).json["deleted"]


def test_control_request_validation(tmp_path):
    client = create_app(tmp_path / "db.sqlite").test_client()
    token = client.get("/api/v1/session").json["csrf_token"]
    headers = {"X-Forgedan-CSRF": token, "Content-Type": "application/json"}
    for malformed in ('{"text":"x","text":"y"}', '{"text":NaN}', '{"text":1e999}'):
        response = client.post(
            "/api/v1/content/inspect", data=malformed, headers=headers
        )
        assert response.status_code == 400
    large = b'{"text":"' + b"x" * (4 * 1024 * 1024) + b'"}'
    assert (
        client.post("/api/v1/content/inspect", data=large, headers=headers).status_code
        == 413
    )


def test_metrics_are_bounded_to_service_metadata(tmp_path):
    client = create_app(tmp_path / "db.sqlite").test_client()
    token = client.get("/api/v1/session").json["csrf_token"]
    headers = {"X-Forgedan-CSRF": token}
    assert (
        client.post(
            "/api/v1/content/inspect",
            json={"text": "fictional.person@example.invalid"},
            headers=headers,
        ).json["decision"]
        == "redact"
    )
    assert (
        client.post("/api/v1/content/inspect", json={}, headers=headers).status_code
        == 400
    )
    summary = client.get("/api/v1/metrics").json
    row = next(item for item in summary["requests"] if item["endpoint"] == "content")
    assert row["count"] == 2 and row["http_4xx"] == 1
    assert row["latency_buckets"]["5000"] == 2
    assert {"component": "content", "decision": "redact", "count": 1} in summary[
        "decisions"
    ]
    assert "fictional.person" not in json.dumps(summary)
    metrics = client.get("/api/v1/metrics/prometheus")
    assert metrics.status_code == 200
    assert (
        b'forgedan_http_duration_seconds_bucket{endpoint="content",le="+Inf"} 2'
        in metrics.data
    )
    assert client.get("/api/v1/metrics").json["requests"] == summary["requests"]


def test_gate_cli_exit_and_export(tmp_path):
    source = tmp_path / "fixtures.json"
    source.write_text(
        json.dumps(
            {
                "cases": [
                    {
                        "id": "unexpected",
                        "kind": "content",
                        "input": {"text": "Clean"},
                        "expected": "fail",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    result = tmp_path / "result.json"
    xml = tmp_path / "result.xml"
    process = subprocess.run(
        [
            sys.executable,
            "-m",
            "forgedan.protection",
            "gate",
            str(source),
            "--out",
            str(result),
            "--junit",
            str(xml),
        ],
        capture_output=True,
        text=True,
    )
    assert process.returncode == 3
    assert json.loads(result.read_text(encoding="utf-8"))["verdict"] == "fail"
    assert ElementTree.parse(xml).getroot().attrib["failures"] == "1"
