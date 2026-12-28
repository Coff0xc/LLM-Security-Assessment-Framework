"""Exercise the platform API, trusted GitHub collection and separate worker."""

import hashlib
import hmac
import json

from forgedan.platform2.worker import run_once
from forgedan.protection.server import create_app

REPO = "example/workspace"
SHA = "a" * 40
AT = "2026-12-27T10:00:00+00:00"
TOKEN = "t" * 48
SECRET = "s" * 48
PREFIX = "/api/v2/platform"
ADMIN = {"Authorization": "Bearer " + TOKEN}


class GitHubFixture:
    def repository(self, repo):
        assert repo == REPO
        return {
            "status": "known",
            "repository": {"id": 10, "full_name": REPO, "disabled": False},
        }

    def workflow_run(self, repo, run_id, attempt=None):
        assert repo == REPO
        return {
            **self.repository(repo),
            "run": {
                "id": run_id,
                "head_sha": SHA,
                "attempt": attempt or 1,
                "status": "completed",
                "conclusion": "success",
                "updated_at": AT,
            },
        }


def app_at(path):
    return create_app(
        path,
        token=TOKEN,
        github_repositories=[REPO],
        github_integration=GitHubFixture(),
        github_webhook_secret=SECRET,
    )


def post(client, path, data, headers=ADMIN, status=201):
    response = client.post(path, headers=headers, json=data)
    assert response.status_code == status, response.json
    return response.json


def provision(client, *, run=42, attempt=1, sha=SHA):
    project = post(client, PREFIX + "/projects", {"name": "Production test"})
    root = PREFIX + "/projects/" + project["project_id"]
    github = post(client, root + "/sources", {"kind": "github", "repo": REPO})
    agent = post(client, root + "/sources", {"kind": "agent", "name": "Test agent"})
    criterion = {
        "criterion_id": "ci",
        "kind": "ci_success",
        "repository_id": 10,
        "sha": sha,
        "run_id": run,
        "attempt": attempt,
    }
    task = post(
        client, root + "/tasks", {"title": "Verify CI", "criteria": [criterion]}
    )
    return root, agent, github, task


def submit(client, agent, task, event_type, attributes, event_id):
    event = {
        "source_event_id": event_id,
        "task_id": task["task_id"],
        "event_type": event_type,
        "attributes": attributes,
    }
    return post(
        client,
        PREFIX + "/events/batch",
        {
            "project_id": agent["project_id"],
            "source_id": agent["source_id"],
            "events": [event],
        },
        {"X-Forgedan-Source-Token": agent["token"]},
        status=200,
    )


def drain(app):
    store = app.extensions["forgedan_platform2"]
    for _ in range(100):
        if not run_once(store, "test-worker"):
            break
    else:
        raise AssertionError("worker did not become idle")


def detail(client, root, task):
    response = client.get(root + "/tasks/" + task["task_id"], headers=ADMIN)
    assert response.status_code == 200, response.json
    return response.json


def verdict(client, root, task):
    return {
        evaluation["verdict"]
        for evaluation in detail(client, root, task)["evaluations"]
    }


