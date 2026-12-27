"""Regression cases for bounded, local source evidence and reproducibility."""

import json
import os
import subprocess

import pytest

from forgedan.protection.source_audit import audit_source, verify_source_audit


def _git(root, *args):
    env = {
        key: value for key, value in os.environ.items() if not key.startswith("GIT_")
    }
    result = subprocess.run(
        [
            "git",
            "-C",
            str(root),
            "-c",
            "user.email=audit@example.invalid",
            "-c",
            "user.name=Synthetic audit",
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
def repo(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init")
    return root


def _write(root, name, text):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))
    return path


def _rule(report, rule):
    return next(item for item in report["rules"] if item["id"] == rule)


def test_worktree_contexts_line_mapping_and_no_code_execution(repo):
    source = (
        "from forgedan.protection.client import ProtectionClient\n"
        "client = ProtectionClient()\n"
        "client.inspect('example', source='user')\n"
        "client.inspect('example', source='model')\n"
        "client.inspect_artifact('draft.txt', b'example')\n"
        "client.inspect_profile('synthetic', 'draft', revision=3)\n"
        "client.remember({'consent': True, 'scope': 'demo', 'purpose': 'draft'})\n"
        "raise RuntimeError('synthetic marker; importing this module would fail')\n"
    )
    _write(repo, "app.py", source)
    _write(
        repo,
        "tests/test_example.py",
        "from forgedan.protection.client import ProtectionClient\ndef test_local():\n    assert True\n",
    )
    _write(
        repo,
        "examples/demo.ts",
        'import { ProtectionClient } from "@forgedan/protection";\n'
        'const client = new ProtectionClient();\nclient.inspect({source:"model",text:"example"});\n',
    )
    _write(
        repo,
        ".github/workflows/release.yml",
        "steps:\n  - uses: example/action@"
        + "a" * 40
        + "\n  - run: forgedan-protect gate examples/gate.json\n",
    )
    _write(
        repo,
        "examples/gate.json",
        '{"cases":[{"id":"one","kind":"content","input":{},"expected":"pass"}]}',
    )
    _write(repo, "package.json", '{"dependencies":{"example":"1.2.3"}}')
    _write(repo, ".env.example", "FORGEDAN_PROTECT_MEMORY_KEY=\n")
    _write(repo, ".gitignore", "ignored.py\n")
    _write(repo, "ignored.py", "ignored synthetic marker")
    _write(repo, ".env", "synthetic-private-material")
    _git(repo, "add", "app.py", "tests/test_example.py", ".github", ".gitignore")
    report = audit_source(repo)
    rules = {item["id"]: item for item in report["rules"]}
    for rule in (
        "sdk_reference",
        "input_preflight",
        "output_preflight",
        "artifact_preflight",
        "profile_revision",
        "ci_gate",
        "gate_fixture",
        "protection_tests",
        "dependency_manifest",
        "dependency_pin",
        "ci_action_revision",
        "memory_consent",
        "memory_encryption",
    ):
        assert rules[rule]["status"] == "observed", rule
    output = rules["output_preflight"]
    assert output["application_status"] == "observed"
    assert output["contexts"] == {"application_source": 1, "example": 1}
    evidence = next(item for item in output["evidence"] if item["path"] == "app.py")
    assert evidence["line"] == 4
    app = next(
        item for item in report["inventory"]["entries"] if item["path"] == "app.py"
    )
    assert evidence["sha256"] == app["sha256"]
    assert report["inventory"]["untracked_source_count"] >= 3
    assert "ignored.py" not in json.dumps(report)
    assert "synthetic-private-material" not in json.dumps(report)
    assert "synthetic marker" not in json.dumps(report)
    assert verify_source_audit(report, repo)["matches"]


def test_commit_is_immutable_and_worktree_reports_changes(repo):
    _write(repo, "app.py", 'message = "committed"\n')
    _git(repo, "add", "app.py")
    _git(repo, "commit", "-m", "initial")
    revision = _git(repo, "rev-parse", "HEAD")
    committed = audit_source(repo, "HEAD")
    initial = audit_source(repo)
    assert committed["revision"] == revision
    assert committed["mode"] == "commit"
    assert initial["inventory"]["working_tree_vs_index"] == "equal"
    _write(repo, "app.py", 'message = "changed"\n')
    _write(repo, "new.py", "print('new source')\n")
    changed = audit_source(repo)
    assert changed["inventory"]["working_tree_vs_index"] == "different"
    assert changed["inventory"]["index_vs_head"] == "equal"
    assert changed["inventory"]["untracked_source_count"] == 1
    assert audit_source(repo, revision) == committed
    assert verify_source_audit(committed, repo)["status"] == "observed"
    verification = verify_source_audit(initial, repo)
    assert verification["status"] == "mismatch"
    assert {"new.py", "app.py"} <= set(verification["changed_paths"])
    _git(repo, "add", "app.py")
    assert audit_source(repo)["inventory"]["index_vs_head"] == "different"


def test_test_example_only_does_not_claim_production_and_invalid_source_unknown(repo):
    _write(
        repo,
        "examples/only.py",
        "from forgedan.protection.client import ProtectionClient\n"
        "client=ProtectionClient()\nclient.inspect('example')\n",
    )
    report = audit_source(repo)
    assert _rule(report, "input_preflight")["status"] == "observed"
    assert _rule(report, "input_preflight")["application_status"] == "not_present"
    assert _rule(report, "output_preflight")["status"] == "not_present"
    _write(repo, "broken.py", "def broken(\n")
    report = audit_source(repo)
    assert not report["inventory"]["complete"]
    assert _rule(report, "output_preflight")["status"] == "unknown"
    assert verify_source_audit(report, repo)["status"] == "unknown"


def test_revision_absent_and_shadowed_client_not_false_positive(repo):
    _write(
        repo,
        "app.py",
        "from forgedan.protection.client import ProtectionClient\n"
        "client=ProtectionClient()\n"
        "client.inspect_profile('id','draft')\n"
        "def unrelated(client):\n"
        "    client.inspect('unrelated', source='model')\n",
    )
    report = audit_source(repo)
    assert _rule(report, "profile_revision")["status"] == "not_present"
    assert _rule(report, "output_preflight")["status"] == "not_present"
    assert _rule(report, "input_preflight")["status"] == "observed"


def test_symlink_and_sensitive_paths_are_not_read(repo, tmp_path):
    outside = tmp_path / "secret.py"
    outside.write_text("data='outside synthetic marker'", encoding="utf-8")
    try:
        (repo / "linked.py").symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks are unavailable")
    _write(repo, ".env", "synthetic secret")
    report = audit_source(repo)
    linked = next(
        item for item in report["inventory"]["entries"] if item["path"] == "linked.py"
    )
    assert linked["status"] == "unknown"
    assert linked["sha256"] is None
    assert "outside synthetic marker" not in json.dumps(report)
    assert not any(".env" in item["path"] for item in report["inventory"]["entries"])


def test_report_tampering_invalid_revision_and_wrong_root(repo):
    _write(repo, "app.py", "print('hello')\n")
    report = audit_source(repo)
    report["rules"][0]["status"] = "fail"
    assert verify_source_audit(report, repo)["status"] == "mismatch"
    with pytest.raises(ValueError, match="Revision"):
        audit_source(repo, "--output=other")
    subdir = repo / "sub"
    subdir.mkdir()
    with pytest.raises(ValueError, match="exact Git worktree root"):
        audit_source(subdir)


def test_repository_executable_does_not_override_system_git(repo, monkeypatch):
    _write(repo, "app.py", "print('hello')\n")
    fake = repo / ("git.exe" if os.name == "nt" else "git")
    fake.write_bytes(b"This synthetic file must never be executed.")
    fake.chmod(0o700)
    monkeypatch.setenv("PATH", str(repo) + os.pathsep + os.environ.get("PATH", ""))
    report = audit_source(repo)
    assert report["inventory"]["complete"]
    assert any(item["path"] == "app.py" for item in report["inventory"]["entries"])
