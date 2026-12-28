"""Explicit, metadata-only event submission for an authorized host application."""

from contextlib import contextmanager
from datetime import datetime, timezone
import re

from .client import ProtectionError

_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}")
_DIGEST = re.compile(r"[0-9a-f]{64}")
_TOKEN = re.compile(r"[!-~]{32,512}")
_EVENT_TYPES = {
    "task.started": frozenset(),
    "task.ended": frozenset(),
    "agent.claim": frozenset(("criterion_id", "asserted")),
    "agent.span": frozenset(("operation", "status")),
    "artifact.observed": frozenset(("artifact_id", "sha256")),
    "guard.decision.recorded": frozenset(("stage", "decision", "coverage_complete")),
}
_ENVELOPE_KEYS = frozenset(
    (
        "schema_version",
        "source_event_id",
        "event_type",
        "occurred_at",
        "task_id",
        "session_id",
        "trace_id",
        "span_id",
        "attributes",
    )
)
_STATUSES = ("accepted", "duplicate", "conflict", "rejected")


def _identifier(value):
    if not isinstance(value, str) or not _IDENTIFIER.fullmatch(value):
        raise ValueError("Provide a valid platform metadata identifier")
    return value


def _token(value):
    if not isinstance(value, str) or not _TOKEN.fullmatch(value):
        raise ValueError("Provide the authorized platform source token")
    return value


def _timestamp(value):
    if value is None:
        return datetime.now(timezone.utc).isoformat()
    if not isinstance(value, str) or not value or len(value) > 48:
        raise ValueError("Provide a timezone-qualified platform event timestamp")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise ValueError()
        return parsed.astimezone(timezone.utc).isoformat()
    except (ValueError, OverflowError) as exc:
        raise ValueError(
            "Provide a timezone-qualified platform event timestamp"
        ) from exc


def _choice(value, options):
    if not isinstance(value, str) or value not in options:
        raise ValueError("Invalid platform event attribute")


def _attributes(event_type, value):
    if (
        not isinstance(event_type, str)
        or event_type not in _EVENT_TYPES
        or not isinstance(value, dict)
        or value.keys() != _EVENT_TYPES[event_type]
    ):
        raise ValueError("Invalid or unsupported platform event attributes")
    if event_type == "agent.claim":
        _identifier(value["criterion_id"])
        _choice(value["asserted"], ("completed", "failed"))
    elif event_type == "agent.span":
        _choice(value["operation"], ("model", "tool", "test", "other"))
        _choice(value["status"], ("started", "completed", "failed", "unknown"))
    elif event_type == "artifact.observed":
        _identifier(value["artifact_id"])
        if not isinstance(value["sha256"], str) or not _DIGEST.fullmatch(
            value["sha256"]
        ):
            raise ValueError("Provide an artifact SHA-256 digest")
    elif event_type == "guard.decision.recorded":
        _choice(value["stage"], ("input", "output"))
        _choice(value["decision"], ("allow", "redact", "block", "hold"))
        if type(value["coverage_complete"]) is not bool:
            raise ValueError("Provide a boolean coverage flag")
    return dict(value)


