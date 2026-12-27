import json
import subprocess

import pytest

from forgedan.protection.github_checks import check_preview, publish_check


def test_preview_is_scoped_and_offline():
    report = {
        "kind": "github_commit_comparison",
        "repo": "owner/repo",
        "head_sha": "b" * 40,
        "report_sha256": "a" * 64,
    }
    payload = check_preview(
        "owner/repo", report, {"status": "observed", "matches": True}
    )
    assert payload["conclusion"] == "success"
    assert "absence of defects" in payload["output"]["summary"]

    def no_network(*args, **kwargs):
        pytest.fail("Preview must not invoke a remote write")

    assert not publish_check("owner/repo", payload, runner=no_network)["published"]
    assert (
        check_preview("owner/repo", report, {"status": "unknown", "matches": False})[
            "conclusion"
        ]
        == "neutral"
    )
    with pytest.raises(ValueError):
        check_preview("other/repo", report, {"status": "observed", "matches": True})


def test_explicit_publication_transport_mock(monkeypatch):
    monkeypatch.setattr(
        "forgedan.protection.github_checks._trusted_executable", lambda _: "/usr/bin/gh"
    )
    payload = check_preview(
        "owner/repo",
        {
            "kind": "github_commit_comparison",
            "repo": "owner/repo",
            "head_sha": "b" * 40,
            "report_sha256": "a" * 64,
        },
        {"status": "observed", "matches": True},
    )

    def fake(args, **kwargs):
        assert args[-4:] == ["POST", "repos/owner/repo/check-runs", "--input", "-"]
        assert json.loads(kwargs["input"]) == payload
        return subprocess.CompletedProcess(
            args, 0, json.dumps({"id": 42, "head_sha": "b" * 40}).encode()
        )

    published = publish_check("owner/repo", payload, confirm=True, runner=fake)
    assert published["published"] and published["check_id"] == 42
