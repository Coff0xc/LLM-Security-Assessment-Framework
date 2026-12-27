"""Read-only GitHub evidence for a repository selected by the operator.

The connector reads repository, commit-list, workflow-run and check-run metadata.
It does not download repository files, run code, inspect vulnerabilities, trigger
workflows or manage GitHub credentials. A passing status describes observed
reported checks only. GitHub checks and their availability may change.
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
import os
import re
from pathlib import Path
import subprocess
import time
from unicodedata import category
from urllib.parse import urlencode, urlsplit

from .source_audit import _trusted_executable

SOURCE = "github.com"
API_VERSION = "2022-11-28"
_OWNER = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?\Z")
_REPO = re.compile(r"[A-Za-z0-9_.-]{1,100}\Z")
_REF = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,199}\Z")
_SHA = re.compile(r"[0-9a-fA-F]{40}\Z")
_STATUSES = frozenset(
    ("requested", "queued", "in_progress", "completed", "waiting", "pending")
)
_CONCLUSIONS = frozenset(
    (
        "success",
        "failure",
        "cancelled",
        "timed_out",
        "action_required",
        "startup_failure",
        "stale",
        "neutral",
        "skipped",
    )
)
_FAILURES = frozenset(
    ("failure", "cancelled", "timed_out", "action_required", "startup_failure", "stale")
)
_MAX_RESPONSE_BYTES = 12 * 1024 * 1024


class GitHubConnectionError(ValueError):
    """Sanitized connector error. No subprocess stderr, headers or credentials."""

    def __init__(self, code):
        messages = {
            "invalid_repository": "Provide an explicit GitHub owner/repository.",
            "invalid_ref": "Provide a bounded branch, tag, or full commit SHA.",
            "invalid_limits": "Invalid GitHub request limits.",
            "cli_unavailable": "GitHub CLI is unavailable.",
            "metadata_unavailable": "GitHub metadata could not be retrieved; check connectivity and authorized access.",
            "time_limit": "GitHub metadata request exceeded its configured time limit.",
            "malformed_response": "GitHub returned unexpected or incomplete metadata.",
            "repository_changed": "GitHub returned a different repository identity; confirm its canonical owner and name.",
            "commit_changed": "The returned commit did not match the requested full SHA.",
            "invalid_snapshot": "Provide a connector-produced snapshot with valid metadata.",
        }
        self.code = code if code in messages else "metadata_unavailable"
        super().__init__(messages[self.code])


def _utc_now():
    return datetime.now(timezone.utc).isoformat()


def _repository(value):
    if not isinstance(value, str) or value.count("/") != 1:
        raise GitHubConnectionError("invalid_repository")
    owner, name = value.split("/")
    if (
        not _OWNER.fullmatch(owner)
        or "--" in owner
        or not _REPO.fullmatch(name)
        or name in (".", "..")
    ):
        raise GitHubConnectionError("invalid_repository")
    return owner, name


def _reference(value):
    if not isinstance(value, str) or not _REF.fullmatch(value):
        raise GitHubConnectionError("invalid_ref")
    if (
        ".." in value
        or value.endswith(".")
        or value.endswith("/")
        or any(
            not part or part.startswith(".") or part.endswith(".lock")
            for part in value.split("/")
        )
    ):
        raise GitHubConnectionError("invalid_ref")
    if value.startswith("refs/") and not value.startswith(
        ("refs/heads/", "refs/tags/")
    ):
        raise GitHubConnectionError("invalid_ref")
    if _SHA.fullmatch(value):
        return value.lower()
    return value


def _sha(value):
    if not isinstance(value, str) or not _SHA.fullmatch(value):
        raise GitHubConnectionError("malformed_response")
    return value.lower()


def _positive_id(value):
    if type(value) is not int or not 1 <= value <= 2**63 - 1:
        raise GitHubConnectionError("malformed_response")
    return value


def _timestamp(value):
    if value is None:
        return None
    if not isinstance(value, str) or not 10 < len(value) <= 64:
        raise GitHubConnectionError("malformed_response")
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if result.tzinfo is None:
            raise ValueError()
        return result.astimezone(timezone.utc).isoformat()
    except (ValueError, OverflowError):
        raise GitHubConnectionError("malformed_response") from None


def _label(value):
    if not isinstance(value, str):
        return "Unnamed"
    # Workflow/check names are supplied by the repository or integration.
    return (
        "".join(c for c in value[:200] if category(c) not in {"Cc", "Cf", "Cs"}).strip()
        or "Unnamed"
    )


def _enum(value, accepted):
    return value if isinstance(value, str) and value in accepted else "unknown"


def _check_link(value, canonical, sha, run_id):
    fallback = f"https://github.com/{canonical}/commit/{sha}/checks"
    if not isinstance(value, str) or len(value) > 1000:
        return fallback
    try:
        url = urlsplit(value)
    except ValueError:
        return fallback
    if (
        url.scheme != "https"
        or url.netloc.lower() != "github.com"
        or url.query
        or url.fragment
    ):
        return fallback
    prefix = "/" + canonical
    if not url.path.lower().startswith(prefix.lower() + "/"):
        return fallback
    suffix = url.path[len(prefix) :]
    if suffix not in (f"/runs/{run_id}", f"/commit/{sha}/checks") and not re.fullmatch(
        r"/actions/runs/[0-9]+/job/[0-9]+", suffix
    ):
        return fallback
    return "https://github.com/" + canonical + suffix


def _default_runner(args, timeout):
    env = os.environ.copy()
    env.update(
        {
            "GH_PROMPT_DISABLED": "1",
            "GH_NO_UPDATE_NOTIFIER": "1",
            "GH_NO_EXTENSION_UPDATE_NOTIFIER": "1",
            "GH_PAGER": "cat",
            "NO_COLOR": "1",
            "CLICOLOR": "0",
        }
    )
    try:
        result = subprocess.run(
            args,
            shell=False,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            env=env,
            timeout=timeout,
            check=False,
            cwd=str(Path(args[0]).parent),
        )
    except subprocess.TimeoutExpired:
        raise GitHubConnectionError("time_limit") from None
    except OSError:
        raise GitHubConnectionError("cli_unavailable") from None
    if result.returncode:
        raise GitHubConnectionError("metadata_unavailable")
    if len(result.stdout) > _MAX_RESPONSE_BYTES:
        raise GitHubConnectionError("malformed_response")
    try:
        return json.loads(result.stdout.decode("utf-8"))
    except (UnicodeError, ValueError, RecursionError):
        raise GitHubConnectionError("malformed_response") from None


def _unavailable(code="metadata_unavailable", *, rows=None, total=None):
    err = GitHubConnectionError(code)
    return {
        "status": "unknown",
        "complete": False,
        "total_count": total,
        "runs": rows or [],
        "verdict": "unknown",
        "reason": str(err),
        "reason_code": err.code,
        "observed_at": _utc_now(),
    }


def _verdict(rows):
    if any(r["status"] == "completed" and r["conclusion"] in _FAILURES for r in rows):
        return "fail"
    if rows and all(
        r["status"] == "completed" and r["conclusion"] == "success" for r in rows
    ):
        return "pass"
    return "unknown"


class GitHubConnection:
    """Bounded metadata requests via an existing authenticated GitHub CLI.

    An optional runner accepts (argv, timeout_seconds) and returns decoded JSON.
    This allows offline deterministic testing of request construction.
    """

    def __init__(
        self, runner=None, max_pages=3, page_size=50, timeout=20, total_timeout=60
    ):
        if (
            type(max_pages) is not int
            or type(page_size) is not int
            or not 1 <= max_pages <= 5
            or not 1 <= page_size <= 100
            or max_pages * page_size > 200
            or type(timeout) not in (int, float)
            or type(total_timeout) not in (int, float)
            or not 1 <= timeout <= 60
            or not timeout <= total_timeout <= 180
        ):
            raise GitHubConnectionError("invalid_limits")
        self.runner = runner or _default_runner
        self.executable = "gh" if runner is not None else _trusted_executable("gh")
        self.max_pages = max_pages
        self.page_size = page_size
        self.timeout = timeout
        self.total_timeout = total_timeout

    def _get(self, endpoint, deadline):
        if not self.executable:
            raise GitHubConnectionError("cli_unavailable")
        remaining = deadline - time.monotonic()
        if remaining < 0.05:
            raise GitHubConnectionError("time_limit")
        argv = [
            self.executable,
            "api",
            "--hostname",
            SOURCE,
            "--method",
            "GET",
            "--header",
            "Accept: application/vnd.github+json",
            "--header",
            f"X-GitHub-Api-Version: {API_VERSION}",
            endpoint,
        ]
        # Endpoint is constructed from validated repository coordinates and
        # constant REST path fragments; no API URL or arguments come from input.
        try:
            return self.runner(argv, min(self.timeout, remaining))
        except GitHubConnectionError:
            raise
        except subprocess.TimeoutExpired:
            raise GitHubConnectionError("time_limit") from None
        except Exception:
            # Injected runners and local CLI errors are never exposed verbatim.
            raise GitHubConnectionError("metadata_unavailable") from None

    @staticmethod
    def _run_row(row, canonical, sha, check):
        if not isinstance(row, dict):
            raise GitHubConnectionError("malformed_response")
        identifier = _positive_id(row.get("id"))
        if _sha(row.get("head_sha")) != sha:
            raise GitHubConnectionError("malformed_response")
        conclusion = row.get("conclusion")
        result = {
            "id": identifier,
            "name": _label(row.get("name")),
            "head_sha": sha,
            "status": _enum(row.get("status"), _STATUSES),
            "conclusion": (
                None if conclusion is None else _enum(conclusion, _CONCLUSIONS)
            ),
        }
        if check:
            result.update(
                started_at=_timestamp(row.get("started_at")),
                completed_at=_timestamp(row.get("completed_at")),
                html_url=_check_link(row.get("html_url"), canonical, sha, identifier),
            )
        else:
            result.update(
                created_at=_timestamp(row.get("created_at")),
                updated_at=_timestamp(row.get("updated_at")),
                html_url=f"https://github.com/{canonical}/actions/runs/{identifier}",
            )
        return result

    def _collection(self, canonical, sha, check, deadline):
        path = (
            f"repos/{canonical}/commits/{sha}/check-runs"
            if check
            else f"repos/{canonical}/actions/runs"
        )
        key = "check_runs" if check else "workflow_runs"
        filters = {"filter": "all"} if check else {"head_sha": sha}
        rows, seen = [], set()
        total = None
        for page in range(1, self.max_pages + 1):
            endpoint = (
                path
                + "?"
                + urlencode({**filters, "per_page": self.page_size, "page": page})
            )
            try:
                response = self._get(endpoint, deadline)
                if not isinstance(response, dict):
                    raise GitHubConnectionError("malformed_response")
                current_total, batch = response.get("total_count"), response.get(key)
                if (
                    type(current_total) is not int
                    or current_total < 0
                    or (total is not None and total != current_total)
                    or not isinstance(batch, list)
                    or len(batch) > self.page_size
                ):
                    raise GitHubConnectionError("malformed_response")
                total = current_total
                for item in batch:
                    row = self._run_row(item, canonical, sha, check)
                    if row["id"] in seen:
                        raise GitHubConnectionError("malformed_response")
                    seen.add(row["id"])
                    rows.append(row)
                if len(rows) > total:
                    raise GitHubConnectionError("malformed_response")
                if len(rows) == total:
                    verdict = _verdict(rows)
                    return {
                        "status": "known",
                        "complete": True,
                        "total_count": total,
                        "runs": rows,
                        "verdict": verdict,
                        "reason": (
                            "All returned runs report success."
                            if verdict == "pass"
                            else (
                                "At least one completed run reports a negative conclusion."
                                if verdict == "fail"
                                else "No runs were observed, or the available conclusions are not all successful."
                            )
                        ),
                        "reason_code": None,
                        "observed_at": _utc_now(),
                    }
                if len(batch) < self.page_size:
                    raise GitHubConnectionError("malformed_response")
            except GitHubConnectionError as exc:
                return _unavailable(exc.code, rows=rows, total=total)
        result = _unavailable("metadata_unavailable", rows=rows, total=total)
        result.update(
            reason="The bounded page limit was reached before the reported collection was complete.",
            reason_code="page_limit",
        )
        return result

    def inspect(self, repo: str, ref=None) -> dict:
        """Resolve an explicit repository and reference and inspect its reported checks."""
        owner, name = _repository(repo)
        ref = _reference(ref) if ref is not None else None
        requested_repo = f"{owner}/{name}"
        deadline = time.monotonic() + self.total_timeout
        result = {
            "source": SOURCE,
            "observed_at": _utc_now(),
            "requested_repo": requested_repo,
            "requested_ref": ref,
            "resolved_ref": None,
            "repository": None,
            "commit": None,
            "actions": _unavailable(),
            "checks": _unavailable(),
            "verdict": "unknown",
            "reason": "Repository or commit metadata is unavailable.",
            "scope": "GitHub repository, commit-list and reported Actions/check metadata for one exact commit.",
            "limitations": [
                "No repository files are downloaded or executed.",
                "GitHub-reported success does not establish what was tested or independently verify safety.",
                "The snapshot does not establish required branch checks, artifact integrity or deployment state.",
                "Collection completeness is bounded and based on the metadata returned by GitHub.",
            ],
        }
        try:
            details = self._get(f"repos/{requested_repo}", deadline)
            if not isinstance(details, dict):
                raise GitHubConnectionError("malformed_response")
            canonical = details.get("full_name")
            try:
                _repository(canonical)
            except GitHubConnectionError:
                raise GitHubConnectionError("malformed_response") from None
            if canonical.lower() != requested_repo.lower():
                raise GitHubConnectionError("repository_changed")
            try:
                default_branch = _reference(details.get("default_branch"))
            except GitHubConnectionError:
                raise GitHubConnectionError("malformed_response") from None
            if type(details.get("private")) is not bool:
                raise GitHubConnectionError("malformed_response")
            result["repository"] = {
                "id": _positive_id(details.get("id")),
                "full_name": canonical,
                "default_branch": default_branch,
                "private": details["private"],
                "html_url": f"https://github.com/{canonical}",
                "observed_at": _utc_now(),
            }
            resolved_ref = ref or default_branch
            result["resolved_ref"] = resolved_ref
            # List commits returns commit metadata. The singular commit endpoint
            # can return changed files and patches, which are outside this scope.
            response = self._get(
                f"repos/{canonical}/commits?"
                + urlencode({"sha": resolved_ref, "per_page": 1}),
                deadline,
            )
            if (
                not isinstance(response, list)
                or len(response) != 1
                or not isinstance(response[0], dict)
            ):
                raise GitHubConnectionError("malformed_response")
            item = response[0]
            sha = _sha(item.get("sha"))
            if _SHA.fullmatch(resolved_ref) and sha != resolved_ref.lower():
                raise GitHubConnectionError("commit_changed")
            nested = item.get("commit")
            committer = nested.get("committer") if isinstance(nested, dict) else None
            committed = (
                _timestamp(committer.get("date"))
                if isinstance(committer, dict)
                else None
            )
            result["commit"] = {
                "sha": sha,
                "html_url": f"https://github.com/{canonical}/commit/{sha}",
                "committed_at": committed,
                "observed_at": _utc_now(),
            }
        except GitHubConnectionError as exc:
            result.update(reason=str(exc), reason_code=exc.code, observed_at=_utc_now())
            result["actions"] = _unavailable(exc.code)
            result["checks"] = _unavailable(exc.code)
            return result
        result["actions"] = self._collection(canonical, sha, False, deadline)
        result["checks"] = self._collection(canonical, sha, True, deadline)
        verdicts = (result["actions"]["verdict"], result["checks"]["verdict"])
        if "fail" in verdicts:
            result.update(
                verdict="fail",
                reason="A complete returned collection includes a negative conclusion.",
            )
        elif verdicts == ("pass", "pass"):
            result.update(
                verdict="pass",
                reason="Both complete returned collections report successful runs.",
            )
        else:
            result.update(
                verdict="unknown",
                reason="Reported checks are incomplete, absent, or not all successful.",
            )
        result["reason_code"] = None
        result["observed_at"] = _utc_now()
        return result


def github_observations(snapshot, purpose=None):
    """Convert a connector snapshot into exact-subject task evidence records.

    Purpose remains a task-policy attribute; it is not an assertion by GitHub.
    Callers must use a snapshot produced by the authorized local connector.
    """
    if not isinstance(snapshot, dict) or snapshot.get("source") != SOURCE:
        raise GitHubConnectionError("invalid_snapshot")
    if purpose is not None and (
        not isinstance(purpose, str) or not purpose.strip() or len(purpose) > 160
    ):
        raise GitHubConnectionError("invalid_snapshot")
    repo, commit = snapshot.get("repository"), snapshot.get("commit")
    if repo is None or commit is None:
        return []
    try:
        if not isinstance(repo, dict) or not isinstance(commit, dict):
            raise GitHubConnectionError("invalid_snapshot")
        canonical = repo["full_name"]
        _repository(canonical)
        sha = _sha(commit["sha"])
        subject = f"github.com/{canonical}@{sha}"
        # A long repository coordinate can exceed the task evidence subject
        # limit; use an unambiguous repository ID plus full SHA when needed.
        identifier = _positive_id(repo["id"])
        if len(subject) > 160:
            subject = f"github.com/repository/{identifier}@{sha}"
        if type(repo["private"]) is not bool:
            raise GitHubConnectionError("invalid_snapshot")
        records = []

        def add(field, value, at):
            observed = _timestamp(at)
            if observed is None:
                raise GitHubConnectionError("invalid_snapshot")
            records.append(
                {
                    "id": "github:" + str(identifier) + ":" + sha + ":" + field,
                    "subject": subject,
                    "field": "github:" + field,
                    "value": value,
                    "source": SOURCE,
                    "observed_at": observed,
                }
            )

        # Identifiers are represented as strings to preserve precision for
        # JSON consumers and remain within the scalar numeric policy bounds.
        add("repository_id", str(identifier), repo["observed_at"])
        add("repository_name", canonical, repo["observed_at"])
        add("default_branch", _reference(repo["default_branch"]), repo["observed_at"])
        add("private", repo["private"], repo["observed_at"])
        add("commit_sha", sha, commit["observed_at"])
        for key in ("actions", "checks"):
            group = snapshot[key]
            if (
                not isinstance(group, dict)
                or type(group["complete"]) is not bool
                or group["verdict"] not in ("pass", "fail", "unknown")
                or not isinstance(group["runs"], list)
                or len(group["runs"]) > 200
            ):
                raise GitHubConnectionError("invalid_snapshot")
            at = group["observed_at"]
            add(
                key + "_coverage", "complete" if group["complete"] else "incomplete", at
            )
            if group["complete"]:
                total = group["total_count"]
                if (
                    type(total) is not int
                    or total != len(group["runs"])
                    or group.get("status") != "known"
                    or group["verdict"] != _verdict(group["runs"])
                ):
                    raise GitHubConnectionError("invalid_snapshot")
                add(key + "_count", total, at)
                add(key + "_verdict", group["verdict"], at)
            else:
                if group["verdict"] != "unknown":
                    raise GitHubConnectionError("invalid_snapshot")
                add(key + "_verdict", "unknown", at)
            seen = set()
            for run in group["runs"]:
                run_id = _positive_id(run["id"])
                if run_id in seen or _sha(run["head_sha"]) != sha:
                    raise GitHubConnectionError("invalid_snapshot")
                seen.add(run_id)
                status = _enum(run["status"], _STATUSES)
                conclusion = _enum(run["conclusion"], _CONCLUSIONS)
                value = status + ":" + conclusion if status == "completed" else status
                add(f"{key}_run_{run_id}_state", value, at)
        return records
    except (KeyError, TypeError, ValueError, AttributeError):
        raise GitHubConnectionError("invalid_snapshot") from None
