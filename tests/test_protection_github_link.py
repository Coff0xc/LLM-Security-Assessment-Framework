"""Offline connector checks for exact-revision GitHub metadata and unknown coverage."""

from datetime import datetime
import json
from urllib.parse import parse_qs, urlsplit

import pytest

from forgedan.protection.core import demo_task, evaluate_task
from forgedan.protection.github_link import (
    GitHubConnection,
    GitHubConnectionError,
    github_observations,
)

SHA = "a" * 40
OTHER_SHA = "b" * 40
REPO = "example-owner/example-repo"
DATE = "2026-12-27T10:00:00Z"


def _repository():
    return {
        "id": 123,
        "full_name": REPO,
        "default_branch": "main",
        "private": False,
        "html_url": "https://not-the-service.invalid",
    }


def _commit(sha=SHA):
    return [
        {
            "sha": sha,
            "commit": {"committer": {"date": DATE}, "message": "omitted-message"},
            "files": [{"patch": "omitted-patch"}],
        }
    ]


def _run(identifier, conclusion="success", status="completed", sha=SHA):
    return {
        "id": identifier,
        "head_sha": sha,
        "name": "Synthetic\ncheck",
        "status": status,
        "conclusion": conclusion,
        "created_at": DATE,
        "updated_at": DATE,
        "started_at": DATE,
        "completed_at": DATE,
        "html_url": f"https://github.com/{REPO}/runs/{identifier}",
        "details_url": "https://example.invalid",
    }


class Runner:
    def __init__(self, *, repository=None, commit=None, actions=None, checks=None):
        self.calls = []
        self.repository = _repository() if repository is None else repository
        self.commit = _commit() if commit is None else commit
        self.actions = (
            actions
            if actions is not None
            else [{"total_count": 1, "workflow_runs": [_run(1)]}]
        )
        self.checks = (
            checks
            if checks is not None
            else [{"total_count": 1, "check_runs": [_run(2)]}]
        )

    def __call__(self, args, timeout):
        assert args[:6] == ["gh", "api", "--hostname", "github.com", "--method", "GET"]
        assert 0 < timeout <= 20
        endpoint = args[-1]
        self.calls.append(endpoint)
        parsed = urlsplit(endpoint)
        query = parse_qs(parsed.query)
        if parsed.path == "repos/" + REPO:
            return self.repository
        if parsed.path == f"repos/{REPO}/commits":
            assert query["per_page"] == ["1"]
            return self.commit
        if parsed.path == f"repos/{REPO}/actions/runs":
            assert query["head_sha"] == [SHA]
            return self.actions[int(query["page"][0]) - 1]
        if parsed.path == f"repos/{REPO}/commits/{SHA}/check-runs":
            assert query["filter"] == ["all"]
            return self.checks[int(query["page"][0]) - 1]
        pytest.fail("Unexpected endpoint")


def test_exact_commit_and_statuses_convert_to_core_evidence():
    runner = Runner()
    result = GitHubConnection(runner).inspect(REPO)
    assert result["commit"]["sha"] == SHA
    assert result["resolved_ref"] == "main"
    assert result["repository"]["html_url"] == "https://github.com/" + REPO
    assert result["verdict"] == "pass"
    assert result["checks"]["runs"][0]["name"] == "Syntheticcheck"
    serialized = json.dumps(result)
    assert "omitted-message" not in serialized
    assert "omitted-patch" not in serialized
    assert "example.invalid" not in serialized
    evidence = github_observations(result)
    assert len({entry["id"] for entry in evidence}) == len(evidence)
    assert all(
        entry["source"] == "github.com" and entry["subject"].endswith("@" + SHA)
        for entry in evidence
    )
    task = demo_task()
    task.update(
        as_of=datetime.fromisoformat(result["observed_at"]).isoformat(),
        evidence=evidence,
        claims=[
            {
                "id": "github-build",
                "subject": evidence[0]["subject"],
                "field": "github:checks_verdict",
                "value": "pass",
            }
        ],
    )
    task["policy"]["allowed_sources"] = ["github.com"]
    assert evaluate_task(task)["axes"]["claim"] == "pass"
    assert len(runner.calls) == 4


def test_ref_is_encoded_and_exact_sha_mismatch_is_unknown():
    runner = Runner()
    result = GitHubConnection(runner).inspect(REPO, "refs/heads/feature/example")
    assert "sha=refs%2Fheads%2Ffeature%2Fexample" in runner.calls[1]
    mismatch = Runner(commit=_commit(OTHER_SHA))
    result = GitHubConnection(mismatch).inspect(REPO, SHA)
    assert result["commit"] is None
    assert result["verdict"] == "unknown"
    assert result["reason_code"] == "commit_changed"
    assert github_observations(result) == []
    assert len(mismatch.calls) == 2


