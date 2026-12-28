"""HTTP workbench and application integration API for FORGEDAN."""

import base64
import binascii
import hmac
import ipaddress
import json
from pathlib import Path
import re
import secrets
import sqlite3
import sysconfig
import time
from urllib.parse import urlsplit

from flask import Flask, Response, g, jsonify, request, session
from werkzeug.exceptions import HTTPException

from . import __version__
from .assurance import collect_assurance, inspect_github, verify_assurance
from .content import inspect_artifact, inspect_content, validate_policy
from .core import compare_evaluations, demo_task, evaluate_task
from .feedback import FeedbackConflict, FeedbackNotFound, FeedbackRegistry
from .gates import evaluate_gate
from .github_events import (
    MAX_WEBHOOK_BYTES,
    WebhookSignatureError,
    parse_event,
    validate_webhook_secret,
)
from .github_registry import GitHubRegistry, GitHubReviewJobs
from .github_workflow import GitHubWorkflow
from .jsonio import strict_loads
from .memory import MemoryVault, MemoryConflict, MemoryNotFound
from .metrics import OperationalMetrics
from .profiles import (
    ProfileRegistry,
    ProfileConflict,
    ProfileNotFound,
    profile_reference,
)
from .quality_cycle import compare_quality_reports
from .storage import ReceiptStore, RevisionConflict
from .source_audit import audit_source, verify_source_audit
from .study import evaluate_study
from .workspace import DeveloperWorkspace
from ..platform2.http import EVENTS_PATH, register_platform
from ..platform2.store import PlatformNotFound, PlatformConflict, PlatformDenied

MAX_BODY = 28 * 1024 * 1024
MAX_CONTROL_BODY = 4 * 1024 * 1024
MAX_ARTIFACT = 20 * 1024 * 1024
LOOPBACK_HOSTS = ["localhost", "127.0.0.1", "[::1]"]
ID_PATTERN = re.compile(
    r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\Z"
)
TOKEN_PATTERN = re.compile(r"[!-~]{32,512}\Z")


