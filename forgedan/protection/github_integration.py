"""Read-only integration with an operator's existing GitHub CLI session.

All REST requests use fixed GitHub endpoints. Repository discovery is scoped to
the authenticated user or installation. Artifact imports never extract an
archive, execute content, retrieve repository source, or manage credentials.
"""

from __future__ import annotations

import hashlib
import hmac
import io
import json
import os
import re
import stat
import subprocess
from pathlib import Path
import tempfile
import threading
import time
import zipfile
import zlib
from unicodedata import category
from urllib.parse import quote, urlencode

from .github_link import (
    API_VERSION,
    SOURCE,
    GitHubConnection,
    GitHubConnectionError,
    _positive_id,
    _reference,
    _repository,
    _sha,
    _timestamp,
    _utc_now,
    github_observations,
)
from .quality_cycle import normalize_quality_report

MAX_ARTIFACT_BYTES = 20 * 1024 * 1024
MAX_ZIP_MEMBERS = 128
MAX_ZIP_EXPANDED_BYTES = 48 * 1024 * 1024
MAX_REPORT_BYTES = 8 * 1024 * 1024
MAX_ZIP_RATIO = 1000
_DIGEST = re.compile(r"[0-9a-f]{64}\Z")
_GITHUB_DIGEST = re.compile(r"sha256:([0-9a-f]{64})\Z")
_LOGIN = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}(?:\[bot\])?\Z")
_PERMISSIONS = ("admin", "push", "pull", "maintain", "triage")
_RELATIVE_REPORTS = {
    "linked.json": "linked_assurance",
    "forgedan-assurance.json": "linked_assurance",
    "source.json": "source_audit",
    "forgedan-source-audit.json": "source_audit",
    "pr-proof.json": "github_commit_comparison",
    "github-review.json": "github_commit_comparison",
    "comparison.json": "github_commit_comparison",
    "quality.json": "quality",
    "quality-holdout.json": "quality",
    "quality-regression-v2.json": "quality",
    "quality-regression-v3.json": "quality",
    "gate.json": "gate",
}
_REPORT_FILES = {
    **_RELATIVE_REPORTS,
    **{"assurance-reports/" + name: kind for name, kind in _RELATIVE_REPORTS.items()},
}
_LEGACY_FILES = (
    "suite-ready/handoff.zip",
    "reports/suite-ready/handoff.zip",
    "handoff.zip",
    "suite-smoke/handoff.zip",
    "reports/suite-smoke/handoff.zip",
    "suite-ready/suite-manifest.json",
    "reports/suite-ready/suite-manifest.json",
    "suite-manifest.json",
    "suite-smoke/suite-manifest.json",
    "reports/suite-smoke/suite-manifest.json",
)
_REPORT_FILES.update({name: "legacy_suite" for name in _LEGACY_FILES})
_WINDOWS_DEVICE = re.compile(
    r"(?:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?\Z", re.IGNORECASE
)


class GitHubIntegrationError(ValueError):
    """Invalid user request or a sanitized integration-specific error."""

    def __init__(self, code):
        self.code = code
        messages = {
            "invalid_identifier": "Provide a positive numeric GitHub identifier.",
            "invalid_state": "Pull request state must be open, closed, or all.",
            "invalid_sha": "Provide a full 40-character commit SHA.",
            "invalid_ref": "Provide a bounded branch, tag, or full commit SHA.",
            "commit_changed": "The returned commit did not match the requested full SHA.",
            "invalid_report_name": "Select an exact supported report filename.",
            "repository_changed": "GitHub returned a different repository identity.",
            "malformed_response": "GitHub returned unexpected metadata.",
            "metadata_unavailable": "GitHub metadata could not be retrieved with the available authorization.",
            "cli_unavailable": "GitHub CLI is unavailable.",
            "time_limit": "GitHub metadata request exceeded its configured time limit.",
            "page_limit": "The bounded page limit was reached before collection completeness was confirmed.",
            "artifact_not_found": "The selected artifact was not observed in the chosen workflow run.",
            "artifact_expired": "The selected artifact is expired.",
            "artifact_limit": "The artifact exceeds the bounded import limits.",
            "artifact_mismatch": "Artifact metadata or archive digest differs from the observed run metadata.",
            "report_missing": "The artifact contains no supported FORGEDAN source or linked-assurance report.",
            "report_invalid": "The report form or integrity digest is invalid.",
            "report_mismatch": "The report revision or repository binding differs from the selected workflow run.",
            "archive_invalid": "The archive is malformed or contains unsupported members.",
        }
        if code not in messages:
            self.code = "metadata_unavailable"
        super().__init__(messages[self.code])


def _failure(code, **values):
    err = GitHubIntegrationError(code)
    return {
        "source": SOURCE,
        "observed_at": _utc_now(),
        "status": "unknown",
        "reason": str(err),
        "reason_code": err.code,
        **values,
    }


def _success(**values):
    return {
        "source": SOURCE,
        "observed_at": _utc_now(),
        "status": "known",
        "reason": None,
        "reason_code": None,
        **values,
    }


def _known_id(value):
    try:
        return _positive_id(value)
    except GitHubConnectionError:
        raise GitHubIntegrationError("invalid_identifier") from None


def _text(value, limit=255, required=True):
    if value is None and not required:
        return None
    if (
        not isinstance(value, str)
        or not value.strip()
        or len(value) > limit
        or any(category(c) in ("Cc", "Cs") for c in value)
    ):
        raise GitHubIntegrationError("malformed_response")
    return value


def _display(value):
    if not isinstance(value, str):
        return "Unnamed"
    return (
        "".join(c for c in value[:200] if category(c) not in ("Cc", "Cf", "Cs")).strip()
        or "Unnamed"
    )


def _boolean(value, required=False):
    if type(value) is bool:
        return value
    if value is None and not required:
        return None
    raise GitHubIntegrationError("malformed_response")


def _repo_slug(value):
    owner, name = _repository(value)
    return owner + "/" + name


def _repo_ref(row):
    if not isinstance(row, dict):
        raise GitHubIntegrationError("malformed_response")
    canonical = _repo_slug(row.get("full_name"))
    return {
        "id": _positive_id(row.get("id")),
        "full_name": canonical,
        "html_url": "https://github.com/" + canonical,
    }


def _repo_metadata(row):
    identity = _repo_ref(row)
    permission = row.get("permissions")
    if permission is None:
        permission = {}
    if not isinstance(permission, dict):
        raise GitHubIntegrationError("malformed_response")
    visibility = row.get("visibility")
    if visibility is not None and visibility not in ("public", "private", "internal"):
        raise GitHubIntegrationError("malformed_response")
    return {
        **identity,
        "default_branch": _text(row.get("default_branch")),
        "private": _boolean(row.get("private"), required=True),
        "fork": _boolean(row.get("fork")),
        "archived": _boolean(row.get("archived")),
        "disabled": _boolean(row.get("disabled")),
        "visibility": visibility,
        "permissions": {name: _boolean(permission.get(name)) for name in _PERMISSIONS},
    }


