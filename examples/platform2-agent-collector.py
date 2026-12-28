"""Submit explicitly observed demonstration events to a pre-authorized platform source."""

import argparse
from hashlib import sha256
import json
import os

from forgedan.protection.client import ProtectionClient
from forgedan.protection.gateway import GuardedTextExchange


def require_env(name):
    value = os.environ.get(name)
    if not value:
        raise SystemExit("Missing environment variable: " + name)
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", default="http://127.0.0.1:8765")
    parser.add_argument("--project-id", required=True)
    parser.add_argument("--source-id", required=True)
    parser.add_argument("--task-id", required=True)
    parser.add_argument("--criterion-id", required=True)
    parser.add_argument("--session-id", required=True)
    parser.add_argument("--trace-id", required=True)
    parser.add_argument("--event-prefix", required=True)
    parser.add_argument("--verify-duplicate", action="store_true")
    args = parser.parse_args()
    client = ProtectionClient(args.origin)
    collector = client.event_collector(
        project_id=args.project_id,
        source_id=args.source_id,
        source_token=require_env("FORGEDAN_SOURCE_TOKEN"),
        task_id=args.task_id,
        session_id=args.session_id,
        trace_id=args.trace_id,
    )
    prefix = args.event_prefix
    span = prefix + "-model"
    events = [collector.task_started(prefix + "-start")]

    def synthetic_host_model(_):
        # Replace this synthetic callback with the application's real model call.
        with collector.observe_span(
            events,
            started_event_id=prefix + "-model-start",
            outcome_event_id=prefix + "-model-end",
            span_id=span,
            operation="model",
        ):
            return "Synthetic draft and agent assertion."

    # Local demo checks only. Production uses the approved application profile.
    result = GuardedTextExchange().run(
        "Prepare a synthetic draft", synthetic_host_model
    )
    events.append(
        collector.guard_review(
            prefix + "-input",
            stage="input",
            review=result["input_review"],
            span_id=span,
        )
    )
    if result["output_review"] is not None:
        events.append(
            collector.guard_review(
                prefix + "-output",
                stage="output",
                review=result["output_review"],
                span_id=span,
            )
        )
    if result["status"] == "released":
        # This is an explicit example agent assertion, not evidence of a CI pass.
        events.append(
            collector.claim(
                prefix + "-claim",
                criterion_id=args.criterion_id,
                asserted="completed",
                span_id=span,
            )
        )
        events.append(
            collector.artifact_observed(
                prefix + "-artifact",
                artifact_id=prefix + "-draft",
                sha256=sha256(result["response"].encode("utf-8")).hexdigest(),
                span_id=span,
            )
        )
    events.append(collector.task_ended(prefix + "-end"))
    receipt = collector.submit(events)
    print(json.dumps({"counts": receipt["counts"]}))
    if args.verify_duplicate:
        duplicate = collector.submit(events)
        print(json.dumps({"resubmission_counts": duplicate["counts"]}))


if __name__ == "__main__":
    main()
