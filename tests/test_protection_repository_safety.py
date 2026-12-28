"""Exercise the operator's direct repository review using synthetic Git objects."""

import json
import os
from pathlib import Path
import subprocess
import time
from urllib.parse import parse_qs, urlsplit

import pytest
from jsonschema import Draft202012Validator

from forgedan.protection import github_review
from forgedan.protection.assurance import _digest
from forgedan.protection.github_integration import GitHubIntegration
from forgedan.protection.server import create_app
from forgedan.protection.source_audit import (
    _javascript_signals,
    _python_signals,
    audit_source,
)

REPO = "synthetic-owner/synthetic-ai"
PATH = "/api/v1/github/ai-safety-review"
CONTRACT = json.loads(
    (Path(__file__).resolve().parents[1] / "docs/protection-openapi.json").read_text(
        encoding="utf-8"
    )
)


def _git(directory, *args):
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.upper().startswith("GIT_")
    }
    return (
        subprocess.run(
            [
                "git",
                "-C",
                str(directory),
                "-c",
                "user.email=fixture@example.invalid",
                "-c",
                "user.name=Synthetic reviewer",
                "-c",
                "core.autocrlf=false",
                *args,
            ],
            check=True,
            capture_output=True,
            env=env,
        )
        .stdout.decode()
        .strip()
    )


def _validate(name, value):
    Draft202012Validator(
        {
            "$ref": "#/components/schemas/" + name,
            "components": CONTRACT["components"],
        }
    ).validate(value)


@pytest.fixture
def fixture_repo(tmp_path, monkeypatch):
    source = tmp_path / "fixture"
    source.mkdir()
    _git(source, "init", "--quiet")
    (source / "app.py").write_text(
        "print('ordinary synthetic example')\n", encoding="utf-8"
    )
    examples = source / "examples"
    examples.mkdir()
    (examples / "demo.py").write_text(
        "from forgedan.protection.client import ProtectionClient\n"
        "guard = ProtectionClient()\n"
        "guard.inspect('demo', source='user')\n",
        encoding="utf-8",
    )
    _git(source, "add", "-A")
    _git(source, "commit", "--quiet", "-m", "ordinary with example")
    ordinary = _git(source, "rev-parse", "HEAD")
    (source / "app.py").write_text(
        "import openai\n"
        "from forgedan.protection.client import ProtectionClient\n"
        "guard = ProtectionClient()\n"
        "guard.inspect('synthetic-private-value', source='model')\n"
        "guard.evaluate({'claims': []})\n"
        "raise Exception('fixture must never be executed')\n",
        encoding="utf-8",
    )
    tests = source / "tests"
    tests.mkdir()
    (tests / "test_memory.py").write_text(
        "from forgedan.protection.client import ProtectionClient\n"
        "guard = ProtectionClient()\n"
        "def test_consent():\n"
        "    guard.remember(consent=True, scope='demo', purpose='demo')\n",
        encoding="utf-8",
    )
    (source / ".env").write_text(
        "SYNTHETIC_ONLY=example-credential-never-returned", encoding="utf-8"
    )
    _git(source, "add", "-A")
    _git(source, "commit", "--quiet", "-m", "ai application")
    ai = _git(source, "rev-parse", "HEAD")
    (source / "unreadable_source.py").write_text("invalid = ???", encoding="utf-8")
    _git(source, "add", "-A")
    _git(source, "commit", "--quiet", "-m", "partial source")
    partial = _git(source, "rev-parse", "HEAD")

    fetched = []

    def fetch(git, directory, workspace, repo, sha):
        assert repo == REPO
        fetched.append(sha)
        _git(
            directory,
            "fetch",
            "--no-tags",
            "--depth=1",
            "--no-recurse-submodules",
            "--no-write-fetch-head",
            str(source),
            sha,
        )

    monkeypatch.setattr(github_review, "_fetch", fetch)
    return source, ordinary, ai, partial, fetched


class Metadata:
    def __init__(self, refs):
        self.refs = refs
        self.account = "synthetic-owner"
        self.writable = True
        self.repository_id = 121
        self.requests = []

    def repository(self):
        return {
            "id": self.repository_id,
            "full_name": REPO,
            "default_branch": "main",
            "private": True,
            "disabled": False,
            "permissions": {"pull": True, "push": self.writable},
        }

    def __call__(self, argv, timeout):
        endpoint = argv[-1]
        parsed = urlsplit(endpoint)
        self.requests.append(parsed.path)
        if parsed.path == "user":
            return {"id": 1, "login": self.account, "type": "User"}
        if parsed.path == "user/repos":
            return [self.repository()]
        if parsed.path == "repos/" + REPO:
            return self.repository()
        if parsed.path == f"repos/{REPO}/commits":
            values = parse_qs(parsed.query)
            assert values["per_page"] == ["1"]
            sha = self.refs.get(values["sha"][0])
            return [{"sha": sha}] if sha else []
        pytest.fail("Unexpected metadata path: " + parsed.path)