class PlatformEventCollector:
    """Construct allowlisted metadata and submit explicitly to one source.

    Each event has a caller-supplied stable ID. Timestamps are fixed when the
    application constructs events, so explicitly resending a saved batch
    after uncertain transport does not create a new event identity.
    """

    def __init__(
        self,
        submit_batch,
        *,
        project_id,
        source_id,
        source_token,
        task_id,
        session_id=None,
        trace_id=None,
    ):
        self._submit_batch = submit_batch
        self._project_id = _identifier(project_id)
        self._source_id = _identifier(source_id)
        self._token = _token(source_token)
        self._task_id = _identifier(task_id)
        self._session_id = _identifier(session_id) if session_id is not None else None
        self._trace_id = _identifier(trace_id) if trace_id is not None else None

    def _event(self, event_id, event_type, attrs, occurred_at=None, span_id=None):
        value = {
            "schema_version": 1,
            "source_event_id": _identifier(event_id),
            "task_id": self._task_id,
            "event_type": event_type,
            "occurred_at": _timestamp(occurred_at),
            "attributes": _attributes(event_type, attrs),
        }
        for key, item in (
            ("session_id", self._session_id),
            ("trace_id", self._trace_id),
            ("span_id", span_id),
        ):
            if item is not None:
                value[key] = _identifier(item)
        return self._validate(value)

    def _validate(self, value):
        if (
            not isinstance(value, dict)
            or set(value) - _ENVELOPE_KEYS
            or type(value.get("schema_version", 1)) is not int
            or value.get("schema_version", 1) != 1
            or value.get("task_id") != self._task_id
            or value.get("session_id") != self._session_id
            or value.get("trace_id") != self._trace_id
            or value.get("occurred_at") is None
        ):
            raise ValueError("Invalid platform event or collector context")
        event_type = value.get("event_type")
        attributes = _attributes(event_type, value.get("attributes"))
        result = {
            "schema_version": 1,
            "source_event_id": _identifier(value.get("source_event_id")),
            "event_type": event_type,
            "occurred_at": _timestamp(value["occurred_at"]),
            "task_id": self._task_id,
            "attributes": attributes,
        }
        for key in ("session_id", "trace_id", "span_id"):
            if key in value:
                result[key] = _identifier(value[key])
        if ("span_id" in result and "trace_id" not in result) or (
            event_type == "agent.span"
            and ("span_id" not in result or "trace_id" not in result)
        ):
            raise ValueError("A span requires explicit trace and span identifiers")
        return result

    def task_started(self, event_id, *, occurred_at=None):
        return self._event(event_id, "task.started", {}, occurred_at)

    def task_ended(self, event_id, *, occurred_at=None):
        return self._event(event_id, "task.ended", {}, occurred_at)

    def claim(
        self, event_id, *, criterion_id, asserted, occurred_at=None, span_id=None
    ):
        """Record what an agent asserts, keeping it distinct from observed evidence."""
        return self._event(
            event_id,
            "agent.claim",
            {"criterion_id": criterion_id, "asserted": asserted},
            occurred_at,
            span_id,
        )

    def span(self, event_id, *, span_id, operation, status, occurred_at=None):
        """Report a host-observed execution step without transmitting its content."""
        return self._event(
            event_id,
            "agent.span",
            {"operation": operation, "status": status},
            occurred_at,
            span_id,
        )

    @contextmanager
    def observe_span(
        self, events, *, started_event_id, outcome_event_id, span_id, operation
    ):
        """Record a caller-selected operation's actual local start and outcome.

        Completion means the wrapped code returned normally. External effects
        require their own verified evidence. No network requests occur here.
        """
        if not isinstance(events, list) or _identifier(started_event_id) == _identifier(
            outcome_event_id
        ):
            raise ValueError(
                "Provide an event list and distinct stable event identifiers"
            )
        events.append(
            self.span(
                started_event_id, span_id=span_id, operation=operation, status="started"
            )
        )
        status = "unknown"
        try:
            yield
            status = "completed"
        except Exception:
            status = "failed"
            raise
        finally:
            events.append(
                self.span(
                    outcome_event_id,
                    span_id=span_id,
                    operation=operation,
                    status=status,
                )
            )

    def artifact_observed(
        self, event_id, *, artifact_id, sha256, occurred_at=None, span_id=None
    ):
        """Supply a digest calculated by the authorized host; never read files."""
        return self._event(
            event_id,
            "artifact.observed",
            {"artifact_id": artifact_id, "sha256": sha256},
            occurred_at,
            span_id,
        )

    def guard_decision(
        self,
        event_id,
        *,
        stage,
        decision,
        coverage_complete,
        occurred_at=None,
        span_id=None,
    ):
        return self._event(
            event_id,
            "guard.decision.recorded",
            {
                "stage": stage,
                "decision": decision,
                "coverage_complete": coverage_complete,
            },
            occurred_at,
            span_id,
        )

    def guard_review(self, event_id, *, stage, review, occurred_at=None, span_id=None):
        """Extract only an actual content review's decision and coverage flag."""
        if not isinstance(review, dict):
            raise ValueError("Provide the actual guard review")
        coverage = review.get("coverage")
        return self.guard_decision(
            event_id,
            stage=stage,
            decision=review.get("decision"),
            coverage_complete=isinstance(coverage, dict)
            and coverage.get("complete") is True,
            occurred_at=occurred_at,
            span_id=span_id,
        )

    def submit(self, events):
        """Submit an explicitly chosen batch. Never automatically retry a transmission."""
        if not isinstance(events, list) or not 1 <= len(events) <= 100:
            raise ValueError("Provide between 1 and 100 platform events")
        prepared = [self._validate(event) for event in events]
        response = self._submit_batch(
            {
                "project_id": self._project_id,
                "source_id": self._source_id,
                "events": prepared,
            },
            self._token,
        )
        if not isinstance(response, dict):
            raise ProtectionError("Invalid platform event receipt")
        items, counts = response.get("items"), response.get("counts")
        if (
            not isinstance(items, list)
            or len(items) != len(prepared)
            or not isinstance(counts, dict)
            or set(counts) != set(_STATUSES)
        ):
            raise ProtectionError("Invalid platform event receipt")
        actual = dict.fromkeys(_STATUSES, 0)
        for event, item in zip(prepared, items):
            if (
                not isinstance(item, dict)
                or set(item)
                - {"source_event_id", "status", "event_id", "job_id", "error"}
                or item.get("source_event_id") != event["source_event_id"]
                or not isinstance(item.get("status"), str)
                or item["status"] not in actual
                or (
                    item.get("error") is not None and not isinstance(item["error"], str)
                )
                or (isinstance(item.get("error"), str) and self._token in item["error"])
            ):
                raise ProtectionError("Invalid platform event receipt item")
            for key in ("event_id", "job_id"):
                if item.get(key) is not None:
                    try:
                        _identifier(item[key])
                    except ValueError as exc:
                        raise ProtectionError(
                            "Invalid platform event receipt identifier"
                        ) from exc
            actual[item["status"]] += 1
        if any(
            type(counts[key]) is not int or counts[key] != actual[key] for key in actual
        ):
            raise ProtectionError("Inconsistent platform event receipt counts")
        return {"items": items, "counts": counts}
