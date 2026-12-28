"""Use synthetic local Git objects; tests never fetch a network repository."""

import json
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from forgedan.protection import github_review
from forgedan.protection.github_review import GitHubSourceCache
from forgedan.protection.source_audit import audit_source

REPO = "synthetic-owner/synthetic-project"


def _git(directory, *args):
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.upper().startswith("GIT_")
    }
    result = subprocess.run(
        [
            "git",
            "-C",
            str(directory),
            "-c",
            "user.email=fixture@example.invalid",
            "-c",
            "user.name=Synthetic fixture",
            "-c",
            "core.autocrlf=false",
            *args,
        ],
        check=True,
        capture_output=True,
        env=env,
    )
    return result.stdout.decode().strip()


@pytest.fixture
def objects(tmp_path, monkeypatch):
    source = tmp_path / "fixture"
    source.mkdir()
    _git(source, "init", "--quiet")
    (source / "app.py").write_bytes(b"def summarize(text):\n    return text\n")
    (source / "old.py").write_bytes(b"old = True\n")
    _git(source, "add", "app.py", "old.py")
    _git(source, "commit", "-m", "base", "--quiet")
    base = _git(source, "rev-parse", "HEAD")
    (source / "app.py").write_bytes(
        b"from forgedan.protection.client import ProtectionClient\n"
        b"client=ProtectionClient()\n"
        b"client.inspect('fixture', source='model')\n"
    )
    (source / "new.py").write_bytes(b"new = True\n")
    (source / "old.py").unlink()
    _git(source, "add", "-A")
    _git(source, "commit", "-m", "head", "--quiet")
    head = _git(source, "rev-parse", "HEAD")
    fetched = []

    def local_objects(git, directory, workspace, repo, sha):
        assert repo == REPO
        fetched.append(sha)
        # Fixture-only injection into the dedicated cache. The production
        # fetch path below remains HTTPS-only and accepts no local URL.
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

    monkeypatch.setattr(github_review, "_fetch", local_objects)
    return source, base, head, fetched


def test_exact_commit_review_and_cache_only_replay(tmp_path, objects):
    source, base, head, fetched = objects
    cache = GitHubSourceCache(tmp_path / "cache", [REPO])
    review = cache.review(REPO, base, head)
    assert review["status"] == "observed"
    assert review["repo"] == REPO
    assert review["base_sha"] == base and review["head_sha"] == head
    assert review["coverage"] == {
        "complete": True,
        "base_complete": True,
        "head_complete": True,
    }
    assert fetched == [base, head]
    changes = {item["path"]: item["change"] for item in review["file_changes"]}
    assert changes == {"app.py": "modified", "new.py": "added", "old.py": "removed"}
    rule = next(
        item for item in review["rule_changes"] if item["id"] == "output_preflight"
    )
    assert rule["before_status"] == "not_present" and rule["after_status"] == "observed"
    assert rule["after_application_status"] == "observed"
    assert rule["after_evidence"][0]["path"] == "app.py"
    assert rule["after_evidence"][0]["line"] == 3
    assert len(rule["after_evidence"][0]["sha256"]) == 64
    assert cache.verify(review)["matches"] is True
    assert fetched == [base, head]
    assert cache.review(REPO, base, head, fetch=False) == review
    cached = cache._directory(REPO)
    assert {item.name for item in cached.iterdir()} == {".git", "identity.json"}
    source_report = audit_source(source, revision=head)
    assert cache.verify_source(REPO, source_report)["status"] == "observed"
    assert cache.verify_source(REPO, source_report)["matches"] is True
    assert "fixture', source" not in json.dumps(review)


def test_cache_miss_authorization_and_exact_sha(tmp_path):
    cache = GitHubSourceCache(tmp_path / "cache", [REPO])
    one, two = "1" * 40, "2" * 40
    result = cache.review(REPO, one, two, fetch=False)
    assert result["status"] == "unknown"
    assert result["revisions"]["base"]["reason"] == "cache_missing"
    assert result["file_changes"] == [] and result["rule_changes"] == []
    assert cache.verify(result)["status"] == "unknown"
    with pytest.raises(ValueError, match="authorized"):
        cache.review("different/project", one, two)
    with pytest.raises(ValueError, match="40-hex"):
        cache.review(REPO, "HEAD", two)
    with pytest.raises(ValueError, match="canonical"):
        GitHubSourceCache(tmp_path / "cache2", ["https://github.com/a/b"])
    with pytest.raises(ValueError, match="immutable"):
        cache.verify_source(REPO, {"mode": "working_tree"})


