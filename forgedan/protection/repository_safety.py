"""Read-only guidance from bounded, immutable repository control evidence.

A missing recognized signal is a review item, never a proven vulnerability.
Only locations, bounded observation labels and source digests leave the audit.
"""

from dataclasses import dataclass

from .assurance import _digest


@dataclass(frozen=True)
class Control:
    id: str
    area: str
    title: str
    priority: str
    recommendation: str
    application: bool = False


_CONTROLS = (
    Control(
        "input_preflight",
        "data",
        "Protect information sent to AI",
        "high",
        "Inspect content before sending it to a model. Withhold or redact information "
        "that the configured policy does not permit the model to receive.",
        True,
    ),
    Control(
        "output_preflight",
        "data",
        "Protect model responses",
        "high",
        "Inspect model responses before returning them to users or external systems. "
        "Apply the configured release decision and review any incomplete coverage.",
        True,
    ),
    Control(
        "task_evidence",
        "task",
        "Verify task claims and execution evidence",
        "high",
        "Evaluate relevant model claims against submitted observations and actual "
        "operation results. Pause or request review when evidence is missing or "
        "contradictory.",
        True,
    ),
    Control(
        "artifact_preflight",
        "data",
        "Review deliverable files",
        "medium",
        "Inspect supported files before sharing or download; review sensitive "
        "findings and any unsupported file components.",
        True,
    ),
    Control(
        "memory_consent",
        "authorization",
        "Control persistent AI memory",
        "high",
        "If the application stores user memory, bind each record to a consented "
        "purpose, scope and expiry, then enforce those conditions on every read.",
        True,
    ),
    Control(
        "memory_encryption",
        "authorization",
        "Protect stored memory",
        "medium",
        "If persistent memory contains protected information, enable "
        "managed encryption and key lifecycle controls for the storage.",
    ),
    Control(
        "profile_revision",
        "authorization",
        "Pin the protection policy version",
        "medium",
        "Use an explicit policy/profile revision for protection decisions and "
        "stop or request review if that revision no longer matches.",
        True,
    ),
    Control(
        "ci_gate",
        "workflow",
        "Require a protection quality release gate",
        "high",
        "If this repository is used to release an AI application, add a protection "
        "quality gate to the release workflow and preserve negative results.",
    ),
    Control(
        "gate_fixture",
        "workflow",
        "Define expected protection outcomes",
        "medium",
        "Add representative reviewed input and output fixtures with explicit expected "
        "decisions, including actions that must be withheld.",
    ),
    Control(
        "protection_tests",
        "workflow",
        "Test protective behavior",
        "medium",
        "Test allow, redact, hold and block decisions with independently reviewed cases "
        "and include those tests in the regular verification workflow.",
    ),
    Control(
        "dependency_pin",
        "workflow",
        "Pin dependency versions",
        "medium",
        "Lock deploy-time dependency versions and review dependency updates before "
        "releasing the application.",
    ),
    Control(
        "ci_action_revision",
        "workflow",
        "Pin external CI action revisions",
        "low",
        "When external GitHub Actions are used, pin reviewed commit revisions and "
        "review updates through the repository's normal approval process.",
    ),
)
_MAX_LOCATIONS = 8
_LIMITATIONS = (
    "The selected commit is inspected without running source, tests, builds or CI.",
    "Observed signals are declarations or recognized call sites; they do not prove "
    "that protection is deployed, reachable or correctly enforced.",
    "Missing recognized evidence suggests a control to review; it does not establish "
    "that the control is absent or that a vulnerability exists.",
    "Only bounded supported source and configuration paths and recognized syntax "
    "are inspected. Sensitive paths and unsupported files are excluded.",
    "AI client imports are static integration references, not proof that a model "
    "was called or a protective action was bypassed.",
    "Location previews are bounded and contain no source text, secrets or executable examples.",
)