def test_project_agent_claim_ci_sync_and_restart(tmp_path):
    path = tmp_path / "platform.sqlite3"
    app = app_at(path)
    client = app.test_client()
    root, agent, github, task = provision(client)
    assert "token" not in github
    assert "token" not in json.dumps(client.get(root + "/sources", headers=ADMIN).json)
    assert (
        client.get(
            root + "/sources", headers={"X-Forgedan-Source-Token": agent["token"]}
        ).status_code
        == 401
    )
    receipt = submit(
        client,
        agent,
        task,
        "agent.claim",
        {"criterion_id": "ci", "asserted": "completed"},
        "claim-1",
    )
    assert receipt["counts"]["accepted"] == 1
    duplicate = submit(
        client,
        agent,
        task,
        "agent.claim",
        {"criterion_id": "ci", "asserted": "completed"},
        "claim-1",
    )
    assert duplicate["counts"]["duplicate"] == 1
    fake = submit(
        client,
        agent,
        task,
        "ci.observed",
        {
            "repository_id": 10,
            "sha": SHA,
            "run_id": 42,
            "attempt": 1,
            "status": "completed",
            "conclusion": "success",
        },
        "fake-ci",
    )
    assert fake["counts"]["rejected"] == 1
    drain(app)
    assert "insufficient" in verdict(client, root, task)
    lookup = post(
        client,
        root + "/sources/" + github["source_id"] + "/ci",
        {"run_id": 42},
        status=200,
    )
    assert lookup["sha"] == SHA and lookup["attempt"] == 1
    result = post(
        client, root + "/tasks/" + task["task_id"] + "/sync-ci", {}, status=202
    )
    assert result["observations"][0]["counts"]["accepted"] == 1
    # Simulate an independent process opening the persistent store after restart.
    reopened = app_at(path)
    drain(reopened)
    assert "accepted" in verdict(reopened.test_client(), root, task)
    again = post(
        client, root + "/tasks/" + task["task_id"] + "/sync-ci", {}, status=202
    )
    assert again["observations"][0]["counts"]["duplicate"] == 1


def test_ci_sync_without_source_timestamp_is_still_idempotent(tmp_path):
    from datetime import datetime

    class MissingTimestamp(GitHubFixture):
        def workflow_run(self, repo, run_id, attempt=None):
            result = super().workflow_run(repo, run_id, attempt)
            result["run"]["updated_at"] = None
            return result

    app = create_app(
        tmp_path / "platform.sqlite3",
        token=TOKEN,
        github_repositories=[REPO],
        github_integration=MissingTimestamp(),
    )
    client = app.test_client()
    root, _, github, task = provision(client)
    lookup = post(
        client,
        root + "/sources/" + github["source_id"] + "/ci",
        {"run_id": 42},
        status=200,
    )
    assert datetime.fromisoformat(lookup["observed_at"]).tzinfo is not None
    path = root + "/tasks/" + task["task_id"] + "/sync-ci"
    first = post(client, path, {}, status=202)["observations"][0]
    second = post(client, path, {}, status=202)["observations"][0]
    assert first["counts"]["accepted"] == 1
    assert second["counts"]["duplicate"] == 1
    assert datetime.fromisoformat(second["observed_at"]).tzinfo is not None
    drain(app)
    saved = detail(client, root, task)
    assert (
        len(saved["evidence"]) == len(saved["jobs"]) == len(saved["evaluations"]) == 1
    )
    assert saved["evidence"][0]["occurred_at"] is None
    assert saved["task"]["latest_evaluation"]["verdict"] == "accepted"


def test_signed_workflow_delivery_and_mismatched_sha(tmp_path):
    app = app_at(tmp_path / "platform.sqlite3")
    client = app.test_client()
    root, agent, github, task = provision(client, sha="b" * 40)
    raw = json.dumps(
        {
            "action": "completed",
            "repository": {"full_name": REPO, "id": 10},
            "workflow_run": {
                "id": 42,
                "head_sha": SHA,
                "run_attempt": 1,
                "status": "completed",
                "conclusion": "success",
                "updated_at": AT,
                "private_payload": "uncollected example",
            },
        }
    ).encode()
    headers = {
        "X-Hub-Signature-256": "sha256="
        + hmac.new(SECRET.encode(), raw, hashlib.sha256).hexdigest(),
        "X-GitHub-Event": "workflow_run",
        "X-GitHub-Delivery": "11111111-2222-3333-4444-555555555555",
    }
    hook = "/api/v1/github/webhook"
    assert client.post(hook, headers=headers, data=raw + b"x").status_code == 403
    assert client.post(hook, headers=headers, data=raw).status_code == 202
    assert client.post(hook, headers=headers, data=raw).status_code == 202
    drain(app)
    assert "accepted" not in verdict(client, root, task)
    assert "insufficient" in verdict(client, root, task)
    assert "uncollected example" not in json.dumps(detail(client, root, task))