def _client(tmp_path, runner):
    app = create_app(
        tmp_path / "workspace.sqlite",
        github_cache=tmp_path / "cache",
        github_integration=GitHubIntegration(runner),
    )
    client = app.test_client()
    csrf = client.get("/api/v1/session").json["csrf_token"]
    return client, {"X-Forgedan-CSRF": csrf}


def _register(client, headers):
    return client.post(
        "/api/v1/github/repositories", headers=headers, json={"repo": REPO}
    )


def _checks(report):
    return {row["id"]: row for row in report["checks"]}


def _review(client, headers, data):
    response = client.post(PATH, headers=headers, json={"repo": REPO, **data})
    assert response.status_code == 200, response.json
    report = response.json
    _validate("GitHubAISafetyReport", report)
    assert report["report_sha256"] == _digest(
        {key: value for key, value in report.items() if key != "report_sha256"}
    )
    assert sum(report["summary"].values()) == len(report["checks"]) == 12
    return report


def test_direct_review_reports_recognized_controls_and_review_hints(
    tmp_path, fixture_repo, monkeypatch
):
    source, ordinary, ai, partial, fetched = fixture_repo
    runner = Metadata({"main": ai, ai: ai})
    actual_audit = github_review.audit_source
    audits = []

    def counted_audit(root, revision=None, **kwargs):
        audits.append((revision, kwargs))
        return actual_audit(root, revision=revision, **kwargs)

    monkeypatch.setattr(github_review, "audit_source", counted_audit)
    client, headers = _client(tmp_path, runner)
    assert client.post(PATH, headers=headers, json={"repo": REPO}).status_code == 400
    assert _register(client, headers).json["source_sync_allowed"]
    report = _review(client, headers, {})
    assert report["commit_sha"] == ai and report["ref"] == "main"
    assert report["coverage"]["complete"] and report["coverage"]["excluded_files"] >= 1
    rows = _checks(report)
    assert rows["output_preflight"]["status"] == "observed"
    assert rows["output_preflight"]["evidence"][0]["path"] == "app.py"
    assert rows["output_preflight"]["evidence"][0]["line"] == 4
    assert rows["task_evidence"]["status"] == "observed"
    assert rows["task_evidence"]["evidence"][0]["line"] == 5
    assert rows["input_preflight"]["status"] == "needs_review"
    assert rows["input_preflight"]["evidence"][0]["context"] == "example"
    assert rows["memory_consent"]["status"] == "needs_review"
    assert rows["memory_consent"]["evidence"][0]["context"] == "test"
    assert rows["artifact_preflight"]["status"] == "needs_review"
    assert rows["artifact_preflight"]["evidence"][0]["observation"] == "ai_sdk_import"
    serialized = json.dumps(report)
    assert "synthetic-private-value" not in serialized
    assert "example-credential-never-returned" not in serialized
    assert "fixture must never be executed" not in serialized
    assert fetched == [ai]
    assert audits == [(ai, {"ai_controls": True})]
    queued = client.post(
        PATH, headers=headers, json={"repo": REPO, "ref": ai, "async": True}
    )
    assert queued.status_code == 202
    for _ in range(200):
        result = client.get("/api/v1/github/jobs/" + queued.json["job_id"]).json
        if result["status"] in ("completed", "failed"):
            break
        time.sleep(0.025)
    _validate("GitHubJob", result)
    assert result["status"] == "completed", result
    assert result["result"]["kind"] == "github_ai_safety_review"
    assert result["result"]["commit_sha"] == ai
    assert result["result"]["source_report_sha256"] == report["source_report_sha256"]
    assert fetched == [ai]
    assert len(audits) == 2


