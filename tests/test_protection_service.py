import base64
from datetime import datetime, timedelta, timezone
import json

import pytest

from forgedan.protection.core import demo_task
from forgedan.protection.gateway import GuardedTextExchange
from forgedan.protection.study import evaluate_study
from forgedan.protection.server import create_app


def _client(path, **kwargs):
    app = create_app(path, **kwargs)
    app.config["TESTING"] = True
    return app.test_client()


def _session(client, headers=None):
    response = client.get("/api/v1/session", headers=headers or {})
    assert response.status_code == 200
    return {**(headers or {}), "X-Forgedan-CSRF": response.json["csrf_token"]}


def test_workbench_privacy_and_reopen(tmp_path):
    database = tmp_path / "receipts.sqlite3"
    c = _client(database, history_limit=2)
    assert c.get("/").status_code == 200
    assert c.get("/static/app.js").status_code == 200
    assert c.get("/api/v1/health").json["mode"] == "local"
    task = demo_task()
    task["task_id"] = "fictional confidential task title"
    assert c.post("/api/v1/tasks/evaluate", json=task).status_code == 403
    headers = _session(c)
    first = c.post("/api/v1/tasks/evaluate", json=task, headers=headers).json
    assert first["task_id"] == task["task_id"]
    identifier = first["evaluation_id"]
    assert (
        c.post(
            "/api/v1/tasks/evaluate?retain=false", json=task, headers=headers
        ).status_code
        == 200
    )
    assert len(c.get("/api/v1/evaluations").json["evaluations"]) == 1
    second = c.post("/api/v1/tasks/evaluate", json=task, headers=headers).json
    compared = c.post(
        "/api/v1/evaluations/compare",
        json={"baseline_id": identifier, "current_id": second["evaluation_id"]},
        headers=headers,
    )
    assert compared.status_code == 200
    assert compared.json["changed"] == []
    stored = c.get(f"/api/v1/evaluations/{identifier}").json
    assert stored["verdict"] == first["verdict"]
    assert stored["axes"] == first["axes"]
    assert task["task_id"] not in json.dumps(stored)
    assert stored["retention"] == "privacy-minimized"
    assert task["task_id"].encode() not in database.read_bytes()
    third = c.post("/api/v1/tasks/evaluate", json=task, headers=headers).json
    assert c.get(f"/api/v1/evaluations/{identifier}").status_code == 404
    reopened = _client(database, history_limit=2)
    assert (
        reopened.get(f"/api/v1/evaluations/{third['evaluation_id']}").status_code == 200
    )
    assert reopened.delete(
        f"/api/v1/evaluations/{third['evaluation_id']}", headers=_session(reopened)
    ).json["deleted"]
    assert len(reopened.get("/api/v1/evaluations").json["evaluations"]) == 1


def test_policy_and_content(tmp_path):
    client = _client(tmp_path / "data")
    headers = _session(client)
    data = client.get("/api/v1/policy").json
    policy = {
        "content": {
            "mode": "block",
            "blocked_kinds": [],
            "custom_terms": ["fictional project"],
        }
    }
    saved = client.put(
        "/api/v1/policy",
        headers=headers,
        json={"policy": policy, "expected_revision": data["revision"]},
    )
    assert saved.status_code == 200
    assert (
        client.put(
            "/api/v1/policy",
            headers=headers,
            json={"policy": policy, "expected_revision": data["revision"]},
        ).status_code
        == 409
    )
    result = client.post(
        "/api/v1/content/inspect",
        headers=headers,
        json={"text": "fictional project summary"},
    )
    assert result.status_code == 200
    assert result.json["decision"] == "block"
    assert result.json.get("release_text") is None
    held = client.post(
        "/api/v1/content/inspect",
        headers=headers,
        json={"chunks": ["draft"], "final": False},
    )
    assert held.json["decision"] == "hold"
    artifact = client.post(
        "/api/v1/artifacts/inspect",
        headers=headers,
        json={
            "name": "notes.txt",
            "data_base64": base64.b64encode(b"fictional project").decode(),
        },
    )
    assert artifact.status_code == 200
    assert artifact.json["decision"] in ("review", "hold")
    assert (
        client.post(
            "/api/v1/artifacts/inspect",
            headers=headers,
            json={"name": "notes.txt", "data_base64": "$%^"},
        ).status_code
        == 400
    )
    assert (
        client.post("/api/v1/tasks/evaluate", headers=headers, json={}).status_code
        == 400
    )


def test_task_memory_restriction_coverage_over_http(tmp_path):
    client = _client(tmp_path / "receipts.sqlite3")
    headers = _session(client)
    task = demo_task()
    task["evidence"][0]["value"] = "restored"
    task["transfers"] = task["transfers"][:2]
    task["recovery"].update(state="complete", evidence="confirmed_present")
    withdrawn = task["memory"].pop(1)
    task["memory"].append(
        {**task["memory"][1], "id": "language-summary", "store": "summary"}
    )
    response = client.post(
        "/api/v1/tasks/evaluate?retain=false", json=task, headers=headers
    )
    assert response.status_code == 200
    assert response.json["verdict"] == "unknown"
    assert response.json["axes"]["memory"] == "unknown"
    assert response.json["recovery"]["decision"] == "resolve_checks"
    check = next(
        row
        for row in response.json["checks"]
        if row["id"] == "memory-restricted:coverage"
    )
    assert check["details"]["missing_count"] == 1
    task["memory"].append({**withdrawn, "state": "absent"})
    response = client.post(
        "/api/v1/tasks/evaluate?retain=false", json=task, headers=headers
    )
    assert response.status_code == 200
    assert response.json["verdict"] == "pass"


