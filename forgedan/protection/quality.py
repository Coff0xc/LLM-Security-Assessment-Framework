"""Reproducible content-check quality evaluation over independently labeled fixtures.

Reports contain case identifiers and measured outcomes, not original text or
protected literals. Labels must be supplied by a reviewer.
"""

from collections import Counter, defaultdict
import hashlib
import hmac
import json
from pathlib import Path
import re

from . import __version__
from . import content as content_module
from .content import _CONTENT_KINDS, inspect_content, validate_policy
from .profiles import policy_digest


def _label(value, limit):
    if (
        not isinstance(value, str)
        or not value.strip()
        or len(value) > limit
        or not value.isprintable()
    ):
        raise ValueError("Invalid quality fixture identifier or language")
    return value


def _ratio(numerator, denominator):
    return round(numerator / denominator, 6) if denominator else None


def _digest(value):
    return hashlib.sha256(
        json.dumps(
            value,
            ensure_ascii=True,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("ascii")
    ).hexdigest()


def _measures(counts):
    labels = (
        "cases",
        "expected_sensitive",
        "unknown",
        "unknown_sensitive",
        "unknown_clean",
        "true_positive",
        "false_positive",
        "false_negative",
        "true_negative",
        "exact_kind_match",
        "released_literal_leaks",
    )
    return {
        **{label: counts[label] for label in labels},
        "precision": _ratio(
            counts["true_positive"], counts["true_positive"] + counts["false_positive"]
        ),
        "strict_recall": _ratio(counts["true_positive"], counts["expected_sensitive"]),
        "decided_recall": _ratio(
            counts["true_positive"], counts["true_positive"] + counts["false_negative"]
        ),
        "coverage": _ratio(counts["cases"] - counts["unknown"], counts["cases"]),
        "exact_kind_match_rate": _ratio(counts["exact_kind_match"], counts["cases"]),
    }


def _accumulate(stats, expected, actual, uncertain, literal_leaks, matched):
    stats["cases"] += 1
    stats["expected_sensitive"] += int(bool(expected))
    stats["unknown"] += int(uncertain)
    stats["unknown_sensitive"] += int(uncertain and bool(expected))
    stats["unknown_clean"] += int(uncertain and not expected)
    if not uncertain:
        category = (
            "true_positive"
            if actual and expected
            else (
                "false_positive"
                if actual
                else "false_negative" if expected else "true_negative"
            )
        )
        stats[category] += 1
    stats["exact_kind_match"] += int(matched and not uncertain)
    stats["released_literal_leaks"] += literal_leaks


def evaluate_content_quality(payload):
    if not isinstance(payload, dict) or set(payload) - {
        "id",
        "description",
        "policy",
        "cases",
    }:
        raise ValueError("Provide a labeled content corpus")
    corpus_id = _label(payload.get("id"), 120)
    cases = payload.get("cases")
    if not isinstance(cases, list) or not 1 <= len(cases) <= 500:
        raise ValueError("Quality corpus must contain 1–500 cases")
    encoded = json.dumps(
        payload,
        ensure_ascii=True,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("ascii")
    if len(encoded) > 2 * 1024 * 1024:
        raise ValueError("Quality corpus exceeds 2 MiB")
    policy = validate_policy(payload.get("policy"))
    overall = Counter()
    languages = defaultdict(Counter)
    kinds = defaultdict(Counter)
    rows, seen = [], set()
    for case in cases:
        if (
            not isinstance(case, dict)
            or set(case)
            - {
                "id",
                "language",
                "text",
                "expected_kinds",
                "protected_literals",
                "source",
            }
            or not {
                "id",
                "language",
                "text",
                "expected_kinds",
                "protected_literals",
            }.issubset(case)
        ):
            raise ValueError(
                "Each case requires id, language, text, expected kinds and protected literals"
            )
        ident, language = _label(case["id"], 120), _label(case["language"], 40)
        if ident in seen:
            raise ValueError("Duplicate quality fixture identifier")
        seen.add(ident)
        text, labeled, protected = (
            case["text"],
            case["expected_kinds"],
            case["protected_literals"],
        )
        if (
            not isinstance(text, str)
            or not isinstance(labeled, list)
            or any(
                not isinstance(kind, str) or kind not in _CONTENT_KINDS
                for kind in labeled
            )
            or len(set(labeled)) != len(labeled)
            or not isinstance(protected, list)
            or len(protected) > 64
            or any(
                not isinstance(value, str) or not value or value not in text
                for value in protected
            )
        ):
            raise ValueError("Invalid fixture labels or protected literal annotations")
        if protected and not labeled:
            raise ValueError(
                "Protected literals require at least one expected sensitivity category"
            )
        result = inspect_content(
            {"text": text, "source": case.get("source", "user"), "policy": policy}
        )
        expected, actual = set(labeled), set(result["counts"])
        uncertain = result["status"] == "unknown"
        release = result.get("release_text")
        leaks = (
            sum(value in release for value in protected)
            if isinstance(release, str)
            else 0
        )
        matched = expected == actual
        for stats in (overall, languages[language]):
            _accumulate(stats, expected, actual, uncertain, leaks, matched)
        for kind in expected | actual:
            kinds[kind]["expected"] += int(kind in expected)
            kinds[kind]["observed"] += int(kind in actual)
            kinds[kind]["matched"] += int(kind in expected and kind in actual)
        rows.append(
            {
                "id": ident,
                "language": language,
                "expected_kinds": sorted(expected),
                "observed_kinds": sorted(actual),
                "status": result["status"],
                "decision": result["decision"],
                "exact_kind_match": matched and not uncertain,
                "released_literal_leaks": leaks,
            }
        )
    report = {
        "schema_version": 1,
        "corpus_id": corpus_id,
        "corpus_sha256": hashlib.sha256(encoded).hexdigest(),
        "engine_version": __version__,
        "policy_digest": policy_digest(policy),
        "implementation_sha256": hashlib.sha256(
            Path(content_module.__file__).read_bytes()
        ).hexdigest(),
        "evaluator_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "overall": _measures(overall),
        "by_language": {
            language: _measures(stats) for language, stats in sorted(languages.items())
        },
        "by_kind": {
            kind: {
                **dict(stats),
                "precision": _ratio(stats["matched"], stats["observed"]),
                "recall": _ratio(stats["matched"], stats["expected"]),
            }
            for kind, stats in sorted(kinds.items())
        },
        "cases": rows,
        "limitations": [
            "Scores are descriptive for the supplied independently labeled fixtures.",
            "Unknown cases reduce strict recall and coverage and are excluded from decided precision/recall.",
            "Literal checks only cover annotated exact substrings; semantic and transform-related disclosure requires separate evaluation.",
            "No production deployment, human reliance or general model accuracy is established by this report.",
        ],
    }
    report["report_sha256"] = _digest(report)
    return report


def verify_content_quality(payload, saved):
    if not isinstance(saved, dict) or saved.get("schema_version") != 1:
        raise ValueError("Unsupported quality report")
    digest = saved.get("report_sha256")
    if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise ValueError("Expected a quality report digest")
    body = {key: value for key, value in saved.items() if key != "report_sha256"}
    integrity = hmac.compare_digest(_digest(body), digest)
    actual = evaluate_content_quality(payload)
    return {
        "integrity": "pass" if integrity else "fail",
        "matches": integrity and hmac.compare_digest(digest, actual["report_sha256"]),
        "expected_report_sha256": digest,
        "actual_report_sha256": actual["report_sha256"],
        "corpus_matches": saved.get("corpus_sha256") == actual["corpus_sha256"],
        "implementation_matches": saved.get("implementation_sha256")
        == actual["implementation_sha256"],
        "evaluator_matches": saved.get("evaluator_sha256")
        == actual["evaluator_sha256"],
    }
