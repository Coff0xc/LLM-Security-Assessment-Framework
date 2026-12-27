import hashlib
import hmac
import json
import time

from forgedan.protection.server import create_app

REPO = "example/workspace"
BASE = "a" * 40
HEAD = "b" * 40
SECRET = "fictional-webhook-" + "x" * 32


class FakeIntegration:
    def identity(self):
        return {
            "status": "known",
            "mode": "user",
            "account": {"id": 1, "login": "example"},
        }

    def repository(self, repo):
        if repo == REPO:
            return {
                "status": "known",
                "repository": {
                    "id": 10,
                    "full_name": REPO,
                    "default_branch": "main",
                    "permissions": {"pull": True, "push": True},
                },
            }
        return {"status": "unknown", "repository": None}

    def repositories(self):
        return {
            "status": "known",
            "complete": True,
            "repositories": [self.repository(REPO)["repository"]],
        }

    def branches(self, repo):
        return {**self.repository(repo), "branches": [{"name": "main", "sha": BASE}]}

    def pull_requests(self, repo, state="open"):
        return {
            **self.repository(repo),
            "pull_requests": [self.pull_request(repo, 7)["pull_request"]],
        }

    def pull_request(self, repo, number):
        pull = {
            "number": number,
            "base": {"sha": BASE, "repository": {"full_name": repo}},
            "head": {"sha": HEAD, "repository": {"full_name": repo}},
            "state": "open",
        }
        return {**self.repository(repo), "pull_request": pull}

    def artifacts(self, repo, run_id):
        return {
            **self.repository(repo),
            "run": {"id": run_id, "head_sha": HEAD},
            "artifacts": [{"id": 42}],
        }

    def import_report(
        self, repo, run_id, artifact_id, expected_sha=None, report_name=None
    ):
        return {
            **self.repository(repo),
            "run": {"id": run_id, "head_sha": HEAD},
            "artifact": {"id": artifact_id},
            "report_kind": "source",
            "report": {"mode": "commit", "revision": HEAD},
            "report_filename": report_name,
            "commit_binding": "exact_report_revision",
        }


class FakeCache:
    def __init__(self, cache_dir, allowed_repositories):
        assert allowed_repositories == [REPO]

    def review(self, repo, base_sha, head_sha, *, fetch=True):
        assert fetch and (base_sha, head_sha) == (BASE, HEAD)
        return {
            "kind": "github_commit_comparison",
            "repo": repo,
            "base_sha": base_sha,
            "head_sha": head_sha,
            "status": "observed",
            "report_sha256": "c" * 64,
            "changes": [],
        }

    def verify(self, report):
        return {"status": "observed", "matches": True}

    def verify_source(self, repo, report, *, fetch=False):
        assert fetch
        return {"status": "observed", "matches": True}


def _app(path):
    return create_app(
        path,
        github_integration=FakeIntegration(),
        github_cache_factory=FakeCache,
        github_webhook_secret=SECRET,
    )


def _headers(client):
    return {"X-Forgedan-CSRF": client.get("/api/v1/session").json["csrf_token"]}