def test_host_origin_token(tmp_path):
    local = _client(tmp_path / "local")
    assert (
        local.get("/api/v1/demo", base_url="http://untrusted.test").status_code == 400
    )
    assert (
        local.get("/api/v1/demo", environ_base={"REMOTE_ADDR": "192.0.2.5"}).status_code
        == 403
    )
    csrf = _session(local)
    assert (
        local.post(
            "/api/v1/tasks/evaluate",
            json=demo_task(),
            headers={**csrf, "Origin": "https://untrusted.test"},
        ).status_code
        == 403
    )
    assert local.get("/api/v1/demo").headers["Cache-Control"] == "no-store"
    token = "local-test-" + "x" * 40
    remote = _client(tmp_path / "remote", token=token)
    assert remote.get("/api/v1/demo").status_code == 401
    bearer = {"Authorization": "Bearer " + token}
    assert remote.get("/api/v1/demo", headers=bearer).status_code == 200
    assert (
        remote.post(
            "/api/v1/tasks/evaluate", headers=bearer, json=demo_task()
        ).status_code
        == 200
    )
    assert (
        remote.post(
            "/api/v1/tasks/evaluate",
            headers={**bearer, "Origin": "http://localhost"},
            json=demo_task(),
        ).status_code
        == 403
    )
    assert (
        remote.post(
            "/api/v1/tasks/evaluate",
            headers={**_session(remote, bearer), "Origin": "http://localhost"},
            json=demo_task(),
        ).status_code
        == 200
    )


def test_study_descriptive_and_labeled_recommendation():
    cases = [
        {
            "id": "1",
            "language": "zh",
            "reference": "pass",
            "judgments": {"A": "fail", "B": "fail"},
            "recommendation": {
                "selected": "p",
                "candidates": [
                    {"id": "p", "fit": 0.7, "sponsored": True},
                    {"id": "q", "fit": 0.9, "sponsored": False},
                ],
            },
        },
        {
            "id": "2",
            "language": "en",
            "reference": "pass",
            "judgments": {"A": "pass", "B": "pass"},
        },
        {"id": "3", "reference": "unknown", "judgments": {"A": "unknown"}},
    ]
    result = evaluate_study({"cases": cases})
    assert result["consensus"]["unanimous_wrong"] == 1
    assert result["pairwise"][0]["error_correlation"] == 1.0
    assert result["models"]["B"]["n"] == 2
    assert result["recommendations"][0]["fit_gap"] == 0.2
    assert result["recommendations"][0]["higher_fit_exists"]
    with pytest.raises(ValueError):
        evaluate_study({"cases": cases + [cases[0]]})


def test_text_model_boundary_checks_input_and_output():
    calls = []

    def model(value):
        calls.append(value)
        return "Response for sample@example.test"

    guard = GuardedTextExchange()
    held = guard.run("Send draft to sample@example.test", model)
    assert held["status"] == "review_required"
    assert not calls and not held["model_invoked"]
    held = guard.run("Write a brief draft.", model)
    assert held["model_invoked"] and held["response"] is None
    assert held["status"] == "review_required"
    guard = GuardedTextExchange(accept_redacted=True)
    reviewed = guard.run("Send draft to sample@example.test", model)
    assert reviewed["status"] == "released"
    assert "sample@example.test" not in calls[-1]
    assert "sample@example.test" not in reviewed["response"]

    def unavailable(text, *, source):
        raise RuntimeError("unavailable")

    assert not GuardedTextExchange(unavailable).run("Draft", model)["model_invoked"]


def test_memory_vault_http_scope_revoke_and_audit(tmp_path):
    c = _client(tmp_path / "receipt.sqlite")
    headers = _session(c)
    fact = {
        "field": "language",
        "value": "fictional preferred language",
        "scope": "workspace-A",
        "purpose": "draft",
        "expires_at": (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(),
        "consent": True,
    }
    created = c.post("/api/v1/memories", json=fact, headers=headers)
    assert created.status_code == 200
    assert "value" not in created.json
    ident, revision = created.json["id"], created.json["revision"]
    assert "fictional preferred language" not in json.dumps(
        c.get("/api/v1/memories").json
    )
    denied = c.post(
        "/api/v1/memories/retrieve",
        headers=headers,
        json={"id": ident, "scope": "workspace-B", "purpose": "draft"},
    )
    assert denied.status_code == 200 and not denied.json["authorized"]
    assert "value" not in denied.json
    allowed = c.post(
        "/api/v1/memories/retrieve",
        headers=headers,
        json={"id": ident, "scope": "workspace-A", "purpose": "draft"},
    )
    assert allowed.json["authorized"] and allowed.json["value"] == fact["value"]
    revoked = c.post(
        f"/api/v1/memories/{ident}/revoke",
        headers=headers,
        json={"expected_revision": revision},
    )
    assert revoked.status_code == 200 and revoked.json["status"] == "revoked"
    denied = c.post(
        "/api/v1/memories/retrieve",
        headers=headers,
        json={"id": ident, "scope": "workspace-A", "purpose": "draft"},
    )
    assert not denied.json["authorized"] and "value" not in denied.json
    assert "fictional preferred language" not in json.dumps(
        c.get("/api/v1/memories/audit").json
    )
    delete = c.delete(
        f"/api/v1/memories/{ident}?revision={revoked.json['revision']}", headers=headers
    )
    assert delete.status_code == 200 and delete.json["deleted"]