def test_incomplete_pagination_does_not_attest_collection_success():
    runner = Runner(actions=[{"total_count": 2, "workflow_runs": [_run(1)]}])
    result = GitHubConnection(runner, max_pages=1, page_size=1).inspect(REPO)
    assert result["actions"]["reason_code"] == "page_limit"
    assert result["actions"]["verdict"] == "unknown"
    assert result["verdict"] == "unknown"
    evidence = {entry["field"]: entry["value"] for entry in github_observations(result)}
    assert evidence["github:actions_coverage"] == "incomplete"
    assert evidence["github:actions_verdict"] == "unknown"
    assert "github:actions_count" not in evidence


def test_multiple_pages_and_negative_or_pending_results():
    runner = Runner(
        actions=[
            {"total_count": 2, "workflow_runs": [_run(1)]},
            {"total_count": 2, "workflow_runs": [_run(2, "failure")]},
        ]
    )
    result = GitHubConnection(runner, max_pages=2, page_size=1).inspect(REPO)
    assert result["actions"]["complete"]
    assert result["actions"]["verdict"] == result["verdict"] == "fail"
    assert len(result["actions"]["runs"]) == 2
    pending = Runner(
        checks=[{"total_count": 1, "check_runs": [_run(2, None, "queued")]}]
    )
    result = GitHubConnection(pending).inspect(REPO)
    assert result["checks"]["complete"]
    assert result["verdict"] == "unknown"


def test_duplicate_page_or_unrelated_commit_marks_unknown():
    runner = Runner(
        actions=[
            {"total_count": 2, "workflow_runs": [_run(1)]},
            {"total_count": 2, "workflow_runs": [_run(1)]},
        ],
        checks=[{"total_count": 1, "check_runs": [_run(2, sha=OTHER_SHA)]}],
    )
    result = GitHubConnection(runner, max_pages=2, page_size=1).inspect(REPO)
    assert result["actions"]["reason_code"] == "malformed_response"
    assert result["checks"]["reason_code"] == "malformed_response"
    assert result["verdict"] == "unknown"


def test_longest_repository_coordinates_fit_task_evidence_identifiers():
    snapshot = GitHubConnection(Runner()).inspect(REPO)
    snapshot["repository"]["full_name"] = "a" * 39 + "/" + "b" * 100
    snapshot["repository"]["id"] = 2**63 - 1
    evidence = github_observations(snapshot)
    assert all(len(row["id"]) <= 160 and len(row["subject"]) <= 160 for row in evidence)
    assert all(
        row["subject"] == f"github.com/repository/{2**63 - 1}@{SHA}" for row in evidence
    )
    task = demo_task()
    task.update(
        as_of=snapshot["observed_at"],
        evidence=evidence,
        claims=[
            {
                "id": "build",
                "subject": evidence[0]["subject"],
                "field": "github:checks_verdict",
                "value": "pass",
            }
        ],
    )
    task["policy"]["allowed_sources"] = ["github.com"]
    assert evaluate_task(task)["axes"]["claim"] == "pass"


def test_empty_collection_and_invalid_remote_link():
    runner = Runner(
        actions=[{"total_count": 0, "workflow_runs": []}],
        checks=[
            {
                "total_count": 1,
                "check_runs": [
                    {**_run(2), "html_url": "https://example.invalid/token"}
                ],
            }
        ],
    )
    result = GitHubConnection(runner).inspect(REPO)
    assert result["actions"]["complete"] and result["actions"]["verdict"] == "unknown"
    assert (
        result["checks"]["runs"][0]["html_url"]
        == f"https://github.com/{REPO}/commit/{SHA}/checks"
    )


def test_identity_mismatch_unavailable_and_errors_are_sanitized():
    renamed = Runner(repository={**_repository(), "full_name": "other/other"})
    result = GitHubConnection(renamed).inspect(REPO)
    assert result["reason_code"] == "repository_changed"
    assert result["repository"] is None
    assert len(renamed.calls) == 1

    def failing(*_):
        raise RuntimeError("sensitive diagnostic detail")

    result = GitHubConnection(failing).inspect(REPO)
    assert result["verdict"] == "unknown"
    assert "sensitive diagnostic" not in json.dumps(result)


@pytest.mark.parametrize(
    "repo",
    [
        "https://github.com/example-owner/example-repo",
        "example/repo/extra",
        "example/..",
        "example/with?query=1",
        "../repo",
        "example/{repo}",
        "example/repo\nother",
    ],
)
def test_reject_invalid_repository_coordinates(repo):
    runner = Runner()
    with pytest.raises(GitHubConnectionError) as exc:
        GitHubConnection(runner).inspect(repo)
    assert exc.value.code == "invalid_repository"
    assert runner.calls == []


@pytest.mark.parametrize(
    "ref",
    [
        "HEAD~1",
        "../main",
        "main?foo=bar",
        "--flag",
        "main..other",
        "refs/pull/1/head",
        "feature/.bad",
        "main.lock",
        "main//x",
        "feature\nline",
    ],
)
def test_reject_invalid_ref(ref):
    runner = Runner()
    with pytest.raises(GitHubConnectionError) as exc:
        GitHubConnection(runner).inspect(REPO, ref)
    assert exc.value.code == "invalid_ref"
    assert runner.calls == []