def test_registered_repository_pr_async_review_artifact_and_reopen(tmp_path):
    path = tmp_path / "local.sqlite"
    c = _app(path).test_client()
    headers = _headers(c)
    assert c.get("/api/v1/github/account").json["account"]["login"] == "example"
    assert not c.get("/api/v1/github/repositories").json["repositories"][0][
        "registered"
    ]
    registered = c.post(
        "/api/v1/github/repositories", headers=headers, json={"repo": REPO}
    )
    assert registered.status_code == 200 and registered.json["source_sync_allowed"]
    assert (
        c.get("/api/v1/github/branches", query_string={"repo": REPO}).json["branches"][
            0
        ]["sha"]
        == BASE
    )
    assert (
        c.get("/api/v1/github/pulls", query_string={"repo": REPO}).json[
            "pull_requests"
        ][0]["number"]
        == 7
    )
    assert (
        c.get("/api/v1/github/pull", query_string={"repo": REPO, "number": 7}).json[
            "pull_request"
        ]["head"]["sha"]
        == HEAD
    )
    queued = c.post(
        "/api/v1/github/review",
        headers=headers,
        json={
            "repo": REPO,
            "pull_number": 7,
            "prepare": True,
            "retain": True,
            "async": True,
        },
    )
    assert queued.status_code == 202
    for _ in range(100):
        job = c.get("/api/v1/github/jobs/" + queued.json["job_id"]).json
        if job["status"] in ("completed", "failed"):
            break
        time.sleep(0.01)
    assert job["status"] == "completed", job
    receipt = job["result"]
    assert receipt["report"]["head_sha"] == HEAD
    assert c.post(
        "/api/v1/github/review/verify",
        headers=headers,
        json={"report": receipt["report"]},
    ).json["matches"]
    assert (
        c.get("/api/v1/github/reviews").json["reviews"][0]["id"] == receipt["review_id"]
    )
    artifact = c.get(
        "/api/v1/github/artifacts", query_string={"repo": REPO, "run_id": 1}
    ).json["artifacts"][0]
    imported = c.post(
        "/api/v1/github/artifact/import",
        headers=headers,
        json={
            "repo": REPO,
            "run_id": 1,
            "artifact_id": artifact["id"],
            "expected_sha": HEAD,
            "report_name": "source.json",
        },
    ).json
    assert imported["report_filename"] == "source.json"
    assert c.post(
        "/api/v1/github/artifact/verify",
        headers=headers,
        json={"repo": REPO, "report": imported["report"], "prepare": True},
    ).json["matches"]
    reopened = _app(path).test_client()
    assert reopened.get("/api/v1/github/status").json["repositories"] == [REPO]
    assert (
        reopened.get("/api/v1/github/reviews/" + receipt["review_id"]).json["report"][
            "head_sha"
        ]
        == HEAD
    )
    new_headers = _headers(reopened)
    assert (
        reopened.delete(
            "/api/v1/github/repositories/example/workspace", headers=new_headers
        ).status_code
        == 200
    )
    assert (
        reopened.get("/api/v1/github/branches", query_string={"repo": REPO}).status_code
        == 400
    )
    assert reopened.delete(
        "/api/v1/github/reviews/" + receipt["review_id"], headers=new_headers
    ).json["deleted"]


def test_signed_webhook_inbox_is_read_only_and_deduplicated(tmp_path):
    c = _app(tmp_path / "local").test_client()
    headers = _headers(c)
    c.post("/api/v1/github/repositories", headers=headers, json={"repo": REPO})
    raw = json.dumps(
        {
            "action": "opened",
            "repository": {"full_name": REPO, "id": 10},
            "number": 7,
            "pull_request": {
                "state": "open",
                "head": {"sha": HEAD},
                "body": "synthetic text must not be retained",
            },
        }
    ).encode()
    signature = "sha256=" + hmac.new(SECRET.encode(), raw, hashlib.sha256).hexdigest()
    hooks = {
        "X-Hub-Signature-256": signature,
        "X-GitHub-Event": "pull_request",
        "X-GitHub-Delivery": "b4bd0a71-9f95-47aa-9af4-501d3fc66de0",
    }
    assert c.post("/api/v1/github/webhook", data=raw).status_code == 403
    assert (
        c.post("/api/v1/github/webhook", data=raw + b"x", headers=hooks).status_code
        == 403
    )
    delivered = c.post("/api/v1/github/webhook", data=raw, headers=hooks)
    assert delivered.status_code == 202 and delivered.json["accepted"]
    duplicate = c.post("/api/v1/github/webhook", data=raw, headers=hooks)
    assert duplicate.json["duplicate"]
    saved = c.get("/api/v1/github/events").json
    assert saved["configured"] and len(saved["events"]) == 1
    assert saved["events"][0]["sha"] == HEAD and "synthetic text" not in json.dumps(
        saved
    )
    assert not c.get("/api/v1/github/reviews").json["reviews"]
