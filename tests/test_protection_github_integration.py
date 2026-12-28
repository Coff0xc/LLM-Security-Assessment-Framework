"""Controlled read-only GitHub integration contracts and bounded archive import."""

from copy import deepcopy
import hashlib
import io
import json
from pathlib import Path
import stat
from urllib.parse import parse_qs, urlsplit
import zipfile

import pytest

from forgedan.protection.github_integration import (
    GitHubIntegration,
    GitHubIntegrationError,
)
from forgedan.protection.github_link import github_observations
from forgedan.protection.gates import evaluate_gate
from forgedan.protection.quality import evaluate_content_quality

REPO = "example-owner/example-repo"
SHA = "a" * 40
BASE = "b" * 40
AT = "2026-12-27T10:00:00+00:00"


def _digest(value, ascii_only=False):
    return hashlib.sha256(
        json.dumps(
            value,
            ensure_ascii=ascii_only,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
    ).hexdigest()


def _repo(full_name=REPO, ident=10):
    return {
        "id": ident,
        "full_name": full_name,
        "default_branch": "main",
        "private": True,
        "fork": False,
        "archived": False,
        "disabled": False,
        "visibility": "private",
        "permissions": {"admin": False, "pull": True, "push": True},
        "html_url": "https://example.invalid",
    }


def _pr(head_repo=None):
    return {
        "number": 3,
        "title": "Synthetic review",
        "state": "open",
        "draft": False,
        "mergeable": None,
        "mergeable_state": "unknown",
        "head": {"ref": "feature/example", "sha": SHA, "repo": head_repo},
        "base": {"ref": "main", "sha": BASE, "repo": _repo()},
        "created_at": AT,
        "updated_at": AT,
        "closed_at": None,
        "merged_at": None,
    }


def _source(sha=SHA):
    file_digest = "c" * 64
    inventory = {
        "entries": [
            {
                "path": "app.py",
                "origin": "commit",
                "category": "python",
                "status": "observed",
                "sha256": file_digest,
                "size_bytes": 27,
            }
        ],
        "complete": True,
        "counts": {"observed": 1},
    }
    body = {
        "schema_version": 1,
        "mode": "commit",
        "base_commit": sha,
        "revision": sha,
        "inventory": inventory,
        "rules": [
            {
                "id": "example",
                "status": "observed",
                "summary": "Synthetic evidence",
                "evidence": [
                    {
                        "path": "app.py",
                        "line": 1,
                        "sha256": file_digest,
                        "observation": "Synthetic",
                    }
                ],
            }
        ],
        "manifest_sha256": _digest(inventory),
        "limitations": ["Synthetic report"],
    }
    return {**body, "report_sha256": _digest(body)}


def _linked(sha=SHA):
    group = {
        "status": "known",
        "complete": True,
        "total_count": 0,
        "runs": [],
        "verdict": "unknown",
        "reason": "No observed runs",
        "reason_code": None,
        "observed_at": AT,
    }
    github = {
        "source": "github.com",
        "observed_at": AT,
        "repository": {**_repo(), "observed_at": AT},
        "commit": {"sha": sha, "observed_at": AT},
        "actions": group,
        "checks": group,
        "verdict": "unknown",
    }
    github["observations"] = github_observations(github)
    body = {
        "schema_version": "1.0",
        "source": _source(sha),
        "github": github,
        "binding": {
            "status": "matched",
            "local_revision": sha,
            "remote_sha": sha,
            "repository": REPO,
            "local_repository": REPO,
        },
        "limitations": ["Synthetic linked evidence"],
    }
    return {**body, "report_sha256": _digest(body, ascii_only=True)}


def _quality():
    return evaluate_content_quality(
        {
            "id": "synthetic",
            "cases": [
                {
                    "id": "clean",
                    "language": "en",
                    "text": "An ordinary update.",
                    "expected_kinds": [],
                    "protected_literals": [],
                }
            ],
        }
    )


def _gate():
    return evaluate_gate(
        {
            "cases": [
                {
                    "id": "clean",
                    "kind": "content",
                    "input": {"text": "Ordinary update"},
                    "expected": "pass",
                }
            ]
        }
    )


def _zip(parts):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, value in parts:
            archive.writestr(
                name, json.dumps(value) if isinstance(value, dict) else value
            )
    return data.getvalue()


class Runner:
    def __init__(self, archive=None, *, installation=False):
        self.calls = []
        self.binary_calls = []
        self.archive = (
            archive if archive is not None else _zip([("source.json", _source())])
        )
        self.installation = installation
        self.repos = [_repo()]
        self.branch_pages = [
            [{"name": "main", "commit": {"sha": SHA}, "protected": True}]
        ]
        self.pull_pages = [[_pr(_repo("other-owner/fork", 12))]]
        self.detail_pull = _pr(_repo("other-owner/fork", 12))
        self.detail_pull.update(mergeable=True, mergeable_state="clean", merged=False)
        self.artifact = {
            "id": 50,
            "name": "forgedan-source-assurance",
            "size_in_bytes": len(self.archive),
            "expired": False,
            "digest": "sha256:" + hashlib.sha256(self.archive).hexdigest(),
            "workflow_run": {"id": 30, "repository_id": 10, "head_sha": SHA},
        }

    def __call__(self, argv, timeout):
        assert argv[:6] == ["gh", "api", "--hostname", "github.com", "--method", "GET"]
        endpoint = argv[-1]
        self.calls.append(endpoint)
        path, query = urlsplit(endpoint).path, parse_qs(urlsplit(endpoint).query)
        page = int(query.get("page", ["1"])[0])
        size = int(query.get("per_page", ["50"])[0])
        if path == "user":
            if self.installation:
                raise RuntimeError("private diagnostic must not be shown")
            return {
                "id": 1,
                "login": "example-owner",
                "type": "User",
                "email": "not returned",
            }
        if path in ("user/repos", "installation/repositories"):
            rows = self.repos[(page - 1) * size : page * size]
            return (
                {"total_count": len(self.repos), "repositories": rows}
                if self.installation
                else rows
            )
        if path == "repos/" + REPO:
            return _repo()
        if path == f"repos/{REPO}/branches":
            return self.branch_pages[page - 1]
        if path == f"repos/{REPO}/pulls":
            assert query["state"] == ["open"]
            return self.pull_pages[page - 1]
        if path == f"repos/{REPO}/pulls/3":
            return self.detail_pull
        if path == f"repos/{REPO}/actions/runs/30":
            return {
                "id": 30,
                "repository": _repo(),
                "head_sha": SHA,
                "status": "completed",
                "conclusion": "success",
                "event": "push",
                "name": "Synthetic run",
            }
        if path == f"repos/{REPO}/actions/runs/30/artifacts":
            return {"total_count": 1, "artifacts": [deepcopy(self.artifact)]}
        if path == f"repos/{REPO}/actions/artifacts/50":
            return deepcopy(self.artifact)
        pytest.fail("Unexpected REST endpoint")

    def binary(self, argv, timeout, size):
        assert argv[:6] == ["gh", "api", "--hostname", "github.com", "--method", "GET"]
        assert argv[-1] == f"repos/{REPO}/actions/artifacts/50/zip"
        assert "--allow-escape-sequences" in argv
        assert size > len(self.archive)
        self.binary_calls.append(argv)
        return self.archive


def test_user_and_installation_discovery_uses_authorized_endpoints():
    runner = Runner()
    client = GitHubIntegration(runner)
    identity = client.identity()
    assert identity["mode"] == "user"
    assert identity["account"]["login"] == "example-owner"
    assert "email" not in identity["account"]
    discovered = client.repositories()
    assert (
        discovered["complete"]
        and discovered["repositories"][0]["permissions"]["push"] is True
    )
    assert discovered["repositories"][0]["permissions"]["maintain"] is None
    assert any("user/repos?" in call for call in runner.calls)
    runner = Runner(installation=True)
    client = GitHubIntegration(runner)
    identity = client.identity()
    assert identity["mode"] == "installation" and identity["installation"]["id"] is None
    assert client.repositories()["complete"]
    assert all("user/repos?" not in call for call in runner.calls)


def test_metadata_branches_and_pr_are_exact_and_fork_aware():
    runner = Runner()
    client = GitHubIntegration(runner)
    repository = client.repository(REPO)["repository"]
    assert repository["html_url"] == "https://github.com/" + REPO
    assert client.branches(REPO)["branches"][0]["sha"] == SHA
    pull = client.pull_requests(REPO)["pull_requests"][0]
    assert pull["head"]["sha"] == SHA and pull["base"]["sha"] == BASE
    assert pull["fork"] is True and pull["mergeable"] is None
    detail = client.pull_request(REPO, 3)["pull_request"]
    assert detail["mergeable"] is True and detail["merged"] is False
    assert "https://example.invalid" not in json.dumps(detail)


def test_bounded_pagination_partial_results():
    runner = Runner()
    runner.repos.append(_repo("example-owner/other", 11))
    client = GitHubIntegration(runner, max_pages=1, page_size=1)
    result = client.repositories()
    assert result["status"] == "unknown" and not result["complete"]
    assert result["reason_code"] == "page_limit" and len(result["repositories"]) == 1


def test_valid_artifact_import_and_explicit_report_selection():
    archive = _zip(
        [
            ("source.json", _source()),
            ("linked.json", _linked()),
            ("quality.json", _quality()),
            ("gate.json", _gate()),
            ("gate.xml", "not imported"),
        ]
    )
    runner = Runner(archive)
    client = GitHubIntegration(runner, runner.binary)
    inventory = client.artifacts(REPO, 30)
    assert inventory["complete"] and inventory["run"]["head_sha"] == SHA
    result = client.import_report(REPO, 30, 50, expected_sha=SHA)
    assert result["status"] == "known"
    assert result["report_kind"] == "linked_assurance"
    assert result["commit_binding"] == "exact_report_revision"
    assert result["archive_digest_verified"]
    assert "gate.xml" not in result["available_reports"]
    for name, kind, integrity in (
        ("source.json", "source_audit", "digest_verified"),
        ("quality.json", "quality", "digest_verified"),
        ("gate.json", "gate", "digest_calculated"),
    ):
        result = client.import_report(REPO, 30, 50, expected_sha=SHA, report_name=name)
        assert result["status"] == "known"
        assert result["report_filename"] == name and result["report_kind"] == kind
        assert result["report_integrity"] == integrity
        if kind in ("quality", "gate"):
            assert result["commit_binding"] == "artifact_run_companion"


def test_wrong_run_sha_and_expired_artifact_prevent_download():
    runner = Runner()
    client = GitHubIntegration(runner, runner.binary)
    assert (
        client.import_report(REPO, 30, 50, expected_sha=BASE)["reason_code"]
        == "report_mismatch"
    )
    runner.artifact["expired"] = True
    assert client.import_report(REPO, 30, 50)["reason_code"] == "artifact_expired"
    assert not runner.binary_calls


@pytest.mark.parametrize(
    "parts,reason",
    [
        ([("source.json", _source(BASE))], "report_mismatch"),
        ([("source.json", {**_source(), "report_sha256": "0" * 64})], "report_invalid"),
        ([("source.json", b'{"mode":"commit","mode":"commit"}')], "report_invalid"),
        (
            [("source.json", _source()), ("../unexpected.txt", "ignored")],
            "archive_invalid",
        ),
        ([("source.json", _source()), ("SOURCE.JSON", "ignored")], "archive_invalid"),
        (
            [("source.json", _source()), ("assurance-reports/source.json", _source())],
            "archive_invalid",
        ),
        ([("quality.json", _quality())], "report_missing"),
        ([("data.json", {"unexpected": True})], "report_missing"),
    ],
)
def test_import_refuses_invalid_or_unbound_content(parts, reason):
    runner = Runner(_zip(parts))
    result = GitHubIntegration(runner, runner.binary).import_report(REPO, 30, 50)
    assert result["status"] == "unknown" and result["report"] is None
    assert result["reason_code"] == reason


def test_archive_digest_and_run_association_must_match():
    runner = Runner()
    runner.artifact["digest"] = "sha256:" + "0" * 64
    assert (
        GitHubIntegration(runner, runner.binary).import_report(REPO, 30, 50)[
            "reason_code"
        ]
        == "artifact_mismatch"
    )
    runner = Runner()
    runner.artifact["workflow_run"]["id"] = 31
    result = GitHubIntegration(runner, runner.binary).import_report(REPO, 30, 50)
    assert result["report"] is None and not runner.binary_calls


def test_archive_link_member_and_unavailable_selection():
    info = zipfile.ZipInfo("outside-link")
    info.create_system = 3
    info.external_attr = (stat.S_IFLNK | 0o777) << 16
    runner = Runner(_zip([("source.json", _source()), (info, "outside-target")]))
    assert (
        GitHubIntegration(runner, runner.binary).import_report(REPO, 30, 50)[
            "reason_code"
        ]
        == "archive_invalid"
    )
    runner = Runner()
    client = GitHubIntegration(runner, runner.binary)
    result = client.import_report(REPO, 30, 50, report_name="linked.json")
    assert result["reason_code"] == "report_missing" and result[
        "available_reports"
    ] == ["source.json"]
    with pytest.raises(GitHubIntegrationError):
        client.import_report(REPO, 30, 50, report_name="../source.json")


def test_invalid_input_cannot_construct_arbitrary_api_calls():
    runner = Runner()
    client = GitHubIntegration(runner, runner.binary)
    with pytest.raises(ValueError):
        client.repository("https://github.com/example-owner/example-repo")
    with pytest.raises(GitHubIntegrationError):
        client.pull_requests(REPO, "other")
    with pytest.raises(GitHubIntegrationError):
        client.artifacts(REPO, -3)
    with pytest.raises(GitHubIntegrationError):
        client.import_report(REPO, 30, 50, expected_sha="HEAD")
    assert runner.calls == []


def _legacy_fixture():
    # Existing checked-in, synthetic handoff fixture. The tests only inspect
    # archive integrity metadata and never return individual suite records.
    return (
        Path(__file__).resolve().parents[1]
        / "docs"
        / "sample-report-pack"
        / "ready-for-handoff"
        / "handoff.zip"
    ).read_bytes()


def test_legacy_handoff_returns_only_integrity_summary():
    nested = _legacy_fixture()
    runner = Runner(
        _zip([("suite-ready/handoff.zip", nested), ("suite-smoke/handoff.zip", nested)])
    )
    result = GitHubIntegration(runner, runner.binary).import_report(
        REPO, 30, 50, expected_sha=SHA
    )
    assert result["status"] == "known" and result["report_kind"] == "legacy_suite"
    assert result["report_filename"] == "suite-ready/handoff.zip"
    assert result["archive_digest_verified"] is True
    assert result["commit_binding"] == "artifact_run_companion"
    summary = result["report"]
    assert summary["valid"] is True
    assert summary["artifact_count"] == summary["valid_artifact_count"]
    assert summary["schema_validation_count"] == summary["valid_schema_count"]
    assert summary["archive_sha256"] == hashlib.sha256(nested).hexdigest()
    assert summary["report_sha256"] == _digest(
        {k: v for k, v in summary.items() if k != "report_sha256"}, ascii_only=True
    )
    assert set(summary) == {
        "schema_version",
        "valid",
        "archive_sha256",
        "manifest_sha256",
        "manifest_schema",
        "artifact_count",
        "valid_artifact_count",
        "schema_validation_count",
        "valid_schema_count",
        "error_count",
        "cross_artifact_consistency",
        "verification_scope",
        "report_sha256",
    }


def test_legacy_manifest_fallback_verifies_declared_member_hashes_only():
    with zipfile.ZipFile(io.BytesIO(_legacy_fixture())) as archive:
        members = [
            ("suite-ready/" + name, archive.read(name)) for name in archive.namelist()
        ]
    runner = Runner(_zip(members))
    result = GitHubIntegration(runner, runner.binary).import_report(
        REPO, 30, 50, report_name="suite-ready/suite-manifest.json"
    )
    assert result["status"] == "known"
    summary = result["report"]
    assert summary["valid"] and summary["verification_scope"] == "manifest_hashes"
    assert summary["cross_artifact_consistency"] is None
    assert summary["artifact_count"] == summary["valid_artifact_count"]


def test_nested_unsafe_legacy_member_refused_before_verification():
    bad = _zip([("../outside.txt", "must never be written")])
    runner = Runner(_zip([("handoff.zip", bad)]))
    result = GitHubIntegration(runner, runner.binary).import_report(REPO, 30, 50)
    assert result["status"] == "unknown" and result["report"] is None
    assert result["reason_code"] == "archive_invalid"


def test_legacy_qa_reference_uses_hash_fallback_without_legacy_path_reader(monkeypatch):
    with zipfile.ZipFile(io.BytesIO(_legacy_fixture())) as archive:
        members = [
            (name, archive.read(name))
            for name in archive.namelist()
            if name not in ("suite-qa-receipt.json", "suite-qa-receipt.md")
        ]
    members.append(
        ("suite-qa-receipt.json", {"manifest": "/untrusted/outside/manifest.json"})
    )

    def forbidden(*_):
        pytest.fail("Path-based legacy QA verification was invoked")

    monkeypatch.setattr("forgedan.suite.verify_suite_archive", forbidden)
    runner = Runner(_zip([("handoff.zip", _zip(members))]))
    result = GitHubIntegration(runner, runner.binary).import_report(REPO, 30, 50)
    # This fixture can originally declare the QA receipt in its manifest. If
    # replacing it breaks the declared hash, the importer must refuse it.
    if result["status"] == "known":
        assert result["report"]["verification_scope"] == "manifest_hashes"
    else:
        assert result["report"] is None
        assert result["reason_code"] == "report_invalid"


def test_pr_proof_cli_wrapper_reduces_to_exact_raw_comparison_report():
    body = {
        "schema_version": 1,
        "kind": "github_commit_comparison",
        "repo": REPO,
        "base_sha": BASE,
        "head_sha": SHA,
        "status": "observed",
        "revisions": {"base": {"sha": BASE}, "head": {"sha": SHA}},
        "file_changes": [],
        "rule_changes": [],
        "coverage": {"complete": True},
        "limitations": ["Synthetic comparison"],
    }
    raw = {**body, "report_sha256": _digest(body)}
    pull = GitHubIntegration(Runner()).pull_request(REPO, 3)["pull_request"]
    wrapper = {
        "pull_request": pull,
        "report": raw,
        "review_id": "12345678-0000-1234-abcd-1234567890ab",
    }
    runner = Runner(_zip([("pr-proof.json", wrapper)]))
    result = GitHubIntegration(runner, runner.binary).import_report(REPO, 30, 50)
    assert result["status"] == "known" and result["report"] == raw
    assert "pull_request" not in result["report"]
    bad = deepcopy(wrapper)
    bad["pull_request"]["head"]["sha"] = BASE
    runner = Runner(_zip([("pr-proof.json", bad)]))
    result = GitHubIntegration(runner, runner.binary).import_report(REPO, 30, 50)
    assert result["status"] == "unknown" and result["reason_code"] == "report_mismatch"


def test_workflow_run_exact_attempt_and_repository_binding():
    runner = Runner()
    endpoint = f"repos/{REPO}/actions/runs/30"
    raw = {
        "id": 30,
        "repository": _repo(),
        "head_sha": SHA,
        "status": "completed",
        "conclusion": "success",
        "run_attempt": 2,
        "updated_at": AT,
    }

    def read(argv, timeout):
        if argv[-1] in {endpoint, endpoint + "/attempts/2"}:
            runner.calls.append(argv[-1])
            return dict(raw)
        return runner(argv, timeout)

    client = GitHubIntegration(read)
    assert client.workflow_run(REPO, 30)["run"]["attempt"] == 2
    assert client.workflow_run(REPO, 30, 2)["run"]["head_sha"] == SHA
    assert endpoint + "/attempts/2" in runner.calls
    raw["run_attempt"] = 3
    assert client.workflow_run(REPO, 30, 2)["status"] == "unknown"
    raw["repository"] = _repo(ident=99)
    assert client.workflow_run(REPO, 30)["status"] == "unknown"
