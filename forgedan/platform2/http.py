"""Read-only GitHub evidence collection and the versioned platform HTTP API."""

from datetime import datetime, timezone
import hashlib
import json
from threading import Lock

from flask import jsonify, request

from ..protection.workspace import normalize_repository
from .store import PlatformStore

PREFIX = "/api/v2/platform"
EVENTS_PATH = PREFIX + "/events/batch"


def database_path(path):
    return path.with_name(path.stem + "-platform2.sqlite3")


def _positive(value):
    if type(value) is not int or not 1 <= value <= 2**63 - 1:
        raise ValueError("Expected a positive numeric GitHub identifier")
    return value


def _fields(data, required, optional=()):
    if not set(required) <= data.keys() or set(data) - set(required) - set(optional):
        raise ValueError("Invalid request fields")


def _all_rows(list_method, *args):
    offset, size = 0, 200
    while True:
        rows = list_method(*args, limit=size, offset=offset)
        yield from rows
        if len(rows) < size:
            return
        offset += size


def _page():
    try:
        limit = int(request.args.get("limit", 100))
        offset = int(request.args.get("offset", 0))
    except (TypeError, ValueError):
        raise ValueError("Invalid pagination") from None
    if not 1 <= limit <= 200 or not 0 <= offset <= 2**31 - 1:
        raise ValueError("Invalid pagination range")
    return {"limit": limit, "offset": offset}


