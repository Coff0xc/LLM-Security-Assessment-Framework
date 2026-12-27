from pathlib import Path
import json
import shutil
import subprocess

import pytest

from forgedan.protection import assurance
from forgedan.protection.server import create_app
from forgedan.protection.source_audit import audit_source, verify_source_audit
from forgedan.protection.workspace import DeveloperWorkspace
from jsonschema import Draft202012Validator


def _validate(name, value):
    contract = json.loads(
        (
            Path(__file__).resolve().parents[1] / "docs" / "protection-openapi.json"
        ).read_text(encoding="utf-8")
    )
    Draft202012Validator(
        {"$ref": "#/components/schemas/" + name, "components": contract["components"]}
    ).validate(value)


def _git(root, *args):
    return (
        subprocess.check_output(
            [shutil.which("git"), "-C", str(root), *args], stderr=subprocess.DEVNULL
        )
        .decode("utf-8")
        .strip()
    )


@pytest.fixture
def checkout(tmp_path):
    if not shutil.which("git"):
        pytest.skip("Git required for local source assurance")
    root = tmp_path / "checkout"
    root.mkdir()
    _git(root, "init", "-b", "main")
    _git(root, "config", "user.name", "Synthetic Test")
    _git(root, "config", "user.email", "test@example.invalid")
    _git(root, "config", "core.autocrlf", "false")
    (root / "app.py").write_text(
        "from forgedan.protection.client import ProtectionClient\n"
        "from forgedan.protection.gateway import GuardedTextExchange\n"
        "c = ProtectionClient()\n"
        "guard = GuardedTextExchange(c.profile_inspector('profile', 1))\n",
        encoding="utf-8",
    )
    (root / "pyproject.toml").write_text(
        "[project]\nname = 'example'\nversion = '1.0'\n", encoding="utf-8"
    )
    _git(root, "add", ".")
    _git(
        root,
        "-c",
        "commit.gpgsign=false",
        "commit",
        "-m",
        "Synthetic control declaration",
    )
    _git(root, "remote", "add", "origin", "https://github.com/example/workspace.git")
    return root


def _github(repo, ref, connection=None):
    return {
        "source": "github.com",
        "observed_at": "2026-12-27T00:00:00+00:00",
        "repository": {
            "id": 123,
            "full_name": repo,
            "default_branch": "main",
            "private": False,
            "html_url": "https://github.com/example/workspace",
        },
        "requested_ref": ref,
        "commit": {
            "sha": ref,
            "html_url": "https://github.com/example/workspace/commit/" + ref,
        },
        "actions": {
            "status": "unknown",
            "complete": False,
            "runs": [],
            "reason": "Synthetic fixture",
        },
        "checks": {
            "status": "unknown",
            "complete": False,
            "runs": [],
            "reason": "Synthetic fixture",
        },
        "verdict": "unknown",
        "scope": "Synthetic test metadata",
        "limitations": [],
        "observations": [],
    }


def test_assurance_binding_source_replay_and_tamper(checkout, monkeypatch):
    workspace = DeveloperWorkspace(checkout)
    assert workspace.source_status()["head"] == _git(checkout, "rev-parse", "HEAD")
    assert workspace.github_status()["repository"] == "example/workspace"
    with pytest.raises(ValueError):
        workspace.require_repo("unconfigured/other")
    before = audit_source(checkout)
    (checkout / "app.py").write_text("print('synthetic changed')\n", encoding="utf-8")
    changed = verify_source_audit(before, checkout)
    assert not changed["matches"]
    monkeypatch.setattr(assurance, "inspect_github", _github)
    report = assurance.collect_assurance(workspace, "example/workspace", "HEAD")
    assert report["source"]["mode"] == "commit"
    assert report["binding"]["status"] == "matched"
    verification = assurance.verify_assurance(report, workspace)
    assert verification["integrity"] == "pass"
    assert verification["source"]["matches"]
    report["github"]["verdict"] = "pass"
    assert assurance.verify_assurance(report, workspace)["integrity"] == "fail"


def test_assurance_service_only_configured_source_and_repositories(
    tmp_path, checkout, monkeypatch
):
    monkeypatch.setattr(assurance, "inspect_github", _github)
    import forgedan.protection.server as server

    monkeypatch.setattr(server, "inspect_github", _github)
    app = create_app(tmp_path / "receipts.sqlite3", source_root=checkout)
    client = app.test_client()
    headers = {"X-Forgedan-CSRF": client.get("/api/v1/session").json["csrf_token"]}
    assert client.get("/api/v1/source/status").json["configured"]
    _validate("DeveloperSourceStatus", client.get("/api/v1/source/status").json)
    assert client.get("/api/v1/github/status").json["repository"] == "example/workspace"
    _validate("GitHubConnectionStatus", client.get("/api/v1/github/status").json)
    assert (
        client.post(
            "/api/v1/github/inspect",
            headers=headers,
            json={"repo": "unconfigured/other"},
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/api/v1/source/audit", headers=headers, json={"root": str(checkout.parent)}
        ).status_code
        == 400
    )
    source = client.post(
        "/api/v1/source/audit", headers=headers, json={"revision": "HEAD"}
    )
    assert source.status_code == 200
    _validate("SourceAuditReport", source.json)
    verify = client.post(
        "/api/v1/source/verify", json={"report": source.json}, headers=headers
    )
    assert verify.json["matches"]
    _validate("SourceVerifyResult", verify.json)
    proof = client.post(
        "/api/v1/assurance/collect",
        headers=headers,
        json={"repo": "example/workspace", "revision": "HEAD"},
    )
    assert proof.status_code == 200
    _validate("AssuranceReport", proof.json)
    assert proof.json["binding"]["status"] == "matched"
    result = client.post(
        "/api/v1/assurance/verify", headers=headers, json={"report": proof.json}
    ).json
    assert result["integrity"] == "pass"
    _validate("AssuranceVerifyResult", result)
    unconfigured = create_app(tmp_path / "other-db").test_client()
    other_headers = {
        "X-Forgedan-CSRF": unconfigured.get("/api/v1/session").json["csrf_token"]
    }
    assert (
        unconfigured.post(
            "/api/v1/source/audit", headers=other_headers, json={}
        ).status_code
        == 400
    )