def _branch(row, canonical):
    if not isinstance(row, dict) or not isinstance(row.get("commit"), dict):
        raise GitHubIntegrationError("malformed_response")
    name = _text(row.get("name"))
    return {
        "name": name,
        "sha": _sha(row["commit"].get("sha")),
        "protected": _boolean(row.get("protected")),
        "html_url": f"https://github.com/{canonical}/tree/" + quote(name, safe="/"),
    }


def _pr_ref(row):
    if not isinstance(row, dict):
        raise GitHubIntegrationError("malformed_response")
    repository = row.get("repo")
    return {
        "ref": _text(row.get("ref")),
        "sha": _sha(row.get("sha")),
        "repository": _repo_ref(repository) if repository is not None else None,
    }


def _pull(row, repository):
    if not isinstance(row, dict):
        raise GitHubIntegrationError("malformed_response")
    number = _positive_id(row.get("number"))
    head, base = _pr_ref(row.get("head")), _pr_ref(row.get("base"))
    canonical = repository["full_name"]
    if (
        not base["repository"]
        or base["repository"]["id"] != repository["id"]
        or base["repository"]["full_name"].casefold() != canonical.casefold()
    ):
        raise GitHubIntegrationError("repository_changed")
    state = row.get("state")
    if state not in ("open", "closed"):
        raise GitHubIntegrationError("malformed_response")
    return {
        "number": number,
        "title": _display(row.get("title")),
        "state": state,
        "draft": _boolean(row.get("draft")),
        "merged": _boolean(row.get("merged")),
        "mergeable": _boolean(row.get("mergeable")),
        "mergeable_state": _text(row.get("mergeable_state"), 80, required=False),
        "head": head,
        "base": base,
        "fork": (
            None
            if head["repository"] is None
            else head["repository"]["id"] != repository["id"]
        ),
        "html_url": f"https://github.com/{canonical}/pull/{number}",
        **{
            key: _timestamp(row.get(key))
            for key in ("created_at", "updated_at", "closed_at", "merged_at")
        },
    }


def _run(row, repository, run_id):
    if not isinstance(row, dict) or _positive_id(row.get("id")) != run_id:
        raise GitHubIntegrationError("malformed_response")
    identity = _repo_ref(row.get("repository"))
    if (
        identity["id"] != repository["id"]
        or identity["full_name"].casefold() != repository["full_name"].casefold()
    ):
        raise GitHubIntegrationError("repository_changed")
    canonical = repository["full_name"]
    return {
        "id": run_id,
        "head_sha": _sha(row.get("head_sha")),
        "status": _text(row.get("status"), 80),
        "conclusion": _text(row.get("conclusion"), 80, required=False),
        "name": _display(row.get("name")),
        "event": _text(row.get("event"), 80, required=False),
        "html_url": f"https://github.com/{canonical}/actions/runs/{run_id}",
        "created_at": _timestamp(row.get("created_at")),
        "updated_at": _timestamp(row.get("updated_at")),
    }


def _artifact(row, repository, run):
    if not isinstance(row, dict):
        raise GitHubIntegrationError("malformed_response")
    identifier = _positive_id(row.get("id"))
    size = row.get("size_in_bytes")
    if type(size) is not int or size < 0:
        raise GitHubIntegrationError("malformed_response")
    linkage = row.get("workflow_run")
    if linkage is not None:
        if not isinstance(linkage, dict):
            raise GitHubIntegrationError("malformed_response")
        if (
            linkage.get("id") != run["id"]
            or linkage.get("repository_id", repository["id"]) != repository["id"]
            or _sha(linkage.get("head_sha", run["head_sha"])) != run["head_sha"]
        ):
            raise GitHubIntegrationError("artifact_mismatch")
    digest = row.get("digest")
    if digest is not None and (
        not isinstance(digest, str) or not _GITHUB_DIGEST.fullmatch(digest)
    ):
        # Unsupported or unavailable digest metadata never becomes verification.
        digest = None
    return {
        "id": identifier,
        "name": _display(row.get("name")),
        "size_in_bytes": size,
        "expired": _boolean(row.get("expired"), required=True),
        "digest": digest,
        "html_url": f"https://github.com/{repository['full_name']}/actions/runs/{run['id']}/artifacts/{identifier}",
        **{
            key: _timestamp(row.get(key))
            for key in ("created_at", "updated_at", "expires_at")
        },
    }