def create_app(
    database,
    *,
    token=None,
    allowed_hosts=None,
    external_origin=None,
    history_limit=1000,
    memory_key=None,
    source_root=None,
    github_repositories=None,
    github_cache=None,
    github_integration=None,
    github_cache_factory=None,
    github_webhook_secret=None,
    feedback_key=None,
):
    if token is not None and (
        not isinstance(token, str) or not TOKEN_PATTERN.fullmatch(token)
    ):
        raise ValueError("Provide a bearer token of 32–512 visible ASCII characters")
    if not 1 <= history_limit <= 10000:
        raise ValueError("History limit must be between 1 and 10000")
    hosts = allowed_hosts or LOOPBACK_HOSTS
    if token is None and any(h not in LOOPBACK_HOSTS for h in hosts):
        raise ValueError("Non-loopback hosts require authentication")
    if external_origin:
        parsed = urlsplit(external_origin)
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.username
            or parsed.password
            or parsed.path not in ("", "/")
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("External origin must be an HTTPS origin")
        if token is None:
            raise ValueError("An external origin requires authentication")
        external_origin = parsed.scheme + "://" + parsed.netloc
    store = ReceiptStore(database, history_limit)
    db_path = Path(database).expanduser().resolve()
    vault = MemoryVault(
        db_path.with_name(db_path.stem + "-memory.sqlite3"), key=memory_key
    )
    profiles = ProfileRegistry(db_path.with_name(db_path.stem + "-profiles.sqlite3"))
    feedback = FeedbackRegistry(
        db_path.with_name(db_path.stem + "-feedback.sqlite3"), key=feedback_key
    )
    metrics = OperationalMetrics()
    github_registry = GitHubRegistry(
        db_path.with_name(db_path.stem + "-github.sqlite3")
    )
    workspace = DeveloperWorkspace(
        source_root, github_repositories, registry=github_registry
    )
    github_workflow = GitHubWorkflow(
        workspace,
        github_registry,
        github_cache or db_path.with_name(db_path.stem + "-github-cache"),
        integration=github_integration,
        cache_factory=github_cache_factory,
    )
    github_jobs = GitHubReviewJobs()
    webhook_secret = validate_webhook_secret(github_webhook_secret)
    app = Flask(__name__, static_folder="static", static_url_path="/static")
    app.config.update(
        SECRET_KEY=secrets.token_hex(32),
        MAX_CONTENT_LENGTH=MAX_BODY,
        MAX_FORM_MEMORY_SIZE=64 * 1024,
        MAX_FORM_PARTS=8,
        SESSION_COOKIE_NAME="forgedan_session",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Strict",
        SESSION_COOKIE_SECURE=bool(external_origin),
        TRUSTED_HOSTS=hosts,
        PROPAGATE_EXCEPTIONS=False,
    )
    app.json.ensure_ascii = False
    app.extensions["forgedan_receipts"] = store
    app.extensions["forgedan_memory"] = vault
    app.extensions["forgedan_profiles"] = profiles
    app.extensions["forgedan_feedback"] = feedback
    app.extensions["forgedan_github"] = github_workflow
    app.extensions["forgedan_metrics"] = metrics

    def error(message, code=400):
        return jsonify(error=message), code

    @app.before_request
    def require_authorization():
        g.request_started = time.monotonic()
        if request.path != "/api/v1/artifacts/inspect":
            request.max_content_length = MAX_CONTROL_BODY
        # Flask validates Host before routing. This check also applies to static routes.
        if token is None:
            try:
                is_local = ipaddress.ip_address(request.remote_addr or "").is_loopback
            except ValueError:
                is_local = False
            if not is_local:
                return error("Local mode only accepts loopback clients", 403)
        if not request.path.startswith("/api/") or request.path == "/api/v1/health":
            return None
        if request.path == "/api/v1/github/webhook" and request.method == "POST":
            # The GitHub sender uses a separate HMAC trust boundary; keep host
            # and loopback restrictions above, verify the exact bytes below.
            if not webhook_secret:
                return error("GitHub webhook is disabled", 404)
            request.max_content_length = MAX_WEBHOOK_BYTES
            return None
        if request.path == EVENTS_PATH and request.method == "POST":
            if (
                request.headers.get("Origin")
                or request.headers.get("Sec-Fetch-Site") == "cross-site"
            ):
                return error("Cross-origin event submission is not permitted", 403)
            if not request.headers.get("X-Forgedan-Source-Token"):
                return error("Source authorization required", 401)
            return None
        authorization = request.headers.get("Authorization", "")
        authenticated = False
        if token is not None:
            scheme, _, value = authorization.partition(" ")
            authenticated = scheme.lower() == "bearer" and hmac.compare_digest(
                value.encode("utf-8"), token.encode("utf-8")
            )
            if not authenticated:
                return error("Authorization required", 401)
        origin = request.headers.get("Origin")
        intended_origin = external_origin or request.host_url.rstrip("/")
        if (origin and origin != intended_origin) or request.headers.get(
            "Sec-Fetch-Site"
        ) == "cross-site":
            return error("Cross-origin requests are not permitted", 403)
        if request.method in ("POST", "PUT", "DELETE"):
            # Bearer-only clients do not need cookies. Browser requests still require the
            # session CSRF token, including browsers using a service bearer.
            if not (
                authenticated
                and not origin
                and not request.headers.get("Sec-Fetch-Site")
            ):
                csrf = session.get("csrf")
                supplied = request.headers.get("X-Forgedan-CSRF", "")
                if not csrf or not hmac.compare_digest(
                    csrf.encode(), supplied.encode("utf-8")
                ):
                    return error("Request session expired. Reload the workbench.", 403)
        return None

    @app.after_request
    def security_headers(response):
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; connect-src 'self'; object-src 'none'; "
            "base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
        )
        if external_origin:
            response.headers["Strict-Transport-Security"] = "max-age=31536000"
        if (
            request.path.startswith("/api/")
            and request.path
            not in ("/api/v1/health", "/api/v1/metrics", "/api/v1/metrics/prometheus")
            and hasattr(g, "request_started")
        ):
            elapsed = (time.monotonic() - g.request_started) * 1000
            metrics.request(
                request.endpoint or "unmatched", response.status_code, elapsed
            )
        return response

    @app.errorhandler(HTTPException)
    def http_error(exc):
        return error(exc.name, exc.code)

    @app.errorhandler(PlatformConflict)
    @app.errorhandler(RevisionConflict)
    @app.errorhandler(MemoryConflict)
    @app.errorhandler(ProfileConflict)
    @app.errorhandler(FeedbackConflict)
    def conflict(exc):
        return error(str(exc), 409)

    @app.errorhandler(WebhookSignatureError)
    def invalid_webhook(exc):
        return error(str(exc), 403)

    @app.errorhandler(PlatformDenied)
    def platform_denied(_exc):
        return error("Source or operation authorization denied", 403)

    @app.errorhandler(PlatformNotFound)
    @app.errorhandler(MemoryNotFound)
    @app.errorhandler(ProfileNotFound)
    @app.errorhandler(FeedbackNotFound)
    def missing_memory(exc):
        return error(str(exc), 404)

    @app.errorhandler(ValueError)
    def bad_input(exc):
        return error(str(exc)[:500])

    @app.errorhandler(RecursionError)
    def nested_input(_exc):
        return error("Input structure is too deeply nested")

    @app.errorhandler(sqlite3.OperationalError)
    def database_unavailable(_exc):
        return error("Local storage temporarily unavailable", 503)

    def body():
        if not request.is_json:
            raise ValueError("Content-Type application/json is required")
        result = strict_loads(request.get_data(cache=False))
        if not isinstance(result, dict):
            raise ValueError("Expected a JSON object")
        return result

    platform_github = register_platform(app, db_path, github_workflow, body)

    def pagination(maximum=1000):
        try:
            limit = int(request.args.get("limit", 100))
            offset = int(request.args.get("offset", 0))
        except (TypeError, ValueError):
            raise ValueError("Invalid pagination") from None
        if not 1 <= limit <= maximum or not 0 <= offset <= 10000:
            raise ValueError("Limit or offset outside supported range")
        return limit, offset

    @app.get("/")
    def index():
        return app.send_static_file("index.html")

    @app.get("/api/v1/health")
    def health():
        try:
            store.policy()
            profiles.list()
            vault.verify_configuration()
        except (sqlite3.Error, ValueError):
            return jsonify(status="unavailable"), 503
        return jsonify(
            status="ok",
            mode="authenticated" if token else "local",
            version=__version__,
            history_limit=history_limit,
            memory_encryption=vault.encryption,
        )

    @app.get("/api/v1/metrics")
    def operational_metrics():
        return jsonify(metrics.snapshot())

    @app.get("/api/v1/metrics/prometheus")
    def prometheus_metrics():
        return Response(
            metrics.prometheus(),
            content_type="text/plain; version=0.0.4; charset=utf-8",
        )

    @app.get("/api/v1/session")
    def session_info():
        if not session.get("csrf"):
            session["csrf"] = secrets.token_urlsafe(32)
        return jsonify(csrf_token=session["csrf"])

    @app.get("/api/v1/demo")
    def demo():
        return jsonify(demo_task())

    @app.get("/api/v1/openapi.json")
    def api_contract():
        root = Path(__file__).resolve().parents[2]
        candidates = [
            root / "docs" / "protection-openapi.json",
            root / "share" / "forgedan" / "protection" / "protection-openapi.json",
            Path(sysconfig.get_path("data"))
            / "share"
            / "forgedan"
            / "protection"
            / "protection-openapi.json",
        ]
        for path in candidates:
            if path.is_file():
                return jsonify(json.loads(path.read_text(encoding="utf-8")))
        return error("API contract resource unavailable", 503)

    @app.get("/api/v1/policy")
    def get_policy():
        return jsonify(store.policy())

    @app.put("/api/v1/policy")
    def put_policy():
        data = body()
        policy = data.get("policy")
        revision = data.get("expected_revision", data.get("revision"))
        if (
            not isinstance(policy, dict)
            or set(policy) != {"content"}
            or not isinstance(policy["content"], dict)
            or type(revision) is not int
            or revision < 0
        ):
            raise ValueError("Provide policy.content and expected_revision")
        return jsonify(
            store.set_policy({"content": validate_policy(policy["content"])}, revision)
        )

    @app.post("/api/v1/content/inspect")
    def content():
        data = body()
        if "policy" not in data:
            data["policy"] = store.policy()["policy"]["content"]
        result = inspect_content(data)
        metrics.decision("content", result["decision"])
        return jsonify(result)

    @app.post("/api/v1/artifacts/inspect")
    def artifact():
        data = body()
        name, encoded = data.get("name"), data.get("data_base64")
        if not isinstance(name, str) or not name or len(name) > 300:
            raise ValueError("A bounded file name is required")
        if not isinstance(encoded, str) or len(encoded) > ((MAX_ARTIFACT + 2) // 3) * 4:
            raise ValueError("File is larger than the supported limit")
        try:
            decoded = base64.b64decode(encoded, validate=True)
        except (ValueError, binascii.Error):
            raise ValueError("File data must be valid base64") from None
        if len(decoded) > MAX_ARTIFACT:
            raise ValueError("File is larger than the supported limit")
        policy = store.policy()["policy"]["content"]
        result = inspect_artifact(name, decoded, policy)
        metrics.decision("artifact", result["decision"])
        return jsonify(result)

    @app.post("/api/v1/tasks/evaluate")
    def task():
        result = evaluate_task(body())
        if request.args.get("retain", "true") != "false":
            result.update(store.append(result))
        metrics.decision("task", result["verdict"])
        return jsonify(result)

    @app.get("/api/v1/evaluations")
    def history():
        limit, offset = pagination()
        return jsonify(evaluations=store.list(limit, offset))

    @app.route("/api/v1/evaluations/<evaluation_id>", methods=["GET", "DELETE"])
    def detail(evaluation_id):
        if not ID_PATTERN.fullmatch(evaluation_id):
            return error("Receipt not found", 404)
        if request.method == "DELETE":
            if not store.delete(evaluation_id):
                return error("Receipt not found", 404)
            return jsonify(deleted=True)
        receipt = store.get(evaluation_id)
        return jsonify(receipt) if receipt else error("Receipt not found", 404)

    @app.post("/api/v1/evaluations/compare")
    def compare():
        data = body()
        receipts = []
        for key in ("baseline_id", "current_id"):
            ident = data.get(key)
            if not isinstance(ident, str) or not ID_PATTERN.fullmatch(ident):
                raise ValueError(f"Invalid {key}")
            receipt = store.get(ident)
            if receipt is None:
                return error("Receipt not found", 404)
            receipts.append(receipt)
        if receipts[0]["task_id"] != receipts[1]["task_id"]:
            raise ValueError("Compare receipts from the same task")
        return jsonify(compare_evaluations(*receipts))

    @app.post("/api/v1/study/evaluate")
    def study():
        return jsonify(evaluate_study(body()))

    @app.post("/api/v1/quality/compare")
    def compare_quality():
        data = body()
        if set(data) - {"baseline", "candidate", "thresholds"} or not {
            "baseline",
            "candidate",
        }.issubset(data):
            raise ValueError(
                "Provide two frozen quality reports and optional release thresholds"
            )
        return jsonify(
            compare_quality_reports(
                data["baseline"], data["candidate"], data.get("thresholds")
            )
        )

    @app.get("/api/v1/feedback/status")
    def feedback_status():
        return jsonify(feedback.summary())

    @app.route("/api/v1/feedback/cases", methods=["GET", "POST"])
    def feedback_cases():
        if request.method == "POST":
            return jsonify(feedback.submit(body()))
        limit, offset = pagination(100)
        return jsonify(
            cases=feedback.list_cases(
                request.args.get("split", "development"), limit=limit, offset=offset
            )
        )

    @app.post("/api/v1/feedback/cases/batch")
    def feedback_batch():
        data = body()
        if set(data) != {"cases"}:
            raise ValueError("Provide a list of explicitly retained labeled samples")
        return jsonify(cases=feedback.submit_batch(data["cases"]))

    @app.route("/api/v1/feedback/cases/<case_id>", methods=["GET", "PUT"])
    def feedback_case(case_id):
        if request.method == "GET":
            return jsonify(feedback.get_case(case_id))
        data = body()
        expected = data.pop("expected_revision", None)
        return jsonify(feedback.revise(case_id, expected, data))

    @app.post("/api/v1/feedback/cases/<case_id>/reveal")
    def feedback_reveal(case_id):
        data = body()
        if set(data) != {"include_text"} or data["include_text"] is not True:
            raise ValueError("Explicitly authorize viewing the retained sample")
        return jsonify(feedback.get_case(case_id, include_text=True))

    @app.post("/api/v1/feedback/cases/<case_id>/review")
    def feedback_review(case_id):
        data = body()
        if set(data) != {"expected_revision", "decision"}:
            raise ValueError(
                "Provide the current sample revision and reviewer decision"
            )
        return jsonify(
            feedback.review(case_id, data["expected_revision"], data["decision"])
        )

    @app.post("/api/v1/feedback/cases/<case_id>/revoke")
    def feedback_revoke(case_id):
        data = body()
        if set(data) != {"expected_revision"}:
            raise ValueError("Provide the current sample revision")
        return jsonify(feedback.revoke(case_id, data["expected_revision"]))

    @app.route("/api/v1/feedback/snapshots", methods=["GET", "POST"])
    def feedback_snapshots():
        if request.method == "POST":
            data = body()
            if set(data) - {"split", "policy", "case_ids"} or "split" not in data:
                raise ValueError(
                    "Select a dataset split and optional policy or approved case identifiers"
                )
            return jsonify(
                feedback.freeze(
                    data["split"],
                    policy=data.get("policy"),
                    case_ids=data.get("case_ids"),
                )
            )
        limit, offset = pagination(100)
        return jsonify(
            snapshots=feedback.list_snapshots(
                request.args.get("split", "development"), limit=limit, offset=offset
            )
        )

    @app.get("/api/v1/feedback/snapshots/<snapshot_id>")
    def feedback_snapshot(snapshot_id):
        return jsonify(feedback.get_snapshot(snapshot_id))

    @app.post("/api/v1/feedback/snapshots/<snapshot_id>/export")
    def feedback_export(snapshot_id):
        data = body()
        if set(data) != {"include_text"} or data["include_text"] is not True:
            raise ValueError("Explicitly authorize exporting the frozen sample text")
        return jsonify(feedback.export_snapshot(snapshot_id, include_text=True))

    @app.post("/api/v1/feedback/snapshots/<snapshot_id>/evaluate")
    def feedback_evaluate(snapshot_id):
        if body():
            raise ValueError("Evaluate an existing frozen snapshot")
        return jsonify(feedback.evaluate(snapshot_id))

    @app.post("/api/v1/feedback/snapshots/<snapshot_id>/import-run")
    def feedback_import_run(snapshot_id):
        data = body()
        if set(data) != {"report"}:
            raise ValueError(
                "Provide a prior minimized quality report for the same frozen snapshot"
            )
        return jsonify(feedback.import_run(snapshot_id, data["report"]))

    @app.get("/api/v1/feedback/snapshots/<snapshot_id>/runs")
    def feedback_runs(snapshot_id):
        limit, offset = pagination(100)
        return jsonify(runs=feedback.list_runs(snapshot_id, limit=limit, offset=offset))

    @app.get("/api/v1/feedback/snapshots/<snapshot_id>/runs/<run_id>")
    def feedback_run(snapshot_id, run_id):
        return jsonify(feedback.get_run(snapshot_id, run_id))

    @app.post("/api/v1/feedback/snapshots/<snapshot_id>/compare")
    def feedback_compare(snapshot_id):
        data = body()
        if set(data) - {"baseline_id", "candidate_id", "thresholds"} or not {
            "baseline_id",
            "candidate_id",
        }.issubset(data):
            raise ValueError("Select two evaluations of the same frozen dataset")
        baseline = feedback.get_run(snapshot_id, data["baseline_id"])["report"]
        candidate = feedback.get_run(snapshot_id, data["candidate_id"])["report"]
        return jsonify(
            compare_quality_reports(baseline, candidate, data.get("thresholds"))
        )

    @app.route("/api/v1/profiles", methods=["GET", "POST"])
    def profile_list():
        if request.method == "POST":
            return jsonify(profiles.create(body()))
        return jsonify(profiles=profiles.list())

    @app.route("/api/v1/profiles/<profile_id>", methods=["GET", "PUT", "DELETE"])
    def profile_detail(profile_id):
        if request.method == "GET":
            return jsonify(profiles.get(profile_id))
        if request.method == "PUT":
            data = body()
            expected = data.pop("expected_revision", None)
            return jsonify(profiles.update(profile_id, data, expected))
        try:
            revision = int(request.args.get("revision", ""))
        except ValueError:
            raise ValueError("Provide a current profile revision") from None
        return jsonify(profiles.delete(profile_id, revision))

    @app.get("/api/v1/profiles/<profile_id>/revisions")
    def profile_revisions(profile_id):
        return jsonify(revisions=profiles.revisions(profile_id))

    @app.post("/api/v1/profiles/<profile_id>/check")
    def profile_check(profile_id):
        data = body()
        revision = data.pop("expected_revision", None)
        if "policy" in data:
            raise ValueError("Profile checks use the saved policy")
        profile = profiles.get(profile_id, revision)
        result = inspect_content({**data, "policy": profile["policy"]})
        result["profile"] = profile_reference(profile)
        metrics.decision("profile", result["decision"])
        return jsonify(result)

    @app.post("/api/v1/gates/evaluate")
    def gate():
        data = body()
        identifier = data.pop("profile_id", None)
        revision = data.pop("expected_profile_revision", None)
        if identifier is None and revision is not None:
            raise ValueError("Profile revision requires profile_id")
        profile = profiles.get(identifier, revision) if identifier is not None else None
        policy = profile["policy"] if profile else store.policy()["policy"]["content"]
        result = evaluate_gate(
            data,
            content_policy=policy,
            profile=profile_reference(profile) if profile else None,
        )
        metrics.decision("gate", result["verdict"])
        return jsonify(result)

    @app.get("/api/v1/github/status")
    def github_status():
        return jsonify(workspace.github_status())

    @app.get("/api/v1/github/account")
    def github_account():
        return jsonify(github_workflow.account())

    @app.post("/api/v1/github/webhook")
    def github_webhook():
        raw = request.get_data(cache=False)
        event = parse_event(
            raw,
            request.headers.get("X-Hub-Signature-256"),
            request.headers.get("X-GitHub-Delivery"),
            request.headers.get("X-GitHub-Event"),
            webhook_secret,
            workspace,
        )
        if event is None:
            return (
                jsonify(
                    accepted=False,
                    reason="Event type or action is outside the inbox scope",
                ),
                202,
            )
        accepted = github_registry.record_event(event)
        # The v2 event/job transaction is independently idempotent. Retry the
        # projection even if the legacy inbox has already recorded the delivery.
        if event["event"] == "workflow_run":
            platform_github.project_delivery(event, strict_loads(raw))
        return jsonify(accepted=accepted, duplicate=not accepted), 202

    @app.get("/api/v1/github/events")
    def github_events():
        limit, offset = pagination(100)
        selected = request.args.get("repo")
        repo = workspace.require_repo(selected) if selected else None
        allowed = workspace.registered_repositories()
        events = [
            event
            for event in github_registry.events(repo, limit, offset)
            if event["repo"].casefold() in allowed
        ]
        return jsonify(configured=webhook_secret is not None, events=events)

    @app.route("/api/v1/github/repositories", methods=["GET", "POST"])
    def github_repositories_route():
        if request.method == "GET":
            return jsonify(github_workflow.repositories())
        data = body()
        if set(data) != {"repo"}:
            raise ValueError("Select one authenticated account repository")
        return jsonify(github_workflow.register(data["repo"]))

    @app.delete("/api/v1/github/repositories/<owner>/<name>")
    def github_disconnect(owner, name):
        result = github_workflow.disconnect(owner + "/" + name)
        platform_github.revoke_repository(result["repo"])
        return jsonify(result)

    @app.get("/api/v1/github/branches")
    def github_branches():
        return jsonify(github_workflow.branches(request.args.get("repo")))

    @app.get("/api/v1/github/pulls")
    def github_pulls():
        return jsonify(
            github_workflow.pulls(
                request.args.get("repo"), request.args.get("state", "open")
            )
        )

    def query_integer(key):
        raw = request.args.get(key, "")
        if not re.fullmatch(r"[1-9][0-9]{0,18}", raw):
            raise ValueError(f"Invalid {key}")
        return int(raw)

    @app.get("/api/v1/github/pull")
    def github_pull():
        return jsonify(
            github_workflow.pull(request.args.get("repo"), query_integer("number"))
        )

    @app.post("/api/v1/github/ai-safety-review")
    def github_ai_safety_review():
        data = body()
        github_workflow.validate_ai_safety_input(data)
        if data.get("async", False):
            return (
                jsonify(
                    github_jobs.submit(lambda: github_workflow.ai_safety_review(data))
                ),
                202,
            )
        return jsonify(github_workflow.ai_safety_review(data))

    @app.post("/api/v1/github/review")
    def github_review():
        data = body()
        github_workflow.validate_review_input(data)
        if data.get("async", False):
            return (
                jsonify(github_jobs.submit(lambda: github_workflow.review(data))),
                202,
            )
        return jsonify(github_workflow.review(data))

    @app.get("/api/v1/github/jobs/<job_id>")
    def github_job(job_id):
        if not ID_PATTERN.fullmatch(job_id):
            return error("Review job not found", 404)
        state = github_jobs.get(job_id)
        return (
            jsonify(state) if state else error("Review job not found or expired", 404)
        )

    @app.post("/api/v1/github/review/verify")
    def github_verify_review():
        data = body()
        if set(data) != {"report"}:
            raise ValueError("Provide a GitHub source comparison report")
        return jsonify(github_workflow.verify_review(data["report"]))

    @app.get("/api/v1/github/reviews")
    def github_review_history():
        limit, offset = pagination(100)
        return jsonify(reviews=github_registry.reviews(limit, offset))

    @app.route("/api/v1/github/reviews/<review_id>", methods=["GET", "DELETE"])
    def github_saved_review(review_id):
        if not ID_PATTERN.fullmatch(review_id):
            return error("Review receipt not found", 404)
        if request.method == "DELETE":
            if not github_registry.delete_review(review_id):
                return error("Review receipt not found", 404)
            return jsonify(id=review_id, deleted=True)
        result = github_registry.review(review_id)
        return jsonify(result) if result else error("Review receipt not found", 404)

    @app.get("/api/v1/github/artifacts")
    def github_artifacts():
        return jsonify(
            github_workflow.artifacts(request.args.get("repo"), query_integer("run_id"))
        )

    @app.post("/api/v1/github/artifact/import")
    def github_import_artifact():
        return jsonify(github_workflow.import_artifact(body()))

    @app.post("/api/v1/github/artifact/verify")
    def github_verify_artifact():
        return jsonify(github_workflow.verify_artifact(body()))

    @app.post("/api/v1/github/inspect")
    def github_inspect():
        data = body()
        if set(data) - {"repo", "ref"} or "repo" not in data:
            raise ValueError("Provide a configured repository and optional ref")
        repo = workspace.require_repo(data["repo"])
        return jsonify(inspect_github(repo, data.get("ref")))

    @app.get("/api/v1/source/status")
    def source_status():
        return jsonify(workspace.source_status())

    @app.post("/api/v1/source/audit")
    def source_audit():
        data = body()
        if set(data) - {"revision"}:
            raise ValueError("Only a local commit revision may be selected")
        return jsonify(
            audit_source(workspace.require_source(), revision=data.get("revision"))
        )

    @app.post("/api/v1/source/verify")
    def source_verify():
        data = body()
        if set(data) != {"report"}:
            raise ValueError("Provide an exported source report")
        return jsonify(verify_source_audit(data["report"], workspace.require_source()))

    @app.post("/api/v1/assurance/collect")
    def assurance_collect():
        data = body()
        if set(data) - {"repo", "revision"} or "repo" not in data:
            raise ValueError(
                "Provide a configured repository and optional local commit revision"
            )
        return jsonify(
            collect_assurance(workspace, data["repo"], data.get("revision", "HEAD"))
        )

    @app.post("/api/v1/assurance/verify")
    def assurance_verify():
        data = body()
        if set(data) != {"report"}:
            raise ValueError("Provide an exported linked assurance report")
        return jsonify(verify_assurance(data["report"], workspace))

    @app.route("/api/v1/memories", methods=["GET", "POST"])
    def memories():
        if request.method == "POST":
            return jsonify(vault.create(body()))
        return jsonify(memories=vault.list_metadata(*pagination(100)))

    @app.get("/api/v1/memories/audit")
    def memory_audit():
        return jsonify(events=vault.audit(*pagination(100)))

    @app.post("/api/v1/memories/retrieve")
    def retrieve_memory():
        result = vault.retrieve(body())
        metrics.decision("memory", "authorized" if result["authorized"] else "denied")
        return jsonify(result)

    @app.post("/api/v1/memories/<memory_id>/revoke")
    def revoke_memory(memory_id):
        data = body()
        return jsonify(vault.revoke(memory_id, data.get("expected_revision")))

    @app.route("/api/v1/memories/<memory_id>", methods=["PUT", "DELETE"])
    def memory_detail(memory_id):
        if request.method == "PUT":
            data = body()
            revision = data.pop("expected_revision", None)
            return jsonify(vault.update(memory_id, data, revision))
        try:
            revision = int(request.args.get("revision", ""))
        except ValueError:
            raise ValueError("Provide a current memory revision") from None
        return jsonify(vault.delete(memory_id, revision))

    return app