def test_tampered_receipt_and_cache_configuration(tmp_path, objects):
    _, base, head, _ = objects
    cache = GitHubSourceCache(tmp_path / "cache", [REPO])
    report = cache.review(REPO, base, head)
    modified = dict(report)
    modified["status"] = "unknown"
    assert cache.verify(modified)["status"] == "mismatch"
    config = cache._directory(REPO) / ".git" / "config"
    config.write_bytes(
        config.read_bytes() + b"\n[credential]\n\thelper = invalid-fixture\n"
    )
    unavailable = cache.review(REPO, base, head, fetch=False)
    assert unavailable["status"] == "unknown"
    assert unavailable["revisions"]["base"]["reason"] == "cache_configuration_changed"


def test_cache_lock_symlink_cannot_redirect_writes(tmp_path):
    cache = GitHubSourceCache(tmp_path / "cache", [REPO])
    outside = tmp_path / "unexpected"
    try:
        (cache.workspace / "workspace.lock").symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks are unavailable")
    result = cache.ensure_commit(REPO, "a" * 40, fetch=False)
    assert result["status"] == "unknown"
    assert result["reason"] == "unsafe_cache_path"
    assert not outside.exists()


def test_equal_revisions_only_fetch_once_concurrently(tmp_path, objects):
    _, _, head, fetched = objects
    directory = tmp_path / "cache"
    one = GitHubSourceCache(directory, [REPO])
    two = GitHubSourceCache(directory, [REPO])
    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [
            executor.submit(cache.review, REPO, head, head) for cache in (one, two)
        ]
        reports = [future.result(timeout=30) for future in futures]
    assert reports[0] == reports[1]
    assert reports[0]["status"] == "observed"
    assert fetched == [head]


def test_wrong_object_and_unavailable_commit_do_not_claim_success(
    tmp_path, objects, monkeypatch
):
    source, base, head, _ = objects
    cache = GitHubSourceCache(tmp_path / "cache", [REPO])

    def wrong_commit(git, directory, workspace, repo, sha):
        _git(
            directory,
            "fetch",
            "--no-tags",
            "--depth=1",
            "--no-write-fetch-head",
            str(source),
            base,
        )

    monkeypatch.setattr(github_review, "_fetch", wrong_commit)
    report = cache.review(REPO, base, head)
    assert report["status"] == "unknown"
    assert report["revisions"]["base"]["status"] == "observed"
    assert report["revisions"]["head"]["reason"] == "exact_commit_unavailable"
    assert report["file_changes"] == []


def test_https_fetch_arguments_and_config_are_bounded(tmp_path, monkeypatch):
    directory = tmp_path / "cache"
    directory.mkdir()
    calls = []

    class Finished:
        returncode = 0

        def poll(self):
            return self.returncode

    def popen(command, **kwargs):
        calls.append((command, kwargs))
        return Finished()

    monkeypatch.setattr(github_review, "_credential_helpers", lambda *args: ["manager"])
    monkeypatch.setattr(github_review.subprocess, "Popen", popen)
    monkeypatch.setattr(github_review, "_commit_available", lambda *args: True)
    exact = "a" * 40
    github_review._fetch("git", directory, directory, REPO, exact)
    assert len(calls) == 1
    command, kwargs = calls[0]
    assert command[-2:] == ["https://github.com/" + REPO + ".git", exact]
    assert ("core.longpaths=true" in command) == (os.name == "nt")
    assert "fetch" in command and "checkout" not in command and "push" not in command
    assert (
        "--depth=1" in command
        and "--no-recurse-submodules" in command
        and "--no-tags" in command
    )
    env = kwargs["env"]
    configs = [
        (env[f"GIT_CONFIG_KEY_{index}"], env[f"GIT_CONFIG_VALUE_{index}"])
        for index in range(int(env["GIT_CONFIG_COUNT"]))
    ]
    assert ("http.followRedirects", "false") in configs and (
        "http.sslVerify",
        "true",
    ) in configs
    assert ("credential.helper", "manager") in configs
    assert env["GIT_ALLOW_PROTOCOL"] == "https" and env["GIT_TERMINAL_PROMPT"] == "0"


def test_helper_forms_exclude_shell_fragments():
    assert github_review._accepted_helper("manager")
    assert github_review._accepted_helper("!gh auth git-credential")
    assert github_review._accepted_helper(
        '!"C:/Program Files/GitHub CLI/gh.exe" auth git-credential'
    )
    assert not github_review._accepted_helper("!echo synthetic")
    assert not github_review._accepted_helper("!gh auth git-credential; echo synthetic")
    assert not github_review._accepted_helper('!"$(echo gh)" auth git-credential')