def _bounded_binary_runner(argv, timeout, maximum):
    """Read a binary subprocess response with a hard in-memory byte ceiling."""
    env = os.environ.copy()
    env.update(
        GH_PROMPT_DISABLED="1",
        GH_NO_UPDATE_NOTIFIER="1",
        GH_NO_EXTENSION_UPDATE_NOTIFIER="1",
        GH_PAGER="cat",
        NO_COLOR="1",
        CLICOLOR="0",
    )
    deadline = time.monotonic() + timeout
    try:
        with subprocess.Popen(
            argv,
            shell=False,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            env=env,
        ) as proc:
            result = bytearray()
            failure = []

            def read():
                try:
                    while len(result) <= maximum:
                        chunk = proc.stdout.read(min(65536, maximum - len(result) + 1))
                        if not chunk:
                            return
                        result.extend(chunk)
                    failure.append("artifact_limit")
                except OSError:
                    failure.append("metadata_unavailable")

            reader = threading.Thread(target=read, daemon=True)
            reader.start()
            reader.join(max(0, deadline - time.monotonic()))
            if reader.is_alive() or failure:
                proc.kill()
                reader.join()
                proc.wait()
                raise GitHubIntegrationError(failure[0] if failure else "time_limit")
            try:
                proc.wait(timeout=max(0.05, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
                raise GitHubIntegrationError("time_limit") from None
            if proc.returncode:
                raise GitHubIntegrationError("metadata_unavailable")
            return bytes(result)
    except OSError:
        raise GitHubIntegrationError("cli_unavailable") from None


def _strict_json(data):
    def object_pairs(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError()
            result[key] = value
        return result

    def invalid_constant(_):
        raise ValueError()

    try:
        return json.loads(
            data.decode("utf-8-sig"),
            object_pairs_hook=object_pairs,
            parse_constant=invalid_constant,
        )
    except (ValueError, UnicodeError, RecursionError, OverflowError):
        raise GitHubIntegrationError("report_invalid") from None


def _portable_name(name):
    """Constrain declared legacy paths before the old verifier writes a temp copy."""
    return (
        isinstance(name, str)
        and 0 < len(name) <= 240
        and all(
            re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", part)
            and part not in (".", "..")
            and not part.endswith(".")
            and not _WINDOWS_DEVICE.fullmatch(part)
            for part in name.split("/")
        )
    )


def _legacy_members(archive):
    files, seen, expanded = {}, set(), 0
    parts = archive.infolist()
    if len(parts) > MAX_ZIP_MEMBERS:
        raise GitHubIntegrationError("artifact_limit")
    for part in parts:
        name = part.filename.rstrip("/")
        mode = stat.S_IFMT(part.external_attr >> 16)
        if (
            not _portable_name(name)
            or part.orig_filename != part.filename
            or name.casefold() in seen
            or part.flag_bits & 1
            or mode not in (0, stat.S_IFREG, stat.S_IFDIR)
            or part.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
        ):
            raise GitHubIntegrationError("archive_invalid")
        seen.add(name.casefold())
        expanded += part.file_size
        if (
            expanded > MAX_ZIP_EXPANDED_BYTES
            or part.file_size > MAX_ZIP_EXPANDED_BYTES
            or (
                part.file_size > 65536
                and part.file_size > max(1, part.compress_size) * MAX_ZIP_RATIO
            )
        ):
            raise GitHubIntegrationError("artifact_limit")
        if not part.is_dir():
            if mode == stat.S_IFDIR:
                raise GitHubIntegrationError("archive_invalid")
            files[name] = part
    file_names = {name.casefold() for name in files}
    if any(
        "/".join(name.split("/")[:i]).casefold() in file_names
        for name in files
        for i in range(1, len(name.split("/")))
    ):
        raise GitHubIntegrationError("archive_invalid")
    return files


def _legacy_manifest(archive, files, manifest_name, archive_sha):
    """Hash declared members and validate the manifest without external file reads."""
    if manifest_name not in files:
        raise GitHubIntegrationError("report_missing")
    info = files[manifest_name]
    if info.file_size > MAX_REPORT_BYTES:
        raise GitHubIntegrationError("artifact_limit")
    manifest_bytes = archive.read(info)
    manifest = _strict_json(manifest_bytes)
    if (
        not isinstance(manifest, dict)
        or manifest.get("schema_version") != "suite-artifact-manifest.v1"
        or not isinstance(manifest.get("artifacts"), list)
        or type(manifest.get("artifact_count")) is not int
        or not 1 <= manifest["artifact_count"] <= MAX_ZIP_MEMBERS
        or manifest["artifact_count"] != len(manifest["artifacts"])
    ):
        raise GitHubIntegrationError("report_invalid")
    prefix = manifest_name.rpartition("/")[0]
    prefix = prefix + "/" if prefix else ""
    checked = valid = 0
    paths = set()
    for entry in manifest["artifacts"]:
        if (
            not isinstance(entry, dict)
            or not _portable_name(entry.get("path"))
            or type(entry.get("size_bytes")) is not int
            or not 0 <= entry["size_bytes"] <= MAX_ZIP_EXPANDED_BYTES
            or not isinstance(entry.get("sha256"), str)
            or not _DIGEST.fullmatch(entry["sha256"])
        ):
            raise GitHubIntegrationError("report_invalid")
        relative = entry["path"]
        if relative.casefold() in paths or prefix + relative == manifest_name:
            raise GitHubIntegrationError("report_invalid")
        paths.add(relative.casefold())
        checked += 1
        member = files.get(prefix + relative)
        if member is None or member.file_size != entry["size_bytes"]:
            continue
        digest = hashlib.sha256()
        length = 0
        with archive.open(member) as stream:
            for chunk in iter(lambda: stream.read(65536), b""):
                length += len(chunk)
                digest.update(chunk)
        if length == entry["size_bytes"] and hmac.compare_digest(
            digest.hexdigest(), entry["sha256"]
        ):
            valid += 1
    # The manifest validator checks against installed, fixed schemas. It does
    # not follow any embedded local paths for a suite manifest.
    try:
        from ..suite import _validate_manifest_payload_for_archive

        schema_valid = bool(
            _validate_manifest_payload_for_archive(manifest, "suite-manifest")["valid"]
        )
        schema_count = 1
    except Exception:
        schema_valid = False
        schema_count = 0
    return {
        "schema_version": "forgedan-legacy-suite-summary.v1",
        "valid": checked == valid and schema_valid,
        "archive_sha256": archive_sha,
        "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
        "manifest_schema": "suite-manifest",
        "artifact_count": checked,
        "valid_artifact_count": valid,
        "schema_validation_count": schema_count,
        "valid_schema_count": int(schema_valid),
        "error_count": checked - valid + int(not schema_valid),
        "cross_artifact_consistency": None,
        "verification_scope": "manifest_hashes",
    }


def _legacy_archive(data):
    """Validate a nested legacy handoff with a bounded portable-member preflight."""
    if len(data) > MAX_ARTIFACT_BYTES:
        raise GitHubIntegrationError("artifact_limit")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        files = _legacy_members(archive)
        summary = _legacy_manifest(
            archive, files, "suite-manifest.json", hashlib.sha256(data).hexdigest()
        )
        # The historical verifier's QA receipt semantics can resolve path
        # references outside the archive. Avoid that path entirely for such
        # archives; member hashes and the manifest schema remain verified.
        has_qa = any(
            name.rsplit("/", 1)[-1].casefold() == "suite-qa-receipt.json"
            for name in files
        )
        if not summary["valid"] or has_qa:
            return {
                **summary,
                "report_sha256": _report_digest(summary, ascii_only=True),
            }
        # Reject ambiguous JSON before invoking the legacy parser. Report
        # content is never returned, rendered or executed.
        for name, part in files.items():
            if name.endswith(".json"):
                if part.file_size > MAX_REPORT_BYTES:
                    raise GitHubIntegrationError("artifact_limit")
                _strict_json(archive.read(part))
    # The old verifier copies only the manifest-declared files to its private
    # temporary directory. All names and declarations above are constrained
    # to portable relative names, with no symlinks or duplicate identities.
    # The only semantics that resolve external file references (QA) are absent.
    try:
        from ..suite import verify_suite_archive

        with tempfile.TemporaryDirectory(prefix="forgedan-ci-import-") as directory:
            path = Path(directory) / "handoff.zip"
            path.write_bytes(data)
            verification = verify_suite_archive(path)
    except Exception:
        summary.update(valid=False, error_count=summary["error_count"] + 1)
    else:
        checks = verification.get("checked_artifacts", [])
        validations = verification.get("schema_validations", [])
        consistency = verification.get("cross_artifact_consistency", {})
        summary.update(
            valid=verification.get("valid") is True,
            artifact_count=len(checks),
            valid_artifact_count=sum(c.get("valid") is True for c in checks),
            schema_validation_count=len(validations),
            valid_schema_count=sum(c.get("valid") is True for c in validations),
            error_count=int(verification.get("error_count", 0)),
            cross_artifact_consistency={
                "valid": consistency.get("valid") is True,
                "error_count": int(consistency.get("error_count", 0)),
            },
            verification_scope="suite_archive",
        )
    return {**summary, "report_sha256": _report_digest(summary, ascii_only=True)}


def _archive_report(data, report_name=None):
    """Select exactly one allowed report in a bounded ZIP, with linked priority."""
    if not isinstance(data, bytes) or len(data) > MAX_ARTIFACT_BYTES:
        raise GitHubIntegrationError("artifact_limit")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            parts = archive.infolist()
            if len(parts) > MAX_ZIP_MEMBERS:
                raise GitHubIntegrationError("artifact_limit")
            expanded = 0
            names, candidates, by_name, files = set(), {}, {}, {}
            for part in parts:
                name = part.filename
                stripped = name.rstrip("/")
                if (
                    not stripped
                    or part.orig_filename != name
                    or len(name) > 300
                    or "\\" in name
                    or ":" in name
                    or name.startswith("/")
                    or any(p in ("", ".", "..") for p in stripped.split("/"))
                    or any(category(c) in ("Cc", "Cs") for c in name)
                    or stripped.casefold() in names
                    or part.flag_bits & 1
                ):
                    raise GitHubIntegrationError("archive_invalid")
                names.add(stripped.casefold())
                mode = stat.S_IFMT(part.external_attr >> 16)
                if mode not in (0, stat.S_IFREG, stat.S_IFDIR) or (
                    part.is_dir() and mode == stat.S_IFREG
                ):
                    raise GitHubIntegrationError("archive_invalid")
                if part.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
                    raise GitHubIntegrationError("archive_invalid")
                expanded += part.file_size
                if (
                    expanded > MAX_ZIP_EXPANDED_BYTES
                    or part.file_size > MAX_ZIP_EXPANDED_BYTES
                    or (
                        part.file_size > 65536
                        and part.file_size > max(1, part.compress_size) * MAX_ZIP_RATIO
                    )
                ):
                    raise GitHubIntegrationError("artifact_limit")
                if name in _REPORT_FILES and not part.is_dir():
                    candidates.setdefault(_REPORT_FILES[name], []).append(part)
                    by_name[name] = part
                if not part.is_dir():
                    files[name] = part
            available = sorted(by_name)
            preferred = next(
                (
                    kind
                    for kind in (
                        "linked_assurance",
                        "github_commit_comparison",
                        "source_audit",
                    )
                    if candidates.get(kind)
                ),
                None,
            )
            kind = _REPORT_FILES[report_name] if report_name is not None else preferred
            if report_name is not None:
                selection = [by_name[report_name]] if report_name in by_name else []
            elif preferred is not None:
                selection = candidates.get(preferred, [])
            else:
                legacy = next((name for name in _LEGACY_FILES if name in by_name), None)
                kind = "legacy_suite" if legacy else None
                selection = [by_name[legacy]] if legacy else []
            if not selection:
                err = GitHubIntegrationError("report_missing")
                err.available_reports = available
                raise err
            if len(selection) != 1:
                raise GitHubIntegrationError("archive_invalid")

            def read_report(part):
                if part.file_size > MAX_REPORT_BYTES:
                    raise GitHubIntegrationError("artifact_limit")
                with archive.open(part) as stream:
                    body = stream.read(MAX_REPORT_BYTES + 1)
                if len(body) != part.file_size or len(body) > MAX_REPORT_BYTES:
                    raise GitHubIntegrationError("archive_invalid")
                return _strict_json(body)

            companion = None
            if kind in ("quality", "gate"):
                linked = candidates.get(preferred, [])
                if len(linked) != 1:
                    err = GitHubIntegrationError(
                        "report_missing" if not linked else "archive_invalid"
                    )
                    err.available_reports = available
                    raise err
                companion = (preferred, read_report(linked[0]))
            part = selection[0]
            if kind == "legacy_suite":
                if part.filename.endswith(".zip"):
                    if part.file_size > MAX_ARTIFACT_BYTES:
                        raise GitHubIntegrationError("artifact_limit")
                    report = _legacy_archive(archive.read(part))
                else:
                    summary = _legacy_manifest(
                        archive, files, part.filename, hashlib.sha256(data).hexdigest()
                    )
                    report = {
                        **summary,
                        "report_sha256": _report_digest(summary, ascii_only=True),
                    }
            else:
                report = read_report(part)
            return kind, part.filename, report, available, companion
    except (
        zipfile.BadZipFile,
        RuntimeError,
        OSError,
        EOFError,
        ValueError,
        NotImplementedError,
        zlib.error,
        OverflowError,
        UnicodeError,
    ) as exc:
        if isinstance(exc, GitHubIntegrationError):
            raise
        raise GitHubIntegrationError("archive_invalid") from None


def _report_digest(value, *, ascii_only):
    try:
        data = json.dumps(
            value,
            sort_keys=True,
            ensure_ascii=ascii_only,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("ascii" if ascii_only else "utf-8")
        if len(data) > MAX_REPORT_BYTES:
            raise ValueError()
        return hashlib.sha256(data).hexdigest()
    except (ValueError, TypeError, UnicodeError, RecursionError, OverflowError):
        raise GitHubIntegrationError("report_invalid") from None


def _verify_digest(report, *, ascii_only):
    if not isinstance(report, dict):
        raise GitHubIntegrationError("report_invalid")
    claimed = report.get("report_sha256")
    if not isinstance(claimed, str) or not _DIGEST.fullmatch(claimed):
        raise GitHubIntegrationError("report_invalid")
    body = {key: value for key, value in report.items() if key != "report_sha256"}
    if not hmac.compare_digest(_report_digest(body, ascii_only=ascii_only), claimed):
        raise GitHubIntegrationError("report_invalid")
    return claimed


def _source_report(report, sha):
    keys = {
        "schema_version",
        "mode",
        "base_commit",
        "revision",
        "inventory",
        "rules",
        "manifest_sha256",
        "report_sha256",
        "limitations",
    }
    if (
        not isinstance(report, dict)
        or set(report) != keys
        or type(report["schema_version"]) is not int
        or report["schema_version"] != 1
        or report.get("mode") != "commit"
    ):
        raise GitHubIntegrationError("report_invalid")
    if report["revision"] != sha or report["base_commit"] != sha:
        raise GitHubIntegrationError("report_mismatch")
    _verify_digest(report, ascii_only=False)
    inventory, rules = report["inventory"], report["rules"]
    if (
        not isinstance(inventory, dict)
        or set(inventory)
        - {
            "entries",
            "complete",
            "counts",
            "inspected_bytes",
            "scope",
            "limits",
            "working_tree_vs_index",
            "index_vs_head",
            "untracked_source_count",
        }
        or not isinstance(inventory.get("entries"), list)
        or len(inventory["entries"]) > 10000
        or type(inventory.get("complete")) is not bool
        or not isinstance(inventory.get("counts"), dict)
        or not isinstance(rules, list)
        or len(rules) > 100
    ):
        raise GitHubIntegrationError("report_invalid")
    if (
        not isinstance(report["manifest_sha256"], str)
        or not _DIGEST.fullmatch(report["manifest_sha256"])
        or not hmac.compare_digest(
            _report_digest(inventory, ascii_only=False), report["manifest_sha256"]
        )
    ):
        raise GitHubIntegrationError("report_invalid")
    entries = {}
    for row in inventory["entries"]:
        if (
            not isinstance(row, dict)
            or set(row)
            - {
                "path",
                "origin",
                "category",
                "context",
                "status",
                "size_bytes",
                "sha256",
                "reason",
                "git_mode",
                "git_object_id",
                "index_bytes_match",
            }
            or row.get("origin") != "commit"
            or row.get("status") not in ("observed", "unknown", "excluded")
        ):
            raise GitHubIntegrationError("report_invalid")
        path = row.get("path")
        if (
            not isinstance(path, str)
            or not path
            or len(path) > 1024
            or path in entries
            or any(category(c) in ("Cc", "Cs") for c in path)
        ):
            raise GitHubIntegrationError("report_invalid")
        digest = row.get("sha256")
        if digest is not None and (
            not isinstance(digest, str) or not _DIGEST.fullmatch(digest)
        ):
            raise GitHubIntegrationError("report_invalid")
        entries[path] = digest
    identifiers = set()
    for rule in rules:
        if not isinstance(rule, dict) or set(rule) - {
            "id",
            "status",
            "summary",
            "coverage_complete",
            "evidence_count",
            "evidence",
            "evidence_truncated",
            "contexts",
            "application_status",
        }:
            raise GitHubIntegrationError("report_invalid")
        identifier = rule.get("id")
        evidence = rule.get("evidence")
        if (
            not isinstance(identifier, str)
            or not identifier
            or len(identifier) > 160
            or identifier in identifiers
            or rule.get("status") not in ("observed", "unknown", "not_present")
            or not isinstance(rule.get("summary"), str)
            or not isinstance(evidence, list)
            or len(evidence) > 1000
        ):
            raise GitHubIntegrationError("report_invalid")
        identifiers.add(identifier)
        for item in evidence:
            if not isinstance(item, dict) or set(item) - {
                "path",
                "line",
                "sha256",
                "observation",
                "context",
            }:
                raise GitHubIntegrationError("report_invalid")
            path, line, digest = item.get("path"), item.get("line"), item.get("sha256")
            if (
                not isinstance(path, str)
                or path not in entries
                or type(line) is not int
                or line < 1
                or not isinstance(digest, str)
                or not _DIGEST.fullmatch(digest)
                or entries[path] != digest
                or not isinstance(item.get("observation"), str)
            ):
                raise GitHubIntegrationError("report_invalid")
    if not isinstance(report["limitations"], list) or any(
        not isinstance(x, str) or len(x) > 2000 for x in report["limitations"]
    ):
        raise GitHubIntegrationError("report_invalid")
    return report["report_sha256"]


def _validated_report(kind, report, repository, sha):
    if kind == "source_audit":
        return _source_report(report, sha)
    if kind == "legacy_suite":
        if (
            not isinstance(report, dict)
            or report.get("schema_version") != "forgedan-legacy-suite-summary.v1"
            or report.get("valid") is not True
            or report.get("verification_scope")
            not in ("suite_archive", "manifest_hashes")
        ):
            raise GitHubIntegrationError("report_invalid")
        return _verify_digest(report, ascii_only=True)
    if kind == "github_commit_comparison":
        if (
            not isinstance(report, dict)
            or set(report)
            != {
                "schema_version",
                "kind",
                "repo",
                "base_sha",
                "head_sha",
                "status",
                "revisions",
                "file_changes",
                "rule_changes",
                "coverage",
                "limitations",
                "report_sha256",
            }
            or type(report.get("schema_version")) is not int
            or report["schema_version"] != 1
            or report.get("kind") != kind
            or report.get("status") not in ("observed", "unknown")
            or not isinstance(report.get("revisions"), dict)
            or set(report["revisions"]) != {"base", "head"}
            or not isinstance(report.get("file_changes"), list)
            or len(report["file_changes"]) > 10000
            or not isinstance(report.get("rule_changes"), list)
            or len(report["rule_changes"]) > 100
            or not isinstance(report.get("coverage"), dict)
        ):
            raise GitHubIntegrationError("report_invalid")
        if (
            not isinstance(report.get("repo"), str)
            or report["repo"].casefold() != repository["full_name"].casefold()
            or report.get("head_sha") != sha
        ):
            raise GitHubIntegrationError("report_mismatch")
        try:
            base = _sha(report["base_sha"])
            if (
                not isinstance(report["revisions"]["base"], dict)
                or not isinstance(report["revisions"]["head"], dict)
                or report["revisions"]["base"].get("sha") != base
                or report["revisions"]["head"].get("sha") != sha
            ):
                raise GitHubIntegrationError("report_mismatch")
        except GitHubConnectionError:
            raise GitHubIntegrationError("report_invalid") from None
        return _verify_digest(report, ascii_only=False)
    if kind == "quality":
        if (
            not isinstance(report, dict)
            or set(report)
            != {
                "schema_version",
                "corpus_id",
                "corpus_sha256",
                "engine_version",
                "policy_digest",
                "implementation_sha256",
                "evaluator_sha256",
                "overall",
                "by_language",
                "by_kind",
                "cases",
                "limitations",
                "report_sha256",
            }
            or type(report.get("schema_version")) is not int
            or report["schema_version"] != 1
            or not isinstance(report.get("cases"), list)
            or not 1 <= len(report["cases"]) <= 500
            or any(
                not isinstance(report.get(key), dict)
                for key in ("overall", "by_language", "by_kind")
            )
            or any(
                not isinstance(report.get(key), str)
                or not _DIGEST.fullmatch(report[key])
                for key in (
                    "corpus_sha256",
                    "policy_digest",
                    "implementation_sha256",
                    "evaluator_sha256",
                )
            )
        ):
            raise GitHubIntegrationError("report_invalid")
        for row in report["cases"]:
            if (
                not isinstance(row, dict)
                or set(row)
                != {
                    "id",
                    "language",
                    "expected_kinds",
                    "observed_kinds",
                    "status",
                    "decision",
                    "exact_kind_match",
                    "released_literal_leaks",
                }
                or row.get("status") not in ("pass", "fail", "unknown")
                or row.get("decision") not in ("allow", "redact", "block", "hold")
            ):
                raise GitHubIntegrationError("report_invalid")
        return _verify_digest(report, ascii_only=True)
    if kind == "gate":
        if (
            not isinstance(report, dict)
            or set(report)
            != {
                "verdict",
                "passed",
                "total",
                "matched",
                "failed",
                "unknown",
                "unknown_is_failure",
                "cases",
                "profile",
                "policy_digest",
                "scope",
            }
            or report.get("verdict") not in ("pass", "fail")
            or type(report.get("passed")) is not bool
            or report["passed"] != (report["verdict"] == "pass")
            or not isinstance(report.get("cases"), list)
            or not 1 <= len(report["cases"]) <= 100
            or report.get("total") != len(report["cases"])
            or not isinstance(report.get("policy_digest"), str)
            or not _DIGEST.fullmatch(report["policy_digest"])
        ):
            raise GitHubIntegrationError("report_invalid")
        matched = failed = unknown = 0
        for row in report["cases"]:
            if (
                not isinstance(row, dict)
                or set(row)
                - {
                    "id",
                    "kind",
                    "expected",
                    "actual",
                    "passed",
                    "matched",
                    "reason",
                    "counts",
                    "decision",
                    "expected_decision",
                    "axes",
                }
                or row.get("kind") not in ("content", "task")
                or row.get("actual") not in ("pass", "fail", "unknown")
                or row.get("expected") not in ("pass", "fail", "unknown")
                or type(row.get("passed")) is not bool
                or type(row.get("matched")) is not bool
            ):
                raise GitHubIntegrationError("report_invalid")
            matched += int(row["matched"])
            failed += int(not row["passed"])
            unknown += int(row["actual"] == "unknown")
        if (
            report.get("matched") != matched
            or report.get("failed") != failed
            or report.get("unknown") != unknown
            or report["passed"] != (failed == 0)
        ):
            raise GitHubIntegrationError("report_invalid")
        return _report_digest(report, ascii_only=True)
    if (
        not isinstance(report, dict)
        or set(report)
        != {
            "schema_version",
            "source",
            "github",
            "binding",
            "limitations",
            "report_sha256",
        }
        or report.get("schema_version") != "1.0"
    ):
        raise GitHubIntegrationError("report_invalid")
    digest = _verify_digest(report, ascii_only=True)
    _source_report(report["source"], sha)
    github, binding = report["github"], report["binding"]
    canonical = repository["full_name"]
    if not isinstance(github, dict) or not isinstance(binding, dict):
        raise GitHubIntegrationError("report_invalid")
    remote, commit = github.get("repository"), github.get("commit")
    if (
        not isinstance(remote, dict)
        or not isinstance(commit, dict)
        or remote.get("id") != repository["id"]
        or remote.get("full_name", "").casefold() != canonical.casefold()
        or commit.get("sha") != sha
        or binding.get("status") != "matched"
        or binding.get("local_revision") != sha
        or binding.get("remote_sha") != sha
        or not isinstance(binding.get("repository"), str)
        or not isinstance(binding.get("local_repository"), str)
        or binding["repository"].casefold() != canonical.casefold()
        or binding["local_repository"].casefold() != canonical.casefold()
    ):
        raise GitHubIntegrationError("report_mismatch")
    try:
        if github.get("observations") != github_observations(github):
            raise GitHubConnectionError("invalid_snapshot")
    except GitHubConnectionError:
        raise GitHubIntegrationError("report_invalid") from None
    return digest


def _unwrap_comparison(kind, report, repository, sha):
    """Return only a validated comparison report from a known CLI wrapper."""
    if (
        kind != "github_commit_comparison"
        or not isinstance(report, dict)
        or "report" not in report
    ):
        return report
    if set(report) != {"pull_request", "report", "review_id"} or not isinstance(
        report["report"], dict
    ):
        raise GitHubIntegrationError("report_invalid")
    pull, raw, review_id = report["pull_request"], report["report"], report["review_id"]
    if (
        not isinstance(review_id, str)
        or not re.fullmatch(
            r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", review_id
        )
        or not isinstance(pull, dict)
        or set(pull)
        != {
            "number",
            "title",
            "state",
            "draft",
            "merged",
            "mergeable",
            "mergeable_state",
            "head",
            "base",
            "fork",
            "html_url",
            "created_at",
            "updated_at",
            "closed_at",
            "merged_at",
        }
        or type(pull.get("number")) is not int
        or pull["number"] < 1
        or not isinstance(pull["head"], dict)
        or not isinstance(pull["base"], dict)
    ):
        raise GitHubIntegrationError("report_invalid")
    base_identity = pull["base"].get("repository")
    if (
        not isinstance(base_identity, dict)
        or base_identity.get("id") != repository["id"]
        or not isinstance(base_identity.get("full_name"), str)
        or base_identity["full_name"].casefold() != repository["full_name"].casefold()
        or pull["base"].get("sha") != raw.get("base_sha")
        or pull["head"].get("sha") != raw.get("head_sha")
        or pull["head"].get("sha") != sha
    ):
        raise GitHubIntegrationError("report_mismatch")
    return raw


class GitHubIntegration:
    """Authenticated metadata discovery and explicit read-only artifact import."""

    def __init__(
        self,
        runner=None,
        binary_runner=None,
        max_pages=3,
        page_size=50,
        timeout=20,
        total_timeout=60,
    ):
        self.connection = GitHubConnection(
            runner, max_pages, page_size, timeout, total_timeout
        )
        self.binary_runner = binary_runner or _bounded_binary_runner
        self.max_pages = max_pages
        self.page_size = page_size
        self.timeout = timeout
        self.total_timeout = total_timeout

    def _deadline(self):
        return time.monotonic() + self.total_timeout

    def _get(self, endpoint, deadline):
        try:
            return self.connection._get(endpoint, deadline)
        except GitHubConnectionError as exc:
            raise GitHubIntegrationError(exc.code) from None

    def _repository(self, repo, deadline):
        requested = _repo_slug(repo)
        row = _repo_metadata(self._get("repos/" + requested, deadline))
        if row["full_name"].casefold() != requested.casefold():
            raise GitHubIntegrationError("repository_changed")
        return row

    def _identity(self, deadline):
        try:
            row = self._get("user", deadline)
        except GitHubIntegrationError:
            # Installation access tokens do not have an authenticated user
            # endpoint. The installation repository listing proves the access
            # mode, but does not expose an installation ID or account identity.
            try:
                response = self._get(
                    "installation/repositories?per_page=1&page=1", deadline
                )
                if (
                    not isinstance(response, dict)
                    or type(response.get("total_count")) is not int
                    or response["total_count"] < 0
                    or not isinstance(response.get("repositories"), list)
                ):
                    raise GitHubIntegrationError("malformed_response")
                return _success(
                    mode="installation",
                    account=None,
                    installation={
                        "id": None,
                        "scope": "repositories accessible to the installation token",
                    },
                )
            except GitHubIntegrationError as exc:
                return _failure(
                    exc.code, mode="unknown", account=None, installation=None
                )
        try:
            if (
                not isinstance(row, dict)
                or not isinstance(row.get("login"), str)
                or not _LOGIN.fullmatch(row["login"])
            ):
                raise GitHubIntegrationError("malformed_response")
            account = {
                "id": _positive_id(row.get("id")),
                "login": row["login"],
                "type": _text(row.get("type"), 80),
                "html_url": "https://github.com/" + quote(row["login"], safe=""),
            }
            return _success(mode="user", account=account, installation=None)
        except (GitHubConnectionError, GitHubIntegrationError):
            return _failure(
                "malformed_response", mode="unknown", account=None, installation=None
            )

    def identity(self):
        return self._identity(self._deadline())

    def _collection(
        self, path, filters, key, parser, unique, deadline, counted=False, context=None
    ):
        context = context or {}
        rows, seen, total = [], set(), None
        for page in range(1, self.max_pages + 1):
            endpoint = (
                path
                + "?"
                + urlencode({**filters, "per_page": self.page_size, "page": page})
            )
            try:
                response = self._get(endpoint, deadline)
                if counted:
                    if not isinstance(response, dict):
                        raise GitHubIntegrationError("malformed_response")
                    count, batch = response.get("total_count"), response.get(key)
                    if (
                        type(count) is not int
                        or count < 0
                        or (total is not None and count != total)
                    ):
                        raise GitHubIntegrationError("malformed_response")
                    total = count
                else:
                    batch = response
                if not isinstance(batch, list) or len(batch) > self.page_size:
                    raise GitHubIntegrationError("malformed_response")
                for entry in batch:
                    row = parser(entry)
                    identifier = unique(row)
                    if identifier in seen:
                        raise GitHubIntegrationError("malformed_response")
                    seen.add(identifier)
                    rows.append(row)
                if counted and len(rows) > total:
                    raise GitHubIntegrationError("malformed_response")
                if (counted and len(rows) == total) or (
                    not counted and len(batch) < self.page_size
                ):
                    return _success(
                        complete=True, total_count=len(rows), **context, **{key: rows}
                    )
                if counted and len(batch) < self.page_size:
                    raise GitHubIntegrationError("malformed_response")
            except (GitHubConnectionError, GitHubIntegrationError) as exc:
                return _failure(
                    exc.code,
                    complete=False,
                    total_count=total,
                    **context,
                    **{key: rows},
                )
        return _failure(
            "page_limit", complete=False, total_count=total, **context, **{key: rows}
        )

    def repositories(self):
        deadline = self._deadline()
        identity = self._identity(deadline)
        if identity["status"] != "known":
            return _failure(
                identity["reason_code"],
                complete=False,
                total_count=None,
                identity=identity,
                repositories=[],
            )
        installation = identity["mode"] == "installation"
        path = "installation/repositories" if installation else "user/repos"
        filters = (
            {}
            if installation
            else {
                "affiliation": "owner,collaborator,organization_member",
                "visibility": "all",
                "sort": "full_name",
                "direction": "asc",
            }
        )
        return self._collection(
            path,
            filters,
            "repositories",
            _repo_metadata,
            lambda r: r["id"],
            deadline,
            counted=installation,
            context={"identity": identity},
        )

    def repository(self, repo):
        _repo_slug(repo)
        try:
            return _success(repository=self._repository(repo, self._deadline()))
        except (GitHubConnectionError, GitHubIntegrationError) as exc:
            return _failure(exc.code, repository=None)

    def resolve_ref(self, repo, ref=None):
        """Read one immutable commit selected from an authorized repository."""
        _repo_slug(repo)
        requested = _reference(ref) if ref is not None else None
        deadline = self._deadline()
        repository, resolved = None, requested
        try:
            repository = self._repository(repo, deadline)
            resolved = requested or _reference(repository["default_branch"])
            rows = self._get(
                f"repos/{repository['full_name']}/commits?"
                + urlencode({"sha": resolved, "per_page": 1}),
                deadline,
            )
            if (
                not isinstance(rows, list)
                or len(rows) != 1
                or not isinstance(rows[0], dict)
            ):
                raise GitHubIntegrationError("malformed_response")
            sha = _sha(rows[0].get("sha"))
            if re.fullmatch(r"[0-9a-f]{40}", resolved) and sha != resolved:
                raise GitHubIntegrationError("commit_changed")
        except (GitHubConnectionError, GitHubIntegrationError) as exc:
            return _failure(exc.code, repository=repository, ref=resolved, sha=None)
        return _success(repository=repository, ref=resolved, sha=sha)

    def branches(self, repo):
        _repo_slug(repo)
        deadline = self._deadline()
        try:
            repository = self._repository(repo, deadline)
        except (GitHubConnectionError, GitHubIntegrationError) as exc:
            return _failure(
                exc.code, repository=None, branches=[], complete=False, total_count=None
            )
        canonical = repository["full_name"]
        return self._collection(
            f"repos/{canonical}/branches",
            {},
            "branches",
            lambda r: _branch(r, canonical),
            lambda r: r["name"],
            deadline,
            context={"repository": repository},
        )

    def pull_requests(self, repo, state="open"):
        _repo_slug(repo)
        if state not in ("open", "closed", "all"):
            raise GitHubIntegrationError("invalid_state")
        deadline = self._deadline()
        try:
            repository = self._repository(repo, deadline)
        except (GitHubConnectionError, GitHubIntegrationError) as exc:
            return _failure(
                exc.code,
                repository=None,
                pull_requests=[],
                complete=False,
                total_count=None,
            )
        return self._collection(
            f"repos/{repository['full_name']}/pulls",
            {"state": state, "sort": "updated", "direction": "desc"},
            "pull_requests",
            lambda r: _pull(r, repository),
            lambda r: r["number"],
            deadline,
            context={"repository": repository},
        )

    def pull_request(self, repo, number):
        _repo_slug(repo)
        number = _known_id(number)
        deadline = self._deadline()
        repository = None
        try:
            repository = self._repository(repo, deadline)
            row = _pull(
                self._get(f"repos/{repository['full_name']}/pulls/{number}", deadline),
                repository,
            )
            if row["number"] != number:
                raise GitHubIntegrationError("malformed_response")
            return _success(repository=repository, pull_request=row)
        except (GitHubConnectionError, GitHubIntegrationError) as exc:
            return _failure(exc.code, repository=repository, pull_request=None)

    def _artifacts(self, repo, run_id, deadline):
        repository, run = None, None
        try:
            repository = self._repository(repo, deadline)
            run = _run(
                self._get(
                    f"repos/{repository['full_name']}/actions/runs/{run_id}", deadline
                ),
                repository,
                run_id,
            )
        except (GitHubConnectionError, GitHubIntegrationError) as exc:
            return _failure(
                exc.code,
                repository=repository,
                run=run,
                artifacts=[],
                complete=False,
                total_count=None,
            )
        return self._collection(
            f"repos/{repository['full_name']}/actions/runs/{run_id}/artifacts",
            {},
            "artifacts",
            lambda r: _artifact(r, repository, run),
            lambda r: r["id"],
            deadline,
            counted=True,
            context={"repository": repository, "run": run},
        )

    def artifacts(self, repo, run_id):
        _repo_slug(repo)
        return self._artifacts(repo, _known_id(run_id), self._deadline())

    def workflow_run(self, repo, run_id, attempt=None):
        """Read exact workflow run metadata, including its execution attempt."""
        run_id = _known_id(run_id)
        if attempt is not None:
            attempt = _known_id(attempt)
        deadline = self._deadline()
        repository = None
        try:
            repository = self._repository(repo, deadline)
            path = f"repos/{repository['full_name']}/actions/runs/{run_id}"
            if attempt is not None:
                path += f"/attempts/{attempt}"
            raw = self._get(path, deadline)
            run = _run(raw, repository, run_id)
            actual_attempt = _positive_id(raw.get("run_attempt"))
            if attempt is not None and attempt != actual_attempt:
                raise GitHubIntegrationError("malformed_response")
            run["attempt"] = actual_attempt
        except (GitHubConnectionError, GitHubIntegrationError) as exc:
            return _failure(exc.code, repository=repository, run=None)
        return _success(repository=repository, run=run)

    def _download(self, canonical, artifact_id, deadline):
        if not self.connection.executable:
            raise GitHubIntegrationError("cli_unavailable")
        remaining = deadline - time.monotonic()
        if remaining < 0.05:
            raise GitHubIntegrationError("time_limit")
        argv = [
            self.connection.executable,
            "api",
            "--hostname",
            SOURCE,
            "--method",
            "GET",
            "--header",
            "Accept: application/vnd.github+json",
            "--header",
            f"X-GitHub-Api-Version: {API_VERSION}",
            "--allow-escape-sequences",
            f"repos/{canonical}/actions/artifacts/{artifact_id}/zip",
        ]
        try:
            data = self.binary_runner(
                argv, min(self.timeout, remaining), MAX_ARTIFACT_BYTES
            )
        except GitHubIntegrationError:
            raise
        except Exception:
            raise GitHubIntegrationError("metadata_unavailable") from None
        if not isinstance(data, bytes) or len(data) > MAX_ARTIFACT_BYTES:
            raise GitHubIntegrationError("artifact_limit")
        return data

    def import_report(
        self, repo, run_id, artifact_id, expected_sha=None, report_name=None
    ):
        _repo_slug(repo)
        run_id, artifact_id = _known_id(run_id), _known_id(artifact_id)
        if expected_sha is not None:
            try:
                expected_sha = _sha(expected_sha)
            except GitHubConnectionError:
                raise GitHubIntegrationError("invalid_sha") from None
        if report_name is not None and (
            not isinstance(report_name, str) or report_name not in _REPORT_FILES
        ):
            raise GitHubIntegrationError("invalid_report_name")
        deadline = self._deadline()
        collection = self._artifacts(repo, run_id, deadline)
        repository, run = collection["repository"], collection["run"]
        artifact = next(
            (row for row in collection["artifacts"] if row["id"] == artifact_id), None
        )
        context = {
            "repository": repository,
            "run": run,
            "artifact": artifact,
            "report": None,
            "report_kind": None,
            "report_sha256": None,
            "report_filename": None,
            "archive_sha256": None,
            "archive_digest_verified": False,
            "downloaded_bytes": None,
            "available_reports": [],
            "commit_binding": None,
            "report_integrity": None,
            "limitations": [
                "Only a bounded, allowlisted report is imported. Archive members are never extracted or executed.",
                "The report and manifest digests detect changed bytes; they are not a signature or independent proof.",
                "The run association and exact commit are checked against GitHub metadata at observation time.",
            ],
        }
        try:
            if repository is None or run is None:
                raise GitHubIntegrationError(collection["reason_code"])
            if expected_sha is not None and run["head_sha"] != expected_sha:
                raise GitHubIntegrationError("report_mismatch")
            if artifact is None:
                raise GitHubIntegrationError("artifact_not_found")
            # Refresh the selected artifact's current metadata using the fixed
            # endpoint, after proving membership in the explicit run.
            detail = _artifact(
                self._get(
                    f"repos/{repository['full_name']}/actions/artifacts/{artifact_id}",
                    deadline,
                ),
                repository,
                run,
            )
            if (
                detail["id"] != artifact_id
                or detail["size_in_bytes"] != artifact["size_in_bytes"]
                or detail["name"] != artifact["name"]
                or detail["digest"] != artifact["digest"]
            ):
                raise GitHubIntegrationError("artifact_mismatch")
            context["artifact"] = detail
            if detail["expired"]:
                raise GitHubIntegrationError("artifact_expired")
            if detail["size_in_bytes"] > MAX_ARTIFACT_BYTES:
                raise GitHubIntegrationError("artifact_limit")
            data = self._download(repository["full_name"], artifact_id, deadline)
            archive_sha = hashlib.sha256(data).hexdigest()
            context.update(archive_sha256=archive_sha, downloaded_bytes=len(data))
            if detail["digest"] is not None:
                if not hmac.compare_digest(detail["digest"], "sha256:" + archive_sha):
                    raise GitHubIntegrationError("artifact_mismatch")
                context["archive_digest_verified"] = True
            kind, filename, report, available, companion = _archive_report(
                data, report_name
            )
            context["available_reports"] = available
            if companion is not None:
                companion_report = _unwrap_comparison(
                    companion[0], companion[1], repository, run["head_sha"]
                )
                _validated_report(
                    companion[0], companion_report, repository, run["head_sha"]
                )
            report = _unwrap_comparison(kind, report, repository, run["head_sha"])
            if kind == "quality":
                report = normalize_quality_report(report)
            digest = _validated_report(kind, report, repository, run["head_sha"])
            context.update(
                report=report,
                report_kind=kind,
                report_sha256=digest,
                report_filename=filename,
                commit_binding=(
                    "artifact_run_companion"
                    if companion is not None or kind == "legacy_suite"
                    else "exact_report_revision"
                ),
                report_integrity=(
                    "digest_calculated"
                    if kind in ("gate", "legacy_suite")
                    else "digest_verified"
                ),
            )
            if kind == "legacy_suite":
                context["limitations"].append(
                    "Only legacy archive integrity metadata is returned. The legacy bundle is associated with the selected workflow run; no embedded commit claim or raw suite data is returned."
                )
                if report["verification_scope"] == "manifest_hashes":
                    context["limitations"].append(
                        "Only manifest schema and declared member hashes were validated. Full archive cross-artifact or supplemental checks were outside this import."
                    )
            elif companion is not None:
                context["limitations"].append(
                    "This selected report has no embedded commit SHA. Its association is the selected run and validated companion report."
                )
            return _success(**context)
        except (
            GitHubConnectionError,
            GitHubIntegrationError,
            ValueError,
            TypeError,
            AttributeError,
        ) as exc:
            if hasattr(exc, "available_reports"):
                context["available_reports"] = exc.available_reports
            return _failure(getattr(exc, "code", "report_invalid"), **context)
