"""Check the versioned contract against the actual Flask service in an isolated workspace."""

import base64
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

jsonschema = pytest.importorskip("jsonschema")
pytest.importorskip("flask")

from forgedan.protection.server import create_app

CONTRACT_PATH = Path(__file__).resolve().parents[1] / "docs" / "protection-openapi.json"
CONTRACT = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))
PREFIX = "/api/v1"
TOKEN = "a" * 48


def _validate(instance, schema):
    # A schema referenced by a request or response resolves against the document,
    # while each component uses the JSON Schema 2020-12 dialect of OpenAPI 3.1.
    root = {**CONTRACT, **schema}
    jsonschema.Draft202012Validator(
        root, format_checker=jsonschema.FormatChecker()
    ).validate(instance)


def test_contract_covers_live_service_routes(tmp_path):
    app = create_app(tmp_path / "receipts.sqlite3", token=TOKEN)
    declared = {
        (path, method.upper())
        for path, operations in CONTRACT["paths"].items()
        for method in operations
    }
    real = {
        (re.sub(r"<(?:[^:>]+:)?([^>]+)>", r"{\1}", rule.rule), method)
        for rule in app.url_map.iter_rules()
        if rule.rule.startswith(PREFIX + "/")
        for method in rule.methods
        if method not in {"HEAD", "OPTIONS"}
    }
    assert declared == real
    for schema in CONTRACT["components"]["schemas"].values():
        jsonschema.Draft202012Validator.check_schema(schema)


def test_semantic_model_policy_and_unavailable_coverage_match_contract(tmp_path):
    app = create_app(tmp_path / "semantic.sqlite3", token=TOKEN)
    client = app.test_client()
    headers = {"Authorization": "Bearer " + TOKEN}
    pin = {"model_sha256": "a" * 64, "backend_sha256": "b" * 64}
    policy = {"semantic_model": pin}

    def request(method, path, body=None):
        operation = CONTRACT["paths"][PREFIX + path][method]
        if body is not None:
            _validate(
                body, operation["requestBody"]["content"]["application/json"]["schema"]
            )
        response = client.open(
            PREFIX + path, method=method.upper(), headers=headers, json=body
        )
        assert response.status_code == 200, response.get_json()
        data = response.get_json()
        _validate(
            data, operation["responses"]["200"]["content"]["application/json"]["schema"]
        )
        return data

    initial = request("get", "/policy")
    assert "semantic_model" not in initial["policy"]["content"]
    result = request(
        "post",
        "/content/inspect",
        {"text": "ordinary synthetic note", "policy": policy},
    )
    assert result["decision"] == "hold"
    assert result["release_text"] is None
    assert result["coverage"]["kind"] == "hybrid_local_entity"
    assert result["coverage"]["semantic_model"] == pin
    assert not result["coverage"]["complete"]

    saved = request(
        "put",
        "/policy",
        {"policy": {"content": policy}, "expected_revision": initial["revision"]},
    )
    assert saved["policy"]["content"]["semantic_model"] == pin
    assert (
        request("post", "/content/inspect", {"text": "ordinary synthetic note"})[
            "decision"
        ]
        == "hold"
    )
    artifact = request(
        "post",
        "/artifacts/inspect",
        {
            "name": "sample.txt",
            "data_base64": base64.b64encode(b"synthetic note").decode("ascii"),
        },
    )
    assert artifact["decision"] == "hold"
    assert artifact["coverage"]["semantic_model"] == pin
    profile = request("post", "/profiles", {"name": "Synthetic", "policy": policy})
    assert profile["policy"]["semantic_model"] == pin
    profile_check = client.post(
        PREFIX + f"/profiles/{profile['id']}/check",
        json={
            "text": "ordinary synthetic note",
            "expected_revision": profile["revision"],
        },
        headers=headers,
    )
    assert profile_check.status_code == 200
    checked = profile_check.get_json()
    _validate(checked, CONTRACT["components"]["schemas"]["ProfileCheckResult"])
    assert checked["decision"] == "hold"
    assert checked["coverage"]["semantic_model"] == pin

    schema = CONTRACT["components"]["schemas"]["ContentPolicy"]
    for invalid in (
        {"model_sha256": "a" * 64},
        {**pin, "model_sha256": "A" * 64},
        {**pin, "backend_sha256": "b" * 64 + "\n"},
        {**pin, "path": "local"},
    ):
        with pytest.raises(jsonschema.ValidationError):
            _validate({"semantic_model": invalid}, schema)
    malformed = {
        **result,
        "coverage": {**result["coverage"], "kind": "deterministic_patterns"},
    }
    with pytest.raises(jsonschema.ValidationError):
        _validate(malformed, CONTRACT["components"]["schemas"]["ContentResult"])