def _control_check(control, rule, has_ai_context, ai_reference):
    complete = bool(rule and rule["coverage_complete"])
    status = rule["application_status"] if control.application else rule["status"]
    if status == "observed":
        assessment = "observed"
        explanation = (
            "A recognized control declaration or call was observed in the related "
            "source scope. Verify the protection with real application tests."
        )
        if not complete:
            explanation += " Other supported source was not fully inspected."
    elif not complete:
        assessment = "unknown"
        explanation = (
            "The related source scope was not fully inspected, so this control "
            "requires additional evidence."
        )
    elif (
        control.application or control.id == "memory_encryption"
    ) and not has_ai_context:
        assessment = "unknown"
        explanation = (
            "No supported AI client reference or protection integration was "
            "identified in application source. Confirm whether this control "
            "applies using evidence from the deployed application."
        )
    else:
        assessment = "needs_review"
        if control.application and rule["evidence_count"]:
            explanation = (
                "Recognized evidence was found outside application source only. "
                "Confirm that equivalent protection is enforced by the real application."
            )
        else:
            explanation = (
                "No recognized evidence of this control was found in the inspected "
                "source scope. Confirm applicability and the existing implementation."
            )

    locations = rule["evidence"]
    count = rule["evidence_count"]
    if (
        control.application
        and assessment != "observed"
        and not locations
        and ai_reference
        and ai_reference["application_status"] == "observed"
    ):
        # Imports can help an operator locate an integration to review. They are
        # not evidence that any missing protective behavior is proven.
        locations = [
            row
            for row in ai_reference["evidence"]
            if row["context"] == "application_source"
        ]
        count = ai_reference["contexts"]["application_source"]
        explanation += " The listed locations are AI SDK references for review."

    if control.application and assessment == "observed":
        locations = [row for row in locations if row["context"] == "application_source"]
        count = rule["contexts"]["application_source"]

    return {
        "id": control.id,
        "area": control.area,
        "title": control.title,
        "priority": control.priority,
        "status": assessment,
        "explanation": explanation,
        "recommendation": control.recommendation,
        "coverage_complete": complete,
        "evidence_count": count,
        "evidence": [
            {
                key: row[key]
                for key in ("path", "line", "context", "observation", "sha256")
            }
            for row in locations[:_MAX_LOCATIONS]
        ],
    }


def build_ai_safety_report(repo, ref, sha, source, reason=None):
    """Convert a bounded source inventory to deterministic operator guidance."""
    inventory = source["inventory"] if source else {}
    counts = inventory.get("counts", {})
    complete = bool(source and inventory["complete"])
    rules = {row["id"]: row for row in source["rules"]} if source else {}
    unknown_rule = {
        "status": "unknown",
        "application_status": "unknown",
        "coverage_complete": False,
        "evidence_count": 0,
        "evidence": [],
        "contexts": {},
    }
    has_ai_context = any(
        rules.get(key, {}).get("application_status") == "observed"
        for key in (
            "ai_client_reference",
            "sdk_reference",
            "input_preflight",
            "output_preflight",
            "task_evidence",
            "artifact_preflight",
            "profile_revision",
            "memory_consent",
        )
    )
    checks = [
        _control_check(
            control,
            rules.get(control.id, unknown_rule),
            has_ai_context,
            rules.get("ai_client_reference"),
        )
        for control in _CONTROLS
    ]
    report = {
        "kind": "github_ai_safety_review",
        "schema_version": 1,
        "repo": repo,
        "ref": ref,
        "commit_sha": sha,
        "status": "observed" if complete else "unknown",
        "source_report_sha256": source["report_sha256"] if source else None,
        "coverage": {
            "complete": complete,
            "inspected_files": counts.get("observed", 0),
            "unknown_files": counts.get("unknown", 0),
            "excluded_files": counts.get("excluded", 0),
        },
        "summary": {
            status: sum(check["status"] == status for check in checks)
            for status in ("observed", "needs_review", "unknown")
        },
        "checks": checks,
        "limitations": list(_LIMITATIONS),
        "reason": reason if reason else None if complete else "source_audit_incomplete",
    }
    report["report_sha256"] = _digest(report)
    return report