def test_platform_openapi_covers_actual_routes(tmp_path):
    import re
    from pathlib import Path
    import jsonschema

    contract = json.loads(
        (Path(__file__).resolve().parents[1] / "docs/platform2-openapi.json").read_text(
            encoding="utf-8"
        )
    )
    declared = {
        (path, method.upper())
        for path, operations in contract["paths"].items()
        for method in operations
    }
    app = app_at(tmp_path / "contract.sqlite3")
    actual = {
        (re.sub(r"<([^>]+)>", r"{\1}", rule.rule), method)
        for rule in app.url_map.iter_rules()
        if rule.rule.startswith(PREFIX + "/")
        for method in rule.methods
        if method not in {"HEAD", "OPTIONS"}
    }
    assert declared == actual
    for schema in contract["components"]["schemas"].values():
        jsonschema.Draft202012Validator.check_schema(schema)


def test_dynamic_repository_disconnect_fences_concurrent_source_creation(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event

    from forgedan.protection.github_registry import GitHubRegistry

    entered, release = Event(), Event()

    class WaitingGitHub(GitHubFixture):
        def repository(self, repo):
            entered.set()
            assert release.wait(5)
            return super().repository(repo)

    path = tmp_path / "platform.sqlite3"
    registry = GitHubRegistry(path.with_name("platform-github.sqlite3"))
    registry.register(
        GitHubFixture().repository(REPO)["repository"],
        source_sync_allowed=True,
        account_mode="user",
    )
    app = create_app(path, token=TOKEN, github_integration=WaitingGitHub())
    client = app.test_client()
    project = post(client, PREFIX + "/projects", {"name": "Synthetic project"})
    sources = PREFIX + "/projects/" + project["project_id"] + "/sources"

    def create_source():
        with app.test_client() as other:
            return other.post(
                sources, headers=ADMIN, json={"kind": "github", "repo": REPO}
            )

    with ThreadPoolExecutor(max_workers=1) as pool:
        pending = pool.submit(create_source)
        try:
            assert entered.wait(5)
            disconnected = client.delete(
                "/api/v1/github/repositories/" + REPO, headers=ADMIN
            )
            assert disconnected.status_code == 200
        finally:
            release.set()
        assert pending.result(timeout=5).status_code == 400
    assert registry.get(REPO) is None
    assert client.get(sources, headers=ADMIN).json == {"sources": []}


def test_repository_registration_survives_interrupted_platform_revocation(
    tmp_path, monkeypatch
):
    import sqlite3

    from forgedan.protection.github_registry import GitHubRegistry

    path = tmp_path / "platform.sqlite3"
    registry = GitHubRegistry(path.with_name("platform-github.sqlite3"))
    registry.register(
        GitHubFixture().repository(REPO)["repository"],
        source_sync_allowed=True,
        account_mode="user",
    )
    app = create_app(path, token=TOKEN, github_integration=GitHubFixture())
    client = app.test_client()
    root, _, github, task = provision(client)
    post(client, root + "/tasks/" + task["task_id"] + "/sync-ci", {}, status=202)
    drain(app)
    assert detail(client, root, task)["task"]["latest_evaluation"]["current"]
    integration = app.extensions["forgedan_platform2_github"]

    def interrupted(_repo):
        raise sqlite3.OperationalError("synthetic interruption")

    path = "/api/v1/github/repositories/" + REPO
    with monkeypatch.context() as fixture:
        fixture.setattr(integration, "revoke_repository", interrupted)
        assert client.delete(path, headers=ADMIN).status_code == 503
    assert registry.get(REPO) is not None
    assert client.delete(path, headers=ADMIN).status_code == 200
    assert registry.get(REPO) is None
    sources = client.get(root + "/sources", headers=ADMIN).json["sources"]
    assert not next(
        source for source in sources if source["source_id"] == github["source_id"]
    )["active"]
    assert not detail(client, root, task)["task"]["latest_evaluation"]["current"]