class PlatformGitHub:
    def __init__(self, store, workflow):
        self.store = store
        self.workflow = workflow
        # All API threads share this boundary for mutable repository registrations.
        # Network verification for creating a project source may finish outside it.
        self.authorization_lock = Lock()

    def repository(self, repo):
        canonical = self.workflow.workspace.require_repo(repo)
        result = self.workflow._identity_check(
            canonical, self.workflow.integration.repository(canonical)
        )
        meta = result.get("repository")
        if result.get("status") != "known" or not meta or meta.get("disabled"):
            raise ValueError("GitHub repository identity could not be verified")
        return meta

    def bind_repository_source(self, project_id, meta, name):
        with self.authorization_lock:
            canonical = self.workflow.workspace.require_repo(meta["full_name"])
            self.workflow._identity_check(canonical, {"repository": meta})
            return self.store.create_source(
                project_id,
                "github",
                name,
                repository_id=meta["id"],
                repo=meta["full_name"],
            )

    def register_repository(self, repo):
        with self.authorization_lock:
            return self.workflow.register(repo)

    def disconnect_repository(self, repo):
        canonical = normalize_repository(repo)
        with self.authorization_lock:
            if canonical.casefold() in self.workflow.workspace.repositories:
                raise ValueError(
                    "Startup-configured repository must be removed from the server configuration"
                )
            if self.workflow.registry.get(canonical) is None:
                raise ValueError("Repository registration not found")
            # Revoke current evaluation authority before deleting the registration.
            # If storage is temporarily unavailable, the removal can be retried.
            self.revoke_repository(canonical)
            return self.workflow.disconnect(canonical)

    def lookup(self, source, run_id, attempt=None):
        row, _ = self._lookup(source, run_id, attempt)
        return row

    def _lookup(self, source, run_id, attempt=None):
        if not source["active"] or source["kind"] != "github":
            raise ValueError("An active GitHub source is required")
        canonical = self.workflow.workspace.require_repo(source["repo"])
        result = self.workflow._identity_check(
            canonical,
            self.workflow.integration.workflow_run(
                canonical, _positive(run_id), attempt
            ),
        )
        repository, run = result.get("repository"), result.get("run")
        if (
            result.get("status") != "known"
            or not repository
            or not run
            or repository["id"] != source["repository_id"]
            or repository.get("disabled")
        ):
            raise ValueError("GitHub run identity or access could not be verified")
        source_time = run.get("updated_at") or None
        return {
            "repo": repository["full_name"],
            "repository_id": repository["id"],
            "sha": run["head_sha"],
            "run_id": run["id"],
            "attempt": run["attempt"],
            "status": run["status"],
            "conclusion": run["conclusion"],
            "observed_at": source_time or datetime.now(timezone.utc).isoformat(),
        }, source_time

    @staticmethod
    def observation(task_id, row, *, delivery_id=None):
        attributes = {
            key: row[key]
            for key in (
                "repository_id",
                "sha",
                "run_id",
                "attempt",
                "status",
                "conclusion",
            )
        }
        fingerprint = hashlib.sha256(
            json.dumps(
                (
                    {"task_id": task_id, "delivery_id": delivery_id}
                    if delivery_id
                    else {
                        "task_id": task_id,
                        "attributes": attributes,
                        "observed_at": row.get("observed_at"),
                    }
                ),
                sort_keys=True,
                separators=(",", ":"),
            ).encode()
        ).hexdigest()
        event = {
            "source_event_id": "ci-" + fingerprint,
            "task_id": task_id,
            "event_type": "ci.observed",
            "attributes": attributes,
        }
        if row.get("observed_at"):
            event["occurred_at"] = row["observed_at"]
        return event

    def sync_task(self, project_id, task_id):
        task = self.store.get_task(project_id, task_id)["task"]
        sources = {
            source["repository_id"]: source
            for source in _all_rows(self.store.list_sources, project_id)
            if source["kind"] == "github" and source["active"]
        }
        observations, errors, seen = [], [], set()
        for criterion in task["criteria"]:
            key = (
                criterion["repository_id"],
                criterion["run_id"],
                criterion["attempt"],
            )
            if key in seen:
                continue
            seen.add(key)
            source = sources.get(criterion["repository_id"])
            try:
                if not source:
                    raise ValueError("Active repository source is unavailable")
                row, source_time = self._lookup(
                    source, criterion["run_id"], criterion["attempt"]
                )
                # Local collection time is suitable for display. Only the source's
                # own time is part of the persistent event identity and digest.
                projection = {**row, "observed_at": source_time}
                result = self.store.ingest_trusted(
                    project_id,
                    source["source_id"],
                    [self.observation(task_id, projection)],
                )
                observations.append({"source_id": source["source_id"], **row, **result})
            except ValueError as exc:
                errors.append(
                    {"criterion_id": criterion["criterion_id"], "error": str(exc)[:200]}
                )
        return {"observations": observations, "errors": errors}

    def project_delivery(self, event, payload):
        if (
            event["event"] != "workflow_run"
            or not event["resource_id"]
            or not event["sha"]
        ):
            return
        packet, repository = payload["workflow_run"], payload["repository"]
        attempt, repository_id = packet.get("run_attempt"), repository.get("id")
        if (
            type(attempt) is not int
            or attempt < 1
            or type(repository_id) is not int
            or repository_id < 1
        ):
            return
        if packet.get("status") not in {
            "queued",
            "in_progress",
            "completed",
            "requested",
            "waiting",
            "pending",
        }:
            return
        row = {
            "repository_id": repository_id,
            "sha": event["sha"],
            "run_id": event["resource_id"],
            "attempt": attempt,
            "status": packet["status"],
            "conclusion": packet.get("conclusion"),
            "observed_at": packet.get("updated_at"),
        }
        for project in _all_rows(self.store.list_projects):
            project_id = project["project_id"]
            sources = [
                s
                for s in _all_rows(self.store.list_sources, project_id)
                if s["active"]
                and s["kind"] == "github"
                and s["repository_id"] == repository_id
                and s["repo"].casefold() == event["repo"].casefold()
            ]
            if not sources:
                continue
            for task in _all_rows(self.store.list_tasks, project_id):
                if not any(
                    c["repository_id"] == repository_id and c["run_id"] == row["run_id"]
                    for c in task["criteria"]
                ):
                    continue
                for source in sources:
                    result = self.store.ingest_trusted(
                        project_id,
                        source["source_id"],
                        [
                            self.observation(
                                task["task_id"], row, delivery_id=event["delivery_id"]
                            )
                        ],
                    )
                    if result["counts"].get("rejected") or result["counts"].get(
                        "conflict"
                    ):
                        raise ValueError("GitHub observation could not be recorded")

    def revoke_repository(self, repo):
        for project in _all_rows(self.store.list_projects):
            project_id = project["project_id"]
            for source in _all_rows(self.store.list_sources, project_id):
                if (
                    source["active"]
                    and source["kind"] == "github"
                    and source["repo"].casefold() == repo.casefold()
                ):
                    self.store.revoke_source(project_id, source["source_id"])