def test_no_supported_ai_entry_and_partial_coverage_remain_unknown(
    tmp_path, fixture_repo
):
    source, ordinary, ai, partial, _ = fixture_repo
    runner = Metadata({"main": ordinary, "partial": partial})
    client, headers = _client(tmp_path, runner)
    assert _register(client, headers).status_code == 200
    report = _review(client, headers, {})
    assert report["commit_sha"] == ordinary
    rows = _checks(report)
    assert rows["input_preflight"]["status"] == "unknown"
    assert rows["input_preflight"]["evidence"][0]["context"] == "example"
    assert "No supported AI" in rows["input_preflight"]["explanation"]
    assert rows["task_evidence"]["status"] == "unknown"
    assert rows["memory_encryption"]["status"] == "unknown"

    report = _review(client, headers, {"ref": "partial"})
    assert report["status"] == "unknown"
    assert report["coverage"]["unknown_files"] >= 1
    assert report["source_report_sha256"]
    rows = _checks(report)
    assert rows["input_preflight"]["status"] == "unknown"
    assert rows["output_preflight"]["status"] == "observed"
    assert not rows["output_preflight"]["coverage_complete"]

    legacy = audit_source(source, revision=ai)
    extended = audit_source(source, revision=ai, ai_controls=True)
    assert len(extended["rules"]) == len(legacy["rules"]) + 2
    assert extended["rules"][:-2] == legacy["rules"]
    assert audit_source(source, revision=ai) == legacy


def test_metadata_missing_and_mismatch_are_unknown_and_never_fetch(
    tmp_path, fixture_repo
):
    _, _, ai, _, fetched = fixture_repo
    incorrect = "a" * 40
    runner = Metadata({incorrect: ai})
    client, headers = _client(tmp_path, runner)
    assert _register(client, headers).status_code == 200
    missing = _review(client, headers, {"ref": "unknown-branch"})
    assert missing["status"] == "unknown" and missing["commit_sha"] is None
    assert missing["source_report_sha256"] is None
    assert all(row["status"] == "unknown" for row in missing["checks"])
    assert missing["reason"] == "malformed_response"
    wrong = _review(client, headers, {"ref": incorrect})
    assert wrong["reason"] == "commit_changed"
    assert wrong["commit_sha"] is None
    assert not fetched
    assert (
        client.post(
            PATH, headers=headers, json={"repo": REPO, "ref": "--invalid"}
        ).status_code
        == 400
    )
    assert (
        client.post(
            PATH, headers=headers, json={"repo": "different-owner/unregistered"}
        ).status_code
        == 400
    )


def test_registration_not_enough_for_source_permission(tmp_path, fixture_repo):
    _, _, ai, _, fetched = fixture_repo
    runner = Metadata({"main": ai})
    runner.account = "synthetic-reader"
    runner.writable = False
    client, headers = _client(tmp_path, runner)
    registered = _register(client, headers)
    assert registered.status_code == 200
    assert registered.json["registered"]
    assert not registered.json["source_sync_allowed"]
    response = client.post(PATH, headers=headers, json={"repo": REPO, "async": True})
    assert response.status_code == 400
    assert not any(path.endswith("/commits") for path in runner.requests)
    assert not fetched


def test_identity_mismatch_and_stale_permission_reject_before_fetch(
    tmp_path, fixture_repo
):
    _, _, ai, _, fetched = fixture_repo
    runner = Metadata({"main": ai})
    client, headers = _client(tmp_path, runner)
    assert _register(client, headers).status_code == 200
    runner.repository_id = 122
    assert client.post(PATH, headers=headers, json={"repo": REPO}).status_code == 400
    runner.repository_id = 121
    runner.account = "different-reader"
    runner.writable = False
    assert client.post(PATH, headers=headers, json={"repo": REPO}).status_code == 400
    assert not fetched


def test_new_guarded_sdk_factory_is_recognized_by_opt_in_control_audit():
    python_source = (
        "from forgedan.protection.client import ProtectionClient\n"
        "client = ProtectionClient()\n"
        "guard = client.guarded_text_exchange()\n"
        "guard.run_stream('fixture')\n"
    )
    js_source = (
        "import { ProtectionClient } from '@forgedan/protection';\n"
        "const client = new ProtectionClient();\n"
        "const guard = client.guardedTextExchange();\n"
        "guard.runStream('fixture');\n"
    )
    for inspect, text, path in (
        (_python_signals, python_source, "app.py"),
        (_javascript_signals, js_source, "app.ts"),
    ):
        ordinary = inspect(text, path)
        extended = inspect(text, path, ai_controls=True)
        expected = {"input_preflight", "output_preflight"}
        assert not (expected & {row[0] for row in ordinary})
        assert expected <= {row[0] for row in extended}
        assert {row[1] for row in extended if row[0] in expected} == {4}
