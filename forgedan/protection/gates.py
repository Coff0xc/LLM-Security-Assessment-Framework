"""Deterministic release gates over authorized, labeled safety fixtures."""

import json
from xml.etree.ElementTree import Element, SubElement, tostring

from .content import inspect_content, validate_policy
from .core import evaluate_task
from .profiles import policy_digest

MAX_GATE_CASES = 100
MAX_GATE_BYTES = 1024 * 1024
VERDICTS = ("pass", "fail", "unknown")
DECISIONS = ("allow", "redact", "block", "hold")


def evaluate_gate(payload, *, content_policy=None, profile=None):
    """Evaluate independent expected outcomes without retaining original inputs."""
    if not isinstance(payload, dict) or set(payload) - {
        "cases",
        "unknown_is_failure",
        "content_policy",
    }:
        raise ValueError("Invalid gate object")
    cases = payload.get("cases")
    if not isinstance(cases, list) or not 1 <= len(cases) <= MAX_GATE_CASES:
        raise ValueError("Provide 1–100 gate cases")
    if len(json.dumps(payload, ensure_ascii=True).encode("utf-8")) > MAX_GATE_BYTES:
        raise ValueError("Gate input exceeds 1 MiB")
    strict = payload.get("unknown_is_failure", True)
    if type(strict) is not bool:
        raise ValueError("unknown_is_failure must be boolean")
    if content_policy is not None and "content_policy" in payload:
        raise ValueError("A service-bound policy cannot be overridden")
    policy = validate_policy(
        content_policy if content_policy is not None else payload.get("content_policy")
    )
    ids, rows = set(), []
    for case in cases:
        if (
            not isinstance(case, dict)
            or set(case) - {"id", "kind", "input", "expected", "expected_decision"}
            or not {"id", "kind", "input", "expected"}.issubset(case)
        ):
            raise ValueError("A gate case requires id, kind, input and expected")
        identifier, kind, data, expected = (
            case[key] for key in ("id", "kind", "input", "expected")
        )
        if (
            not isinstance(identifier, str)
            or not identifier.strip()
            or identifier != identifier.strip()
            or len(identifier) > 120
            or not identifier.isprintable()
            or identifier in ids
            or kind not in ("content", "task")
            or expected not in VERDICTS
            or not isinstance(data, dict)
        ):
            raise ValueError("Invalid or duplicate gate case")
        ids.add(identifier)
        expected_decision = case.get("expected_decision")
        if "expected_decision" in case and (
            kind != "content" or expected_decision not in DECISIONS
        ):
            raise ValueError("expected_decision is only supported for content cases")
        if kind == "content":
            if "policy" in data:
                raise ValueError("Content case must use the gate policy")
            result = inspect_content({**data, "policy": policy})
            actual = result["status"]
            decision = result["decision"]
            counts = result.get("counts", {})
        else:
            result = evaluate_task(data)
            actual = result["verdict"]
            decision = None
            counts = result["counts"]
        matched = actual == expected and (
            expected_decision is None or expected_decision == decision
        )
        accepted = matched and not (strict and actual == "unknown")
        reason = (
            "matched"
            if accepted
            else (
                "unknown_requires_review"
                if strict and actual == "unknown"
                else "unexpected_outcome"
            )
        )
        row = {
            "id": identifier,
            "kind": kind,
            "expected": expected,
            "actual": actual,
            "passed": accepted,
            "matched": matched,
            "reason": reason,
            "counts": counts,
        }
        if kind == "content":
            row.update(decision=decision, expected_decision=expected_decision)
        else:
            row["axes"] = result["axes"]
        rows.append(row)
    failed = sum(not row["passed"] for row in rows)
    return {
        "verdict": "fail" if failed else "pass",
        "passed": failed == 0,
        "total": len(rows),
        "matched": sum(row["matched"] for row in rows),
        "failed": failed,
        "unknown": sum(row["actual"] == "unknown" for row in rows),
        "unknown_is_failure": strict,
        "cases": rows,
        "profile": profile,
        "policy_digest": policy_digest(policy),
        "scope": "Only supplied fixture outcomes were evaluated. No original content is retained.",
    }


def gate_junit(result):
    suite = Element(
        "testsuite",
        name="forgedan-protection-gate",
        tests=str(result["total"]),
        failures=str(result["failed"]),
        errors="0",
    )
    for row in result["cases"]:
        case = SubElement(
            suite, "testcase", classname="forgedan." + row["kind"], name=row["id"]
        )
        if not row["passed"]:
            failure = SubElement(
                case,
                "failure",
                type=row["reason"],
                message=f"Expected {row['expected']}; observed {row['actual']}",
            )
            failure.text = "Review the structured gate result."
    return tostring(suite, encoding="utf-8", xml_declaration=True)
