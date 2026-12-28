"""Operator-driven GitHub account, repository, PR and evidence lifecycle."""

import hmac
import re
from pathlib import Path

from .assurance import _digest
from .github_integration import GitHubIntegration
from .github_link import _reference
from .github_review import GitHubSourceCache
from .quality_cycle import normalize_quality_report
from .repository_safety import build_ai_safety_report
from .workspace import normalize_repository

_SHA = re.compile(r"[0-9a-f]{40}\Z")
_DIGEST = re.compile(r"[0-9a-f]{64}\Z")


def _exact_sha(value):
    if not isinstance(value, str) or not _SHA.fullmatch(value):
        raise ValueError("Select an exact 40-character GitHub commit SHA")
    return value


def _positive(value, label):
    if type(value) is not int or not 1 <= value <= 2**63 - 1:
        raise ValueError(f"Invalid {label}")
    return value


def _writable(meta):
    permissions = meta.get("permissions") or {}
    return any(permissions.get(key) is True for key in ("admin", "maintain", "push"))


def _identity_matches_owner(identity, canonical):
    account = identity.get("account") or {}
    return (
        identity.get("mode") == "user"
        and isinstance(account.get("login"), str)
        and account["login"].casefold() == canonical.split("/", 1)[0].casefold()
    )


class GitHubWorkflow:
    def __init__(
        self, workspace, registry, cache_dir, *, integration=None, cache_factory=None
    ):
        self.workspace = workspace
        self.registry = registry
        self.cache_dir = Path(cache_dir)
        self.integration = integration or GitHubIntegration()
        self.cache_factory = cache_factory or GitHubSourceCache

    def account(self):
        return self.integration.identity()

    def repositories(self):
        result = self.integration.repositories()
        configured = self.workspace.registered_repositories()
        rows = []
        for row in result.get("repositories", []):
            name = row["full_name"]
            registered = name.casefold() in configured
            rows.append(
                {
                    **row,
                    "registered": registered,
                    "source_sync_allowed": registered
                    and self.workspace.source_sync_allowed(name),
                }
            )
        return {
            **result,
            "repositories": rows,
            "registered_repositories": list(configured.values()),
        }

    def register(self, repo):
        canonical = normalize_repository(repo)
        identity = self.account()
        if identity.get("status") != "known" or identity.get("mode") not in (
            "user",
            "installation",
        ):
            raise ValueError(
                "Establish an authenticated GitHub CLI account or installation first"
            )
        result = self.integration.repository(canonical)
        meta = result.get("repository")
        if (
            result.get("status") != "known"
            or not isinstance(meta, dict)
            or meta["full_name"].casefold() != canonical.casefold()
            or meta.get("disabled")
        ):
            raise ValueError("GitHub did not verify the selected repository")
        owner = _identity_matches_owner(identity, canonical)
        # An installation credential may omit the permissions field. Its own
        # repository listing is the independent access evidence in that case.
        if identity["mode"] == "installation" or not (_writable(meta) or owner):
            discovered = self.integration.repositories()
            listed = any(
                row.get("id") == meta["id"]
                and row.get("full_name", "").casefold() == canonical.casefold()
                for row in discovered.get("repositories", [])
            )
        else:
            listed = False
        if not (owner or _writable(meta) or listed):
            raise ValueError(
                "Repository access was not established by the authenticated account or installation"
            )
        sync_allowed = (
            _writable(meta) or owner or (identity["mode"] == "installation" and listed)
        )
        self.registry.register(
            meta, source_sync_allowed=sync_allowed, account_mode=identity["mode"]
        )
        return {
            "registered": True,
            "repository": meta,
            "source_sync_allowed": sync_allowed,
        }

    def disconnect(self, repo):
        canonical = normalize_repository(repo)
        if canonical.casefold() in self.workspace.repositories:
            raise ValueError(
                "Startup-configured repository must be removed from the server configuration"
            )
        if not self.registry.remove(canonical):
            raise ValueError("Repository registration not found")
        return {"repo": canonical, "registered": False}

    def _identity_check(self, repo, result):
        saved = self.registry.get(repo)
        meta = result.get("repository")
        if isinstance(meta, dict):
            if meta.get("full_name", "").casefold() != repo.casefold():
                raise ValueError("GitHub returned a different repository identity")
            if saved and saved["repository_id"] != meta.get("id"):
                raise ValueError(
                    "GitHub repository identity differs from its saved registration"
                )
        return result

    def _fresh_source_permission(self, repo):
        if not self.workspace.source_sync_allowed(repo):
            raise ValueError(
                "Source preparation requires a registered repository with verified source-review permission"
            )
        result = self._identity_check(repo, self.integration.repository(repo))
        meta = result.get("repository")
        if (
            result.get("status") != "known"
            or not isinstance(meta, dict)
            or meta.get("disabled")
        ):
            raise ValueError("GitHub repository access could not be re-established")
        # Explicit startup configuration is a local operator trust decision.
        # Dynamic registration must still be supported by current permissions.
        if repo.casefold() not in self.workspace.repositories and not _writable(meta):
            identity = self.account()
            if not _identity_matches_owner(identity, repo):
                listed = identity.get("mode") == "installation" and any(
                    row.get("id") == meta.get("id")
                    for row in self.integration.repositories().get("repositories", [])
                )
                if not listed:
                    raise ValueError(
                        "Repository's source-review permission is no longer verified"
                    )
        return meta

    def _cache(self, repo, prepare):
        if type(prepare) is not bool:
            raise ValueError("prepare must be boolean")
        if prepare:
            self._fresh_source_permission(repo)
        elif not self.workspace.source_sync_allowed(repo):
            raise ValueError("No source-review permission for this repository")
        return self.cache_factory(self.cache_dir, allowed_repositories=[repo])

    def branches(self, value):
        repo = self.workspace.require_repo(value)
        return self._identity_check(repo, self.integration.branches(repo))

    def pulls(self, value, state="open"):
        repo = self.workspace.require_repo(value)
        if state not in ("open", "closed", "all"):
            raise ValueError("Pull request state must be open, closed or all")
        return self._identity_check(repo, self.integration.pull_requests(repo, state))

    def pull(self, value, number):
        repo = self.workspace.require_repo(value)
        return self._identity_check(
            repo,
            self.integration.pull_request(
                repo, _positive(number, "pull request number")
            ),
        )

    def validate_ai_safety_input(self, data):
        if not isinstance(data, dict) or set(data) - {"repo", "ref", "async"}:
            raise ValueError("Provide a registered repository and optional ref")
        repo = self.workspace.require_repo(data.get("repo"))
        if not self.workspace.source_sync_allowed(repo):
            raise ValueError("No source-review permission for this repository")
        if data.get("ref") is not None:
            _reference(data["ref"])
        if type(data.get("async", False)) is not bool:
            raise ValueError("async must be boolean")
        return repo

    def ai_safety_review(self, data):
        repo = self.validate_ai_safety_input(data)
        identity = self._fresh_source_permission(repo)
        resolved = self._identity_check(
            repo, self.integration.resolve_ref(repo, data.get("ref"))
        )
        remote = resolved.get("repository")
        if remote and remote["id"] != identity["id"]:
            raise ValueError("GitHub repository identity changed during review")
        effective_ref = resolved.get("ref") or data.get("ref")
        if resolved.get("status") != "known":
            return build_ai_safety_report(
                repo,
                effective_ref,
                None,
                None,
                reason=resolved.get("reason_code") or "metadata_unavailable",
            )
        sha = _exact_sha(resolved.get("sha"))
        cache = self.cache_factory(self.cache_dir, allowed_repositories=[repo])
        result = cache.audit_ai_controls(repo, sha, fetch=True)
        report = result.get("report")
        if report and (report["mode"] != "commit" or report["revision"] != sha):
            raise ValueError("Source inventory did not match the selected commit")
        return build_ai_safety_report(
            repo, effective_ref, sha, report, reason=result.get("reason")
        )

    def validate_review_input(self, data):
        if (
            not isinstance(data, dict)
            or set(data)
            - {
                "repo",
                "pull_number",
                "base_sha",
                "head_sha",
                "prepare",
                "retain",
                "async",
            }
            or "repo" not in data
        ):
            raise ValueError(
                "Provide a registered repository and pull request or exact source commits"
            )
        repo = self.workspace.require_repo(data["repo"])
        for key in ("prepare", "retain", "async"):
            if key in data and type(data[key]) is not bool:
                raise ValueError(f"{key} must be boolean")
        if "pull_number" in data:
            if "base_sha" in data or "head_sha" in data:
                raise ValueError("Select either a pull request or two exact commits")
            _positive(data["pull_number"], "pull request number")
        else:
            _exact_sha(data.get("base_sha"))
            _exact_sha(data.get("head_sha"))
        return repo

    def review(self, data):
        repo = self.validate_review_input(data)
        pull = None
        if "pull_number" in data:
            details = self.pull(repo, data["pull_number"])
            pull = details.get("pull_request")
            if details.get("status") != "known" or not isinstance(pull, dict):
                raise ValueError("Pull request commit metadata is unavailable")
            base = pull.get("base") or {}
            head = pull.get("head") or {}
            base_repo = base.get("repository") or {}
            if base_repo.get("full_name", "").casefold() != repo.casefold():
                raise ValueError("Pull request is not based on the selected repository")
            base_sha, head_sha = _exact_sha(base.get("sha")), _exact_sha(
                head.get("sha")
            )
        else:
            base_sha, head_sha = _exact_sha(data["base_sha"]), _exact_sha(
                data["head_sha"]
            )
        cache = self._cache(repo, data.get("prepare", False))
        report = cache.review(
            repo, base_sha, head_sha, fetch=data.get("prepare", False)
        )
        result = {"pull_request": pull, "report": report}
        if data.get("retain", False):
            result["review_id"] = self.registry.save_review(
                repo, base_sha, head_sha, pull, report
            )
        return result

    def verify_review(self, report):
        if (
            not isinstance(report, dict)
            or report.get("kind") != "github_commit_comparison"
        ):
            raise ValueError("Provide a GitHub source comparison report")
        repo = self.workspace.require_repo(report.get("repo"))
        return self._cache(repo, False).verify(report)

    def artifacts(self, value, run_id):
        repo = self.workspace.require_repo(value)
        return self._identity_check(
            repo, self.integration.artifacts(repo, _positive(run_id, "workflow run id"))
        )

    def import_artifact(self, data):
        if not isinstance(data, dict) or set(data) - {
            "repo",
            "run_id",
            "artifact_id",
            "expected_sha",
            "report_name",
        }:
            raise ValueError(
                "Provide a registered repository, workflow run and artifact"
            )
        repo = self.workspace.require_repo(data.get("repo"))
        run_id = _positive(data.get("run_id"), "workflow run id")
        artifact_id = _positive(data.get("artifact_id"), "artifact id")
        expected_sha = data.get("expected_sha")
        if expected_sha is not None:
            _exact_sha(expected_sha)
        kwargs = {"expected_sha": expected_sha}
        if "report_name" in data:
            kwargs["report_name"] = data["report_name"]
        return self._identity_check(
            repo, self.integration.import_report(repo, run_id, artifact_id, **kwargs)
        )

    def verify_artifact(self, data):
        if not isinstance(data, dict) or set(data) - {"repo", "report", "prepare"}:
            raise ValueError("Provide a registered repository and imported report")
        repo = self.workspace.require_repo(data.get("repo"))
        report = data.get("report")
        prepare = data.get("prepare", False)
        if not isinstance(report, dict) or type(prepare) is not bool:
            raise ValueError("Invalid imported report")
        if report.get("schema_version") == 1 and {
            "corpus_id",
            "overall",
            "evaluator_sha256",
        }.issubset(report):
            report = normalize_quality_report(report)
        stored_digest = report.get("report_sha256")
        integrity = "unknown"
        # These local report types use their own canonical digest. The artifact
        # transport digest is separate and cannot be inferred from raw JSON.
        if report.get("kind") == "github_commit_comparison":
            report_repo = report.get("repo")
            if (
                not isinstance(report_repo, str)
                or report_repo.casefold() != repo.casefold()
            ):
                raise ValueError("Review is for a different registered repository")
            cache = self._cache(repo, prepare)
            if prepare:
                for sha in (report.get("base_sha"), report.get("head_sha")):
                    cache.ensure_commit(repo, _exact_sha(sha), fetch=True)
            return cache.verify(report)
        if isinstance(stored_digest, str) and _DIGEST.fullmatch(stored_digest):
            body = {
                key: value for key, value in report.items() if key != "report_sha256"
            }
            # Source audit canonical serializer is a different implementation;
            # verify_source is authoritative for that source-specific digest.
            if report.get("mode") != "commit":
                integrity = (
                    "pass"
                    if hmac.compare_digest(_digest(body), stored_digest)
                    else "fail"
                )
                if integrity == "fail":
                    return {
                        "status": "mismatch",
                        "integrity": integrity,
                        "reason": "Saved report digest differs",
                    }
        if report.get("mode") == "commit" and report.get("revision"):
            return self._cache(repo, prepare).verify_source(repo, report, fetch=prepare)
        if (
            report.get("schema_version") == "1.0"
            and isinstance(report.get("source"), dict)
            and isinstance(report.get("github"), dict)
        ):
            binding = report.get("binding")
            remote = report["github"].get("repository")
            commit = report["github"].get("commit")
            if not all(isinstance(item, dict) for item in (binding, remote, commit)):
                raise ValueError("Invalid linked evidence report")
            if (
                not isinstance(binding.get("repository"), str)
                or not isinstance(remote.get("full_name"), str)
                or binding["repository"].casefold() != repo.casefold()
                or remote["full_name"].casefold() != repo.casefold()
                or binding.get("status") != "matched"
                or report["source"].get("revision") != commit.get("sha")
            ):
                return {
                    "status": "mismatch",
                    "integrity": integrity,
                    "reason": "Saved GitHub/source binding differs",
                }
            verification = self._cache(repo, prepare).verify_source(
                repo, report["source"], fetch=prepare
            )
            return {
                "status": verification.get("status", "unknown"),
                "integrity": integrity,
                "source": verification,
                "reason": "Saved binding checked and exact source replayed",
            }
        if report.get("schema_version") == "forgedan-legacy-suite-summary.v1":
            return {
                "status": "unknown",
                "integrity": integrity,
                "reason": "Reimport the original Actions artifact to reproduce the archived suite verification",
            }
        return {
            "status": "unknown",
            "integrity": integrity,
            "reason": "Independent fixture and policy replay is required to verify this report type",
        }