def register_platform(app, path, workflow, body):
    store = PlatformStore(database_path(path))
    github = PlatformGitHub(store, workflow)
    allowed_repositories = workflow.workspace.registered_repositories()
    # A repository removed from startup configuration must cease authorizing
    # new platform evaluations even when the previous process stopped first.
    for existing_project in _all_rows(store.list_projects):
        existing_id = existing_project["project_id"]
        for existing_source in _all_rows(store.list_sources, existing_id):
            if (
                existing_source["kind"] == "github"
                and existing_source["active"]
                and existing_source["repo"].casefold() not in allowed_repositories
            ):
                store.revoke_source(existing_id, existing_source["source_id"])
    app.extensions["forgedan_platform2"] = store
    app.extensions["forgedan_platform2_github"] = github
    projects = PREFIX + "/projects"
    project = projects + "/<project_id>"
    sources = project + "/sources"
    tasks = project + "/tasks"
    jobs = project + "/jobs"

    @app.route(projects, methods=["GET", "POST"])
    def platform_projects():
        if request.method == "GET":
            return jsonify(projects=store.list_projects(**_page()))
        data = body()
        _fields(data, {"name"})
        return jsonify(store.create_project(data["name"])), 201

    @app.route(sources, methods=["GET", "POST"])
    def platform_sources(project_id):
        if request.method == "GET":
            return jsonify(sources=store.list_sources(project_id, **_page()))
        data = body()
        if data.get("kind") == "github":
            _fields(data, {"kind", "repo"}, {"name"})
            meta = github.repository(data["repo"])
            source = github.bind_repository_source(
                project_id,
                meta,
                data.get("name", meta["full_name"]),
            )
        else:
            _fields(data, {"kind", "name"})
            if data["kind"] != "agent":
                raise ValueError("Unsupported source kind")
            source = store.create_source(project_id, "agent", data["name"])
        return jsonify(source), 201

    @app.post(sources + "/<source_id>/revoke")
    def platform_revoke_source(project_id, source_id):
        return jsonify(store.revoke_source(project_id, source_id))

    @app.post(sources + "/<source_id>/ci")
    def platform_lookup_ci(project_id, source_id):
        data = body()
        _fields(data, {"run_id"}, {"attempt"})
        return jsonify(
            github.lookup(
                store.get_source(project_id, source_id),
                data["run_id"],
                data.get("attempt"),
            )
        )

    @app.route(tasks, methods=["GET", "POST"])
    def platform_tasks(project_id):
        if request.method == "GET":
            return jsonify(tasks=store.list_tasks(project_id, **_page()))
        data = body()
        _fields(data, {"title", "criteria"})
        return (
            jsonify(store.create_task(project_id, data["title"], data["criteria"])),
            201,
        )

    @app.get(tasks + "/<task_id>")
    def platform_task(project_id, task_id):
        return jsonify(store.get_task(project_id, task_id))

    @app.post(tasks + "/<task_id>/sync-ci")
    def platform_sync_ci(project_id, task_id):
        _fields(body(), set())
        return jsonify(github.sync_task(project_id, task_id)), 202

    @app.get(jobs)
    def platform_jobs(project_id):
        return jsonify(jobs=store.list_jobs(project_id, **_page()))

    @app.get(jobs + "/<job_id>")
    def platform_job(project_id, job_id):
        return jsonify(store.get_job(project_id, job_id))

    @app.post(EVENTS_PATH)
    def platform_event_batch():
        data = body()
        _fields(data, {"project_id", "source_id", "events"})
        return jsonify(
            store.ingest_batch(
                data["project_id"],
                data["source_id"],
                request.headers.get("X-Forgedan-Source-Token", ""),
                data["events"],
            )
        )

    return github
