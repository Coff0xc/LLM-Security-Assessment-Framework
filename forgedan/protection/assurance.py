"""Integrity-sealed linkage between source snapshots and GitHub CI observations."""

import hashlib
import hmac
import json
import re

from .github_link import GitHubConnection, github_observations
from .source_audit import audit_source, verify_source_audit


def _digest(body):
    try:
        canonical = json.dumps(
            body,
            sort_keys=True,
            ensure_ascii=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("ascii")
    except (ValueError, TypeError, RecursionError):
        raise ValueError("Invalid assurance report structure") from None
    return hashlib.sha256(canonical).hexdigest()


def _binding(source, github, repository):
    revision = source.get("revision")
    commit = github.get("commit")
    identity = github.get("repository")
    if not isinstance(commit, dict):
        commit = {}
    if not isinstance(identity, dict):
        identity = {}
    sha, remote_repo = commit.get("sha"), identity.get("full_name")
    if not revision or not sha or not repository or not isinstance(remote_repo, str):
        status = "unknown"
    elif revision != sha or repository.casefold() != remote_repo.casefold():
        status = "mismatch"
    else:
        status = "matched"
    return {
        "status": status,
        "local_revision": revision,
        "remote_sha": sha,
        "repository": remote_repo,
        "local_repository": repository,
    }


def inspect_github(repo, ref=None, connection=None):
    snapshot = (connection or GitHubConnection()).inspect(repo, ref)
    return {**snapshot, "observations": github_observations(snapshot)}


def collect_assurance(workspace, repo, revision="HEAD", connection=None):
    """Collect exact commit evidence. Working tree has its own independent audit."""
    canonical_repo = workspace.require_repo(repo)
    root = workspace.require_source()
    if revision is None:
        revision = "HEAD"
    source = audit_source(root, revision=revision)
    if source.get("mode") != "commit" or not source.get("revision"):
        raise ValueError("Linked assurance requires an immutable local commit")
    remote = inspect_github(canonical_repo, source["revision"], connection)
    body = {
        "schema_version": "1.0",
        "source": source,
        "github": remote,
        "binding": _binding(source, remote, workspace.repository),
        "limitations": [
            "A matching commit links inspected source bytes to a GitHub repository and its observed checks.",
            "Workflow and check observations are timestamped; later GitHub state may change.",
            "The report digest detects changes to the saved bytes. It is not a digital signature.",
            "Source assurance records observed AI control evidence, not all possible security defects.",
        ],
    }
    return {**body, "report_sha256": _digest(body)}


def verify_assurance(report, workspace):
    """Reproduce the local source part and verify the saved remote snapshot integrity."""
    if not isinstance(report, dict) or set(report) != {
        "schema_version",
        "source",
        "github",
        "binding",
        "limitations",
        "report_sha256",
    }:
        raise ValueError("Invalid linked assurance report")
    stored = report["report_sha256"]
    body = {key: value for key, value in report.items() if key != "report_sha256"}
    if (
        report["schema_version"] != "1.0"
        or not isinstance(stored, str)
        or not re.fullmatch(r"[0-9a-f]{64}", stored)
        or not hmac.compare_digest(_digest(body), stored)
    ):
        return {
            "integrity": "fail",
            "source": None,
            "binding": None,
            "status": "mismatch",
            "reason": "Saved report digest differs",
        }
    if not isinstance(report["source"], dict) or not isinstance(report["github"], dict):
        raise ValueError("Invalid linked evidence structure")
    source = verify_source_audit(report["source"], workspace.require_source())
    current_binding = _binding(report["source"], report["github"], workspace.repository)
    if (
        report["binding"] != current_binding
        or current_binding["status"] == "mismatch"
        or source["status"] == "mismatch"
    ):
        status = "mismatch"
    elif current_binding["status"] == "unknown" or source["status"] == "unknown":
        status = "unknown"
    else:
        status = "observed"
    return {
        "integrity": "pass",
        "source": source,
        "binding": current_binding,
        "status": status,
        "reason": "Local source replay and saved snapshot digest checked; remote status was not refreshed.",
    }