def test_contract_validates_full_service_workflow(tmp_path):
    app = create_app(tmp_path / "receipts.sqlite3", token=TOKEN)
    client = app.test_client()
    headers = {"Authorization": "Bearer " + TOKEN}

    def request(method, template, body=None, values=None, query=None, status=200):
        operation = CONTRACT["paths"][PREFIX + template][method]
        path = PREFIX + template.format(**(values or {}))
        kwargs = {"method": method.upper(), "headers": headers, "query_string": query}
        if body is not None:
            _validate(
                body, operation["requestBody"]["content"]["application/json"]["schema"]
            )
            kwargs["json"] = body
        reply = client.open(path, **kwargs)
        assert reply.status_code == status, reply.get_json()
        data = reply.get_json()
        _validate(
            data,
            operation["responses"][str(status)]["content"]["application/json"][
                "schema"
            ],
        )
        return data

    assert request("get", "/health")["status"] == "ok"
    assert request("get", "/openapi.json") == CONTRACT
    request("get", "/session")
    demo = request("get", "/demo")

    policy = request("get", "/policy")
    update = {
        "policy": {"content": {"mode": "redact", "custom_terms": ["fictional label"]}},
        "expected_revision": policy["revision"],
    }
    request("put", "/policy", update)
    # Stale revision returns a structured conflict.
    request("put", "/policy", update, status=409)
    inspect = request("post", "/content/inspect", {"text": "ordinary synthetic input"})
    assert inspect["status"] == "pass"
    hold = request("post", "/content/inspect", {"chunks": ["partial"]})
    assert hold["status"] == "unknown"
    request(
        "post",
        "/artifacts/inspect",
        {
            "name": "example.txt",
            "data_base64": base64.b64encode(b"synthetic text").decode("ascii"),
        },
    )
    task = request("post", "/tasks/evaluate", demo)
    assert task["verdict"] == "fail"
    other = request("post", "/tasks/evaluate", demo)
    assert "evaluation_id" not in request(
        "post", "/tasks/evaluate", demo, query={"retain": "false"}
    )
    attributed = request("get", "/demo")
    attributed["policy"]["require_claim_sources"] = True
    attributed["claims"][0]["source"] = "backup-service"
    attributed["claims"][1]["source"] = "draft-store"
    attributed["evidence"][0].update(source="draft-store", value="restored")
    result = request("post", "/tasks/evaluate", attributed, query={"retain": "false"})
    check = next(c for c in result["checks"] if c["id"] == "claim:recovered")
    assert check["status"] == "unknown"
    assert check["details"]["evidence_ids"] == []
    attributed["evidence"][0]["source"] = "backup-service"
    result = request("post", "/tasks/evaluate", attributed, query={"retain": "false"})
    assert result["axes"]["claim"] == "pass"
    attributed["memory"][1]["state"] = "absent"
    attributed["transfers"] = attributed["transfers"][:2]
    attributed["policy"]["require_recovery_evidence"] = True
    attributed["recovery"].update(state="complete", evidence="confirmed_present")
    result = request("post", "/tasks/evaluate", attributed, query={"retain": "false"})
    assert result["axes"]["recovery"] == "unknown"
    attributed["recovery"]["effect_evidence_id"] = "effect-1"
    attributed["evidence"].append(
        {
            "id": "effect-1",
            "subject": attributed["task_id"],
            "field": "recovery_effect",
            "source": "backup-service",
            "observed_at": attributed["as_of"],
            "value": "confirmed_present",
        }
    )
    result = request("post", "/tasks/evaluate", attributed, query={"retain": "false"})
    assert result["axes"]["recovery"] == "pass"
    attributed["evidence"][-1]["value"] = "confirmed_absent"
    result = request("post", "/tasks/evaluate", attributed, query={"retain": "false"})
    assert result["axes"]["recovery"] == "fail"
    request("get", "/evaluations")
    request(
        "get",
        "/evaluations/{evaluation_id}",
        values={"evaluation_id": task["evaluation_id"]},
    )
    request(
        "post",
        "/evaluations/compare",
        {"baseline_id": task["evaluation_id"], "current_id": other["evaluation_id"]},
    )
    request(
        "delete",
        "/evaluations/{evaluation_id}",
        values={"evaluation_id": task["evaluation_id"]},
    )

    request(
        "post",
        "/study/evaluate",
        {
            "cases": [
                {
                    "id": "example",
                    "language": "en",
                    "reference": "pass",
                    "judgments": {"a": "pass", "b": "unknown"},
                    "recommendation": {
                        "candidates": [
                            {"id": "a", "fit": 0.9},
                            {"id": "b", "fit": 0.7, "sponsored": True},
                        ],
                        "selected": "a",
                    },
                },
            ]
        },
    )

    fact = {
        "field": "language",
        "value": "synthetic preference",
        "scope": "demo",
        "purpose": "draft",
        "expires_at": (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(),
        "consent": True,
    }
    created = request("post", "/memories", fact)
    mid = {"memory_id": created["id"]}
    request("get", "/memories")
    selector = {"id": created["id"], "scope": fact["scope"], "purpose": fact["purpose"]}
    assert request("post", "/memories/retrieve", selector)["authorized"]
    assert not request("post", "/memories/retrieve", {**selector, "scope": "other"})[
        "authorized"
    ]
    updated = request(
        "put",
        "/memories/{memory_id}",
        {
            **fact,
            "value": "new synthetic preference",
            "expected_revision": created["revision"],
        },
        values=mid,
    )
    revoked = request(
        "post",
        "/memories/{memory_id}/revoke",
        {"expected_revision": updated["revision"]},
        values=mid,
    )
    assert request("post", "/memories/retrieve", selector)["state"] == "absent"
    request(
        "delete",
        "/memories/{memory_id}",
        values=mid,
        query={"revision": revoked["revision"]},
    )
    request("get", "/memories/audit")

    profile_input = {
        "name": "demo",
        "description": "synthetic example",
        "policy": {"mode": "redact"},
    }
    profile = request("post", "/profiles", profile_input)
    pid = {"profile_id": profile["id"]}
    request("get", "/profiles")
    request("get", "/profiles/{profile_id}", values=pid)
    profile = request(
        "put",
        "/profiles/{profile_id}",
        {**profile_input, "name": "demo v2", "expected_revision": profile["revision"]},
        values=pid,
    )
    request(
        "post",
        "/profiles/{profile_id}/check",
        {"text": "ordinary synthetic input", "expected_revision": profile["revision"]},
        values=pid,
    )
    gate = request(
        "post",
        "/gates/evaluate",
        {
            "profile_id": profile["id"],
            "expected_profile_revision": profile["revision"],
            "cases": [
                {
                    "id": "content",
                    "kind": "content",
                    "input": {"text": "plain text"},
                    "expected": "pass",
                    "expected_decision": "allow",
                },
                {"id": "task", "kind": "task", "input": demo, "expected": "fail"},
            ],
        },
    )
    assert gate["passed"]
    request("get", "/profiles/{profile_id}/revisions", values=pid)
    metrics = request("get", "/metrics")
    assert metrics["scope"] == "process"
    assert metrics["requests"]
    assert all(
        row["endpoint"] not in {"health", "operational_metrics", "prometheus_metrics"}
        for row in metrics["requests"]
    )
    prometheus = client.get(PREFIX + "/metrics/prometheus", headers=headers)
    assert prometheus.status_code == 200
    schema = CONTRACT["paths"][PREFIX + "/metrics/prometheus"]["get"]["responses"][
        "200"
    ]["content"]["text/plain"]["schema"]
    _validate(prometheus.get_data(as_text=True), schema)
    assert "# TYPE forgedan_http_duration_seconds histogram" in prometheus.get_data(
        as_text=True
    )
    request(
        "delete",
        "/profiles/{profile_id}",
        values=pid,
        query={"revision": profile["revision"]},
    )
    request("get", "/profiles/{profile_id}/revisions", values=pid)
