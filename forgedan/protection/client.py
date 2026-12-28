"""Minimal Python application client, for a service controlled by the operator."""

import base64
import http.client
import hashlib
from http.cookies import SimpleCookie
import ipaddress
import json
import re
import time
from urllib.parse import urlencode, urlsplit

from .workspace import normalize_repository


class ProtectionError(RuntimeError):
    """The protection service did not produce a usable decision."""


def _ai_safety_report(report, repo, ref):
    statuses = ("observed", "needs_review", "unknown")

    def digest(value, length=64):
        return isinstance(value, str) and re.fullmatch(
            r"[0-9a-f]{" + str(length) + "}", value
        )

    def count(value):
        return type(value) is int and value >= 0

    if (
        not isinstance(report, dict)
        or report.get("kind") != "github_ai_safety_review"
        or report.get("schema_version") != 1
        or not isinstance(report.get("repo"), str)
        or report["repo"].lower() != repo.lower()
        or (report.get("ref") is not None and not isinstance(report["ref"], str))
        or (
            ref is not None
            and (
                (
                    re.fullmatch(r"[0-9a-fA-F]{40}", ref)
                    and (
                        not isinstance(report.get("ref"), str)
                        or report["ref"].lower() != ref.lower()
                        or report.get("commit_sha") not in (None, ref.lower())
                    )
                )
                or (
                    not re.fullmatch(r"[0-9a-fA-F]{40}", ref)
                    and report.get("ref") != ref
                )
            )
        )
        or report.get("status") not in ("observed", "unknown")
        or not digest(report.get("report_sha256"))
        or (
            report.get("commit_sha") is not None
            and not digest(report["commit_sha"], 40)
        )
        or (
            report.get("source_report_sha256") is not None
            and not digest(report["source_report_sha256"])
        )
        or (
            report["status"] == "observed"
            and (
                report.get("commit_sha") is None
                or report.get("source_report_sha256") is None
            )
        )
        or not isinstance(report.get("limitations"), list)
        or not all(isinstance(item, str) for item in report["limitations"])
        or (report.get("reason") is not None and not isinstance(report["reason"], str))
    ):
        raise ProtectionError("Invalid or mismatched GitHub AI safety report")
    coverage, checks, summary = (
        report.get("coverage"),
        report.get("checks"),
        report.get("summary"),
    )
    if (
        not isinstance(coverage, dict)
        or type(coverage.get("complete")) is not bool
        or not all(
            count(coverage.get(key))
            for key in ("inspected_files", "unknown_files", "excluded_files")
        )
        or not isinstance(checks, list)
        or not isinstance(summary, dict)
    ):
        raise ProtectionError("Invalid GitHub AI safety report coverage")
    totals = {status: 0 for status in statuses}
    identifiers = set()
    for check in checks:
        if (
            not isinstance(check, dict)
            or not all(
                isinstance(check.get(key), str) and check[key]
                for key in ("id", "title", "area", "explanation", "recommendation")
            )
            or check["id"] in identifiers
            or check.get("status") not in statuses
            or check.get("priority") not in ("high", "medium", "low")
            or type(check.get("coverage_complete")) is not bool
            or not isinstance(check.get("evidence"), list)
            or not count(check.get("evidence_count"))
            or check["evidence_count"] < len(check["evidence"])
        ):
            raise ProtectionError("Invalid GitHub AI safety check")
        for item in check["evidence"]:
            if (
                not isinstance(item, dict)
                or not all(
                    isinstance(item.get(key), str)
                    for key in ("path", "context", "observation")
                )
                or not item["path"]
                or not count(item.get("line"))
                or item["line"] < 1
                or not digest(item.get("sha256"))
            ):
                raise ProtectionError("Invalid GitHub AI safety evidence")
        totals[check["status"]] += 1
        identifiers.add(check["id"])
    if any(
        not count(summary.get(key)) or summary[key] != value
        for key, value in totals.items()
    ):
        raise ProtectionError("Inconsistent GitHub AI safety summary")
    body = {key: value for key, value in report.items() if key != "report_sha256"}
    try:
        encoded = json.dumps(
            body,
            ensure_ascii=True,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("ascii")
    except (TypeError, ValueError, UnicodeError) as exc:
        raise ProtectionError("Invalid GitHub AI safety report digest") from exc
    if hashlib.sha256(encoded).hexdigest() != report["report_sha256"]:
        raise ProtectionError("GitHub AI safety report digest differs from its content")
    return report


def _ai_safety_ref(ref):
    if ref is not None and (
        not isinstance(ref, str)
        or not ref
        or len(ref) > 200
        or ref != ref.strip()
        or any(ord(char) < 32 for char in ref)
    ):
        raise ValueError("Provide a valid GitHub revision")
    return ref


class ProtectionClient:
    def __init__(self, url="http://127.0.0.1:8765", *, token=None, timeout=30):
        self.url = urlsplit(url)
        host = self.url.hostname
        if (
            self.url.path not in ("", "/")
            or not host
            or self.url.username
            or self.url.password
            or self.url.query
            or self.url.fragment
            or self.url.scheme not in ("http", "https")
        ):
            raise ValueError("Supply an HTTP(S) origin")
        try:
            local = ipaddress.ip_address(host).is_loopback
        except ValueError:
            local = host == "localhost"
        if self.url.scheme == "http" and not local:
            raise ValueError("Remote services require HTTPS")
        # Accessing port validates the origin's explicit port, if present.
        if (
            self.url.port == 0
            or not isinstance(timeout, (float, int))
            or not 0 < timeout <= 300
        ):
            raise ValueError("Invalid client port or timeout")
        if token is not None and (
            not isinstance(token, str) or not re.fullmatch(r"[!-~]{32,512}", token)
        ):
            raise ValueError("Invalid bearer token format")
        self.token = token
        self.timeout = timeout
        self.cookie = self.csrf = None

    def _request(self, method, path, data=None, *, source_token=None):
        headers = {"Accept": "application/json"}
        if source_token is not None:
            if (
                method != "POST"
                or path != "/api/v2/platform/events/batch"
                or not isinstance(source_token, str)
                or not re.fullmatch(r"[!-~]{32,512}", source_token)
            ):
                raise ValueError("Invalid scoped source request")
            headers["X-Forgedan-Source-Token"] = source_token
        else:
            if self.token:
                headers["Authorization"] = "Bearer " + self.token
            if self.cookie:
                headers["Cookie"] = self.cookie
            if self.csrf:
                headers["X-Forgedan-CSRF"] = self.csrf
        content = None
        if data is not None:
            content = json.dumps(data, allow_nan=False).encode()
            headers["Content-Type"] = "application/json"
        conn_type = (
            http.client.HTTPSConnection
            if self.url.scheme == "https"
            else http.client.HTTPConnection
        )
        conn = conn_type(self.url.hostname, self.url.port, timeout=self.timeout)
        try:
            conn.request(method, path, body=content, headers=headers)
            response = conn.getresponse()
            raw = response.read(28 * 1024 * 1024 + 1)
            if len(raw) > 28 * 1024 * 1024:
                raise ProtectionError("Service response exceeds the client limit")
            try:
                decoded = json.loads(raw)
            except (UnicodeError, ValueError, RecursionError) as exc:
                raise ProtectionError("Invalid JSON response") from exc
            if not isinstance(decoded, dict):
                raise ProtectionError("Unexpected response structure")
            if response.status not in (200, 201, 202):
                raise ProtectionError(f"Service returned HTTP {response.status}")
            if path == "/api/v1/session":
                cookie = SimpleCookie()
                for key, value in response.getheaders():
                    if key.lower() == "set-cookie":
                        cookie.load(value)
                if "forgedan_session" in cookie:
                    self.cookie = (
                        "forgedan_session=" + cookie["forgedan_session"].coded_value
                    )
                if not self.cookie or not isinstance(decoded.get("csrf_token"), str):
                    raise ProtectionError("No usable service session")
                self.csrf = decoded["csrf_token"]
            return decoded
        except (OSError, http.client.HTTPException) as exc:
            raise ProtectionError("Protection service unavailable") from exc
        finally:
            conn.close()

    def _post(self, endpoint, payload):
        return self._mutate("POST", endpoint, payload)

    def _mutate(self, method, endpoint, payload=None):
        if not self.token:
            self._request("GET", "/api/v1/session")
        return self._request(method, "/api/v1/" + endpoint, payload)

    @staticmethod
    def _identifier(value):
        if not isinstance(value, str) or not re.fullmatch(
            r"[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}", value
        ):
            raise ValueError("Invalid resource identifier")
        return value

    @staticmethod
    def _revision(value):
        if type(value) is not int or value < 1:
            raise ValueError("Invalid revision")
        return value

    def health(self):
        return self._request("GET", "/api/v1/health")

    def metrics(self):
        return self._request("GET", "/api/v1/metrics")

    def github_status(self):
        return self._request("GET", "/api/v1/github/status")

    def github_evidence(self, repo, *, ref=None):
        payload = {"repo": repo}
        if ref is not None:
            payload["ref"] = ref
        return self._post("github/inspect", payload)

    def github_account(self):
        return self._request("GET", "/api/v1/github/account")

    def github_repositories(self):
        return self._request("GET", "/api/v1/github/repositories")

    def github_register(self, repo):
        return self._post("github/repositories", {"repo": normalize_repository(repo)})

    def github_disconnect(self, repo):
        return self._mutate(
            "DELETE", "github/repositories/" + normalize_repository(repo)
        )

    def _github_query(self, endpoint, repo, **parameters):
        query = urlencode({"repo": normalize_repository(repo), **parameters})
        return self._request("GET", "/api/v1/github/" + endpoint + "?" + query)

    def github_branches(self, repo):
        return self._github_query("branches", repo)

    def github_pulls(self, repo, *, state="open"):
        return self._github_query("pulls", repo, state=state)

    def github_pull(self, repo, number):
        return self._github_query("pull", repo, number=number)

    def github_review_pull(
        self, repo, number, *, prepare=False, retain=False, asynchronous=True
    ):
        return self._post(
            "github/review",
            {
                "repo": normalize_repository(repo),
                "pull_number": number,
                "prepare": prepare,
                "retain": retain,
                "async": asynchronous,
            },
        )

    def github_review_commits(
        self,
        repo,
        base_sha,
        head_sha,
        *,
        prepare=False,
        retain=False,
        asynchronous=True,
    ):
        return self._post(
            "github/review",
            {
                "repo": normalize_repository(repo),
                "base_sha": base_sha,
                "head_sha": head_sha,
                "prepare": prepare,
                "retain": retain,
                "async": asynchronous,
            },
        )

    def github_ai_safety_review(self, repo, *, ref=None, asynchronous=True):
        """Review one explicitly selected, authorized repository revision."""
        repo, ref = normalize_repository(repo), _ai_safety_ref(ref)
        if type(asynchronous) is not bool:
            raise ValueError("Invalid GitHub review option")
        payload = {"repo": repo, "async": asynchronous}
        if ref is not None:
            payload["ref"] = ref
        value = self._post("github/ai-safety-review", payload)
        if asynchronous:
            if value.get("status") != "queued":
                raise ProtectionError("Invalid GitHub AI safety job")
            try:
                self._identifier(value.get("job_id"))
            except ValueError as exc:
                raise ProtectionError("Invalid GitHub AI safety job") from exc
            return value
        return _ai_safety_report(value, repo, ref)

    def github_ai_safety_job(self, job_id, *, repo, ref=None):
        """Poll an AI safety review and verify its repository and revision."""
        repo, ref = normalize_repository(repo), _ai_safety_ref(ref)
        identifier = self._identifier(job_id)
        value = self.github_review_job(identifier)
        if value.get("job_id") != identifier or value.get("status") not in (
            "queued",
            "running",
            "completed",
            "failed",
        ):
            raise ProtectionError("Invalid GitHub AI safety job")
        if value["status"] == "completed":
            _ai_safety_report(value.get("result"), repo, ref)
        elif value["status"] == "failed" and not isinstance(value.get("error"), str):
            raise ProtectionError("Invalid GitHub AI safety job failure")
        return value

    def github_review_job(self, job_id):
        return self._request("GET", "/api/v1/github/jobs/" + self._identifier(job_id))

    def wait_for_github_review(self, job_id, *, timeout=180, interval=1):
        return self._wait_github_job(
            lambda: self.github_review_job(job_id), timeout, interval
        )

    def wait_for_github_ai_safety(
        self, job_id, *, repo, ref=None, timeout=180, interval=1
    ):
        """Wait for one selected repository's validated AI safety report."""
        return self._wait_github_job(
            lambda: self.github_ai_safety_job(job_id, repo=repo, ref=ref),
            timeout,
            interval,
        )

    @staticmethod
    def _wait_github_job(poll, timeout, interval):
        if not 0 < timeout <= 600 or not 0.2 <= interval <= 10:
            raise ValueError("Invalid GitHub review polling interval or timeout")
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            job = poll()
            if job.get("status") == "completed" and isinstance(job.get("result"), dict):
                return job["result"]
            if job.get("status") == "failed":
                raise ProtectionError("GitHub review failed; inspect the job response")
            time.sleep(interval)
        raise ProtectionError("GitHub review is still running; poll the same job later")

    def github_verify_review(self, report):
        return self._post("github/review/verify", {"report": report})

    def github_reviews(self):
        return self._request("GET", "/api/v1/github/reviews")

    def github_saved_review(self, review_id):
        return self._request(
            "GET", "/api/v1/github/reviews/" + self._identifier(review_id)
        )

    def github_delete_review(self, review_id):
        return self._mutate("DELETE", "github/reviews/" + self._identifier(review_id))

    def github_artifacts(self, repo, run_id):
        return self._github_query("artifacts", repo, run_id=run_id)

    def github_import_artifact(
        self, repo, run_id, artifact_id, *, expected_sha=None, report_name=None
    ):
        payload = {
            "repo": normalize_repository(repo),
            "run_id": run_id,
            "artifact_id": artifact_id,
        }
        if expected_sha is not None:
            payload["expected_sha"] = expected_sha
        if report_name is not None:
            payload["report_name"] = report_name
        return self._post("github/artifact/import", payload)

    def github_verify_artifact(self, repo, report, *, prepare=False):
        return self._post(
            "github/artifact/verify",
            {"repo": normalize_repository(repo), "report": report, "prepare": prepare},
        )

    def github_events(self, repo=None):
        if repo is None:
            return self._request("GET", "/api/v1/github/events")
        return self._github_query("events", repo)

    def source_status(self):
        return self._request("GET", "/api/v1/source/status")

    def source_audit(self, *, revision=None):
        return self._post(
            "source/audit", {"revision": revision} if revision is not None else {}
        )

    def verify_source(self, report):
        return self._post("source/verify", {"report": report})

    def collect_assurance(self, repo, *, revision="HEAD"):
        return self._post("assurance/collect", {"repo": repo, "revision": revision})

    def verify_assurance(self, report):
        return self._post("assurance/verify", {"report": report})

    def evaluate(self, task, *, retain=False):
        return self._post(
            "tasks/evaluate?retain=" + ("true" if retain else "false"), task
        )

    def event_collector(
        self,
        *,
        project_id,
        source_id,
        source_token,
        task_id,
        session_id=None,
        trace_id=None,
    ):
        """Opt in to explicit events from a pre-authorized host source."""
        from .platform_collector import PlatformEventCollector

        def submit(payload, credential):
            return self._request(
                "POST",
                "/api/v2/platform/events/batch",
                payload,
                source_token=credential,
            )

        return PlatformEventCollector(
            submit,
            project_id=project_id,
            source_id=source_id,
            source_token=source_token,
            task_id=task_id,
            session_id=session_id,
            trace_id=trace_id,
        )

    def policy(self):
        return self._request("GET", "/api/v1/policy")

    def set_policy(self, content, expected_revision):
        from .content import validate_policy

        if type(expected_revision) is not int or expected_revision < 0:
            raise ValueError("Invalid policy revision")
        normalized = validate_policy(content)
        result = self._mutate(
            "PUT",
            "policy",
            {
                "policy": {"content": normalized},
                "expected_revision": expected_revision,
            },
        )
        saved = result.get("policy")
        if not isinstance(saved, dict) or saved.get("content") != normalized:
            raise ProtectionError("Service did not save the requested content policy")
        return result

    def inspect(self, text, *, source="user", policy=None):
        payload = {"text": text, "source": source}
        model = None
        if policy is not None:
            from .content import validate_policy

            payload["policy"] = validate_policy(policy)
            model = payload["policy"].get("semantic_model")
        result = self._post("content/inspect", payload)
        if model is not None:
            coverage = result.get("coverage")
            if (
                not isinstance(coverage, dict)
                or coverage.get("kind") != "hybrid_local_entity"
                or coverage.get("semantic_model") != model
                or (
                    result.get("decision") in ("allow", "redact")
                    and (
                        coverage.get("complete") is not True
                        or coverage.get("final") is not True
                    )
                )
            ):
                raise ProtectionError(
                    "Service did not evaluate the requested semantic policy"
                )
        return result

    def inspect_artifact(self, name, data):
        return self._post(
            "artifacts/inspect",
            {"name": name, "data_base64": base64.b64encode(data).decode("ascii")},
        )

    def study(self, cases):
        return self._post("study/evaluate", {"cases": cases})

    def feedback_status(self):
        return self._request("GET", "/api/v1/feedback/status")

    def feedback_cases(self, split="development", *, limit=100, offset=0):
        return self._request(
            "GET",
            "/api/v1/feedback/cases?"
            + urlencode({"split": split, "limit": limit, "offset": offset}),
        )

    def submit_feedback(self, case):
        return self._post("feedback/cases", case)

    def submit_feedback_batch(self, cases):
        return self._post("feedback/cases/batch", {"cases": cases})

    def feedback_case(self, case_id):
        return self._request(
            "GET", "/api/v1/feedback/cases/" + self._identifier(case_id)
        )

    def reveal_feedback(self, case_id, *, include_text=False):
        if include_text is not True:
            raise ValueError("Explicitly authorize revealing retained text")
        return self._post(
            "feedback/cases/" + self._identifier(case_id) + "/reveal",
            {"include_text": True},
        )

    def revise_feedback(self, case_id, revision, case):
        return self._mutate(
            "PUT",
            "feedback/cases/" + self._identifier(case_id),
            {**case, "expected_revision": self._revision(revision)},
        )

    def review_feedback(self, case_id, revision, decision):
        if decision not in ("approve", "reject"):
            raise ValueError("Select approve or reject")
        return self._post(
            "feedback/cases/" + self._identifier(case_id) + "/review",
            {"expected_revision": self._revision(revision), "decision": decision},
        )

    def revoke_feedback(self, case_id, revision):
        return self._post(
            "feedback/cases/" + self._identifier(case_id) + "/revoke",
            {"expected_revision": self._revision(revision)},
        )

    def feedback_snapshots(self, split="development", *, limit=100, offset=0):
        return self._request(
            "GET",
            "/api/v1/feedback/snapshots?"
            + urlencode({"split": split, "limit": limit, "offset": offset}),
        )

    def freeze_feedback(self, split, *, policy=None, case_ids=None):
        data = {"split": split}
        if policy is not None:
            data["policy"] = policy
        if case_ids is not None:
            data["case_ids"] = [self._identifier(case_id) for case_id in case_ids]
        return self._post("feedback/snapshots", data)

    def feedback_snapshot(self, snapshot_id):
        return self._request(
            "GET", "/api/v1/feedback/snapshots/" + self._identifier(snapshot_id)
        )

    def export_feedback(self, snapshot_id, *, include_text=False):
        if include_text is not True:
            raise ValueError("Explicitly authorize exporting retained text")
        return self._post(
            "feedback/snapshots/" + self._identifier(snapshot_id) + "/export",
            {"include_text": True},
        )

    def evaluate_feedback(self, snapshot_id):
        return self._post(
            "feedback/snapshots/" + self._identifier(snapshot_id) + "/evaluate", {}
        )

    def import_feedback_run(self, snapshot_id, report):
        return self._post(
            "feedback/snapshots/" + self._identifier(snapshot_id) + "/import-run",
            {"report": report},
        )

    def feedback_runs(self, snapshot_id, *, limit=100, offset=0):
        return self._request(
            "GET",
            "/api/v1/feedback/snapshots/"
            + self._identifier(snapshot_id)
            + "/runs?"
            + urlencode({"limit": limit, "offset": offset}),
        )

    def feedback_run(self, snapshot_id, run_id):
        return self._request(
            "GET",
            "/api/v1/feedback/snapshots/"
            + self._identifier(snapshot_id)
            + "/runs/"
            + self._identifier(run_id),
        )

    def compare_feedback(
        self, snapshot_id, baseline_id, candidate_id, *, thresholds=None
    ):
        data = {
            "baseline_id": self._identifier(baseline_id),
            "candidate_id": self._identifier(candidate_id),
        }
        if thresholds is not None:
            data["thresholds"] = thresholds
        return self._post(
            "feedback/snapshots/" + self._identifier(snapshot_id) + "/compare", data
        )

    def compare_quality(self, baseline, candidate, *, thresholds=None):
        data = {"baseline": baseline, "candidate": candidate}
        if thresholds is not None:
            data["thresholds"] = thresholds
        return self._post("quality/compare", data)

    def remember(self, fact):
        """Persist explicitly authorized memory in the controlled local vault."""
        return self._post("memories", fact)

    def read_memory(self, memory_id, *, scope, purpose):
        """Only an authorized matching read returns a memory value."""
        return self._post(
            "memories/retrieve", {"id": memory_id, "scope": scope, "purpose": purpose}
        )

    def revoke_memory(self, memory_id, revision):
        return self._post(
            "memories/" + self._identifier(memory_id) + "/revoke",
            {"expected_revision": self._revision(revision)},
        )

    def profiles(self):
        return self._request("GET", "/api/v1/profiles")

    def create_profile(self, name, policy, *, description=""):
        return self._post(
            "profiles", {"name": name, "policy": policy, "description": description}
        )

    def profile(self, profile_id):
        return self._request("GET", "/api/v1/profiles/" + self._identifier(profile_id))

    def update_profile(self, profile_id, revision, name, policy, *, description=""):
        return self._mutate(
            "PUT",
            "profiles/" + self._identifier(profile_id),
            {
                "name": name,
                "policy": policy,
                "description": description,
                "expected_revision": self._revision(revision),
            },
        )

    def delete_profile(self, profile_id, revision):
        return self._mutate(
            "DELETE",
            "profiles/"
            + self._identifier(profile_id)
            + "?revision="
            + str(self._revision(revision)),
        )

    def inspect_profile(self, profile_id, text, *, source="user", revision=None):
        payload = {"text": text, "source": source}
        if revision is not None:
            payload["expected_revision"] = self._revision(revision)
        return self._post(
            "profiles/" + self._identifier(profile_id) + "/check", payload
        )

    def profile_inspector(self, profile_id, revision, *, expected_digest=None):
        """Bind an application's GuardedTextExchange to a reviewed revision."""
        identifier, expected = self._identifier(profile_id), self._revision(revision)
        if expected_digest is not None and (
            not isinstance(expected_digest, str)
            or not re.fullmatch(r"[0-9a-f]{64}", expected_digest)
        ):
            raise ValueError("Invalid profile policy digest")

        def inspect(text, *, source):
            model = None
            if expected_digest is not None:
                from .profiles import policy_digest

                profile = self.profile(identifier)
                if (
                    profile.get("id") != identifier
                    or profile.get("revision") != expected
                    or profile.get("digest") != expected_digest
                    or not isinstance(profile.get("policy"), dict)
                    or policy_digest(profile["policy"]) != expected_digest
                ):
                    raise ProtectionError(
                        "Configured profile revision or digest changed"
                    )
                model = profile["policy"].get("semantic_model")
            result = self.inspect_profile(
                identifier, text, source=source, revision=expected
            )
            reference = result.get("profile")
            if (
                not isinstance(reference, dict)
                or reference.get("id") != identifier
                or reference.get("revision") != expected
                or not isinstance(reference.get("digest"), str)
                or not re.fullmatch(r"[0-9a-f]{64}", reference["digest"])
                or (
                    expected_digest is not None
                    and reference["digest"] != expected_digest
                )
            ):
                raise ProtectionError("Service returned a different profile receipt")
            if expected_digest is not None:
                coverage = result.get("coverage")
                if (
                    not isinstance(coverage, dict)
                    or coverage.get("semantic_model") != model
                    or coverage.get("kind")
                    != ("hybrid_local_entity" if model else "deterministic_patterns")
                ):
                    raise ProtectionError(
                        "Service did not evaluate the configured profile model"
                    )
            return result

        return inspect

    def guarded_text_exchange(
        self, profile_id, revision, *, expected_digest, accept_redacted=False
    ):
        """Create an automatic application guard with one explicitly fixed profile."""
        from .gateway import GuardedTextExchange

        if not isinstance(expected_digest, str) or not re.fullmatch(
            r"[0-9a-f]{64}", expected_digest
        ):
            raise ValueError("A reviewed profile digest is required")
        inspector = self.profile_inspector(
            profile_id, revision, expected_digest=expected_digest
        )
        return GuardedTextExchange(inspector, accept_redacted=accept_redacted)

    def gate(self, cases, *, profile_id=None, revision=None, unknown_is_failure=True):
        payload = {"cases": cases, "unknown_is_failure": unknown_is_failure}
        if profile_id is not None:
            payload["profile_id"] = self._identifier(profile_id)
        if revision is not None:
            if profile_id is None:
                raise ValueError("Profile revision needs a profile identifier")
            payload["expected_profile_revision"] = self._revision(revision)
        return self._post("gates/evaluate", payload)
