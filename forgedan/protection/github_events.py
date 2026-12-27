"""Minimal, signature-verified GitHub webhook inbox; no automatic actions."""

from datetime import datetime, timezone
import hashlib
import hmac
import re

from .jsonio import strict_loads

MAX_WEBHOOK_BYTES = 1024 * 1024
_SIGNATURE = re.compile(r"sha256=[0-9a-f]{64}\Z")
_DELIVERY = re.compile(r"[A-Za-z0-9-]{16,80}\Z")
_SHA = re.compile(r"[0-9a-f]{40}\Z")
_ACTIONS = {
    "pull_request": {
        "opened",
        "closed",
        "reopened",
        "synchronize",
        "ready_for_review",
        "converted_to_draft",
        "edited",
    },
    "workflow_run": {"requested", "in_progress", "completed"},
    "check_run": {"created", "rerequested", "completed", "requested_action"},
    "push": {""},
    "ping": {""},
}
_STATUS = {
    "open",
    "closed",
    "queued",
    "in_progress",
    "completed",
    "requested",
    "waiting",
    "pending",
    "success",
    "failure",
    "cancelled",
    "timed_out",
    "action_required",
    "neutral",
    "skipped",
    "stale",
    "startup_failure",
}


class WebhookSignatureError(ValueError):
    pass


def validate_webhook_secret(secret):
    if secret is None:
        return None
    if not isinstance(secret, str) or not re.fullmatch(r"[!-~]{32,512}", secret):
        raise ValueError(
            "Use a random webhook secret of 32–512 visible ASCII characters"
        )
    return secret.encode("ascii")


def parse_event(raw, signature, delivery_id, event, secret, workspace):
    if not secret or not isinstance(raw, bytes) or len(raw) > MAX_WEBHOOK_BYTES:
        raise WebhookSignatureError("Webhook is not configured or payload is too large")
    if not isinstance(signature, str) or not _SIGNATURE.fullmatch(signature):
        raise WebhookSignatureError("Invalid webhook signature")
    expected = "sha256=" + hmac.new(secret, raw, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, signature):
        raise WebhookSignatureError("Invalid webhook signature")
    if not isinstance(delivery_id, str) or not _DELIVERY.fullmatch(delivery_id):
        raise ValueError("Invalid GitHub delivery identifier")
    if event not in _ACTIONS:
        return None
    payload = strict_loads(raw)
    if not isinstance(payload, dict) or not isinstance(payload.get("repository"), dict):
        raise ValueError("Webhook requires configured repository metadata")
    repository = payload["repository"]
    canonical = workspace.require_repo(repository.get("full_name"))
    stored = workspace.registry.get(canonical) if workspace.registry else None
    if stored is not None and stored["repository_id"] != repository.get("id"):
        raise ValueError(
            "Webhook repository identity differs from its registered identity"
        )
    action = payload.get("action", "")
    if not isinstance(action, str) or action not in _ACTIONS[event]:
        return None
    sha = resource_id = status = url = None
    repo_url = "https://github.com/" + canonical
    if event == "pull_request":
        packet = payload.get("pull_request")
        if not isinstance(packet, dict):
            raise ValueError("Invalid pull request delivery")
        head = packet.get("head")
        sha = head.get("sha") if isinstance(head, dict) else None
        resource_id = payload.get("number")
        status = packet.get("state")
        endpoint = "/pull/"
    elif event in ("workflow_run", "check_run"):
        packet = payload.get(event)
        if not isinstance(packet, dict):
            raise ValueError("Invalid GitHub check delivery")
        sha, resource_id = packet.get("head_sha"), packet.get("id")
        status = packet.get("conclusion") or packet.get("status")
        endpoint = "/actions/runs/" if event == "workflow_run" else None
    elif event == "push":
        sha = payload.get("after")
        endpoint = None
    else:
        endpoint = None
    if type(resource_id) is not int or not 1 <= resource_id <= 2**63 - 1:
        resource_id = None
    if not isinstance(sha, str) or not _SHA.fullmatch(sha) or sha == "0" * 40:
        sha = None
    if not isinstance(status, str) or status not in _STATUS:
        status = None
    if endpoint and resource_id is not None:
        url = repo_url + endpoint + str(resource_id)
    elif sha:
        url = repo_url + "/commit/" + sha
    return {
        "delivery_id": delivery_id,
        "repo": canonical,
        "event": event,
        "action": action,
        "sha": sha,
        "resource_id": resource_id,
        "status": status,
        "observed_at": datetime.now(timezone.utc).isoformat(),
        "html_url": url,
    }
