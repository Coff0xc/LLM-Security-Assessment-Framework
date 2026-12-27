"""Paired release evaluation over a fixed, human-labeled content corpus."""

from collections import Counter, defaultdict
import hmac
import re

from .content import _CONTENT_KINDS
from .quality import _accumulate, _digest, _measures, _ratio

_SHA = re.compile(r"[0-9a-f]{64}\Z")
_RATIOS = ("strict_recall", "precision", "coverage", "exact_kind_match_rate")
_THRESHOLDS = {
    "min_recall": 0.9,
    "min_precision": 0.95,
    "min_coverage": 0.95,
    "max_literal_leaks": 0,
    "max_new_missed_cases": 0,
    "max_new_clean_false_positives": 0,
}
_REPORT_LIMITATIONS = [
    "Scores are descriptive for the supplied independently labeled fixtures.",
    "Unknown cases reduce strict recall and coverage and are excluded from decided precision/recall.",
    "Literal checks only cover annotated exact substrings; semantic and transform-related disclosure requires separate evaluation.",
    "No production deployment, human reliance or general model accuracy is established by this report.",
]


def normalize_quality_report(report):
    """Restore the evaluator's typed ratios after a JavaScript JSON round trip.

    JSON has one number representation in JavaScript. Preserve integer counts
    and every other field exactly; only evaluator-defined ratios can be 0.0/1.0.
    """
    if not isinstance(report, dict):
        return report
    result = dict(report)

    def metrics(value, names):
        if not isinstance(value, dict):
            return value
        return {
            key: (
                float(item)
                if key in names and type(item) is int and item in (0, 1)
                else item
            )
            for key, item in value.items()
        }

    ratio_fields = (*_RATIOS, "decided_recall")
    if "overall" in result:
        result["overall"] = metrics(result["overall"], ratio_fields)
    for name, fields in (
        ("by_language", ratio_fields),
        ("by_kind", ("precision", "recall")),
    ):
        if isinstance(result.get(name), dict):
            result[name] = {
                key: metrics(value, fields) for key, value in result[name].items()
            }
    return result


def _review_report(report):
    report = normalize_quality_report(report)
    if (
        not isinstance(report, dict)
        or set(report)
        != {
            "schema_version",
            "corpus_id",
            "corpus_sha256",
            "engine_version",
            "policy_digest",
            "implementation_sha256",
            "evaluator_sha256",
            "overall",
            "by_language",
            "by_kind",
            "cases",
            "limitations",
            "report_sha256",
        }
        or type(report.get("schema_version")) is not int
        or report["schema_version"] != 1
    ):
        raise ValueError("Use a content quality report with schema version 1")
    if (
        not isinstance(report["corpus_id"], str)
        or not 1 <= len(report["corpus_id"]) <= 120
        or not isinstance(report["engine_version"], str)
        or not re.fullmatch(
            r"[0-9]+\.[0-9]+\.[0-9]+(?:[A-Za-z0-9.-]{0,20})?", report["engine_version"]
        )
    ):
        raise ValueError("Quality report contains invalid corpus or engine identity")
    if report["limitations"] != _REPORT_LIMITATIONS:
        raise ValueError("Quality report contains invalid scope information")
    for field in (
        "report_sha256",
        "corpus_sha256",
        "policy_digest",
        "implementation_sha256",
        "evaluator_sha256",
    ):
        value = report.get(field)
        if not isinstance(value, str) or not _SHA.fullmatch(value):
            raise ValueError("Quality report is missing a SHA-256 fingerprint")
    if not hmac.compare_digest(
        _digest({k: v for k, v in report.items() if k != "report_sha256"}),
        report["report_sha256"],
    ):
        raise ValueError("Quality report digest mismatch")
    cases = report.get("cases")
    if not isinstance(cases, list) or not 1 <= len(cases) <= 500:
        raise ValueError("Quality report has an invalid case inventory")
    rows, overall = {}, Counter()
    languages, kinds = defaultdict(Counter), defaultdict(Counter)
    for row in cases:
        if not isinstance(row, dict) or set(row) != {
            "id",
            "language",
            "expected_kinds",
            "observed_kinds",
            "status",
            "decision",
            "exact_kind_match",
            "released_literal_leaks",
        }:
            raise ValueError("Quality report has an invalid case result")
        ident, language = row["id"], row["language"]
        if (
            not isinstance(ident, str)
            or not ident
            or len(ident) > 120
            or ident in rows
            or not isinstance(language, str)
            or not language
            or len(language) > 40
        ):
            raise ValueError("Quality report has invalid or duplicate case identity")
        for name in ("expected_kinds", "observed_kinds"):
            values = row[name]
            if (
                not isinstance(values, list)
                or any(
                    not isinstance(value, str) or value not in _CONTENT_KINDS
                    for value in values
                )
                or len(values) != len(set(values))
            ):
                raise ValueError("Quality report has invalid sensitivity categories")
        expected, observed = set(row["expected_kinds"]), set(row["observed_kinds"])
        unknown = row["status"] == "unknown"
        leaks = row["released_literal_leaks"]
        matched = expected == observed and not unknown
        valid_outcome = (
            (row["decision"] == "allow" and row["status"] == "pass" and not observed)
            or (
                row["decision"] in ("redact", "block")
                and row["status"] == "fail"
                and bool(observed)
            )
            or (
                row["decision"] == "hold"
                and row["status"] == "unknown"
                and not observed
            )
        )
        if (
            not valid_outcome
            or type(row["exact_kind_match"]) is not bool
            or row["exact_kind_match"] != matched
            or type(leaks) is not int
            or not 0 <= leaks <= 64
            or (leaks and row["decision"] in ("block", "hold"))
        ):
            raise ValueError("Quality report contains inconsistent case results")
        _accumulate(overall, expected, observed, unknown, leaks, matched)
        _accumulate(languages[language], expected, observed, unknown, leaks, matched)
        for kind in expected | observed:
            kinds[kind]["expected"] += int(kind in expected)
            kinds[kind]["observed"] += int(kind in observed)
            kinds[kind]["matched"] += int(kind in expected and kind in observed)
        rows[ident] = row
    by_kind = {
        kind: {
            **dict(stats),
            "precision": _ratio(stats["matched"], stats["observed"]),
            "recall": _ratio(stats["matched"], stats["expected"]),
        }
        for kind, stats in kinds.items()
    }
    if (
        report.get("overall") != _measures(overall)
        or report.get("by_language")
        != {language: _measures(stats) for language, stats in languages.items()}
        or report.get("by_kind") != by_kind
    ):
        raise ValueError("Quality report metrics do not match its case inventory")
    return rows


def _thresholds(value):
    if value is None:
        value = {}
    if not isinstance(value, dict) or set(value) - set(_THRESHOLDS):
        raise ValueError("Invalid quality release thresholds")
    result = {**_THRESHOLDS, **value}
    for name, item in result.items():
        if name.startswith("min_"):
            if type(item) not in (int, float) or not 0 <= item <= 1:
                raise ValueError(
                    "Quality ratio thresholds must be between zero and one"
                )
        elif type(item) is not int or not 0 <= item <= 32000:
            raise ValueError(
                "Quality count thresholds must be bounded nonnegative integers"
            )
    return result


def _case_misses(row):
    expected = set(row["expected_kinds"])
    return (
        expected
        if row["status"] == "unknown"
        else expected - set(row["observed_kinds"])
    )


def compare_quality_reports(baseline, candidate, thresholds=None):
    """Require the same labels, policy and evaluator before comparing two releases."""
    baseline, candidate = normalize_quality_report(baseline), normalize_quality_report(
        candidate
    )
    before, after = _review_report(baseline), _review_report(candidate)
    if (
        any(
            baseline.get(field) != candidate.get(field)
            for field in (
                "corpus_id",
                "corpus_sha256",
                "policy_digest",
                "evaluator_sha256",
            )
        )
        or before.keys() != after.keys()
    ):
        raise ValueError(
            "Compare reports from the same frozen corpus, policy and evaluator"
        )
    delta_counts = Counter()
    priority = Counter()
    changes = []
    for ident in sorted(before):
        old, new = before[ident], after[ident]
        if (
            old["language"] != new["language"]
            or old["expected_kinds"] != new["expected_kinds"]
        ):
            raise ValueError("Expected labels or case language changed between reports")
        previous_misses, current_misses = _case_misses(old), _case_misses(new)
        new_misses = current_misses - previous_misses
        recovered = previous_misses - current_misses
        clean = not new["expected_kinds"]
        new_fp = (
            clean
            and bool(new["observed_kinds"])
            and new["status"] != "unknown"
            and (old["status"] == "unknown" or not old["observed_kinds"])
        )
        new_unknown = new["status"] == "unknown" and old["status"] != "unknown"
        leak_delta = new["released_literal_leaks"] - old["released_literal_leaks"]
        delta_counts["new_missed_cases"] += bool(new_misses)
        delta_counts["recovered_cases"] += bool(recovered)
        delta_counts["new_clean_false_positives"] += bool(new_fp)
        delta_counts["new_unknown_cases"] += new_unknown
        delta_counts["new_literal_leak_cases"] += leak_delta > 0
        delta_counts["resolved_literal_leak_cases"] += leak_delta < 0
        for kind in current_misses:
            priority[(new["language"], kind)] += 1
        if old != new:
            changes.append(
                {
                    "id": ident,
                    "language": new["language"],
                    "new_missed_kinds": sorted(new_misses),
                    "recovered_kinds": sorted(recovered),
                    "new_clean_false_positive": bool(new_fp),
                    "new_unknown": new_unknown,
                    "literal_leak_delta": leak_delta,
                }
            )

    limits = _thresholds(thresholds)
    metrics = candidate["overall"]
    measured = {
        "min_recall": metrics["strict_recall"],
        "min_precision": metrics["precision"],
        "min_coverage": metrics["coverage"],
        "max_literal_leaks": metrics["released_literal_leaks"],
        "max_new_missed_cases": delta_counts["new_missed_cases"],
        "max_new_clean_false_positives": delta_counts["new_clean_false_positives"],
    }
    checks = []
    for name, limit in limits.items():
        actual = measured[name]
        passed = actual is not None and (
            actual >= limit if name.startswith("min_") else actual <= limit
        )
        checks.append(
            {
                "id": name,
                "required": limit,
                "actual": actual,
                "status": "pass" if passed else "unknown" if actual is None else "fail",
            }
        )
    report = {
        "schema_version": 1,
        "kind": "content_quality_cycle",
        "corpus_id": candidate["corpus_id"],
        "corpus_sha256": candidate["corpus_sha256"],
        "baseline_report_sha256": baseline["report_sha256"],
        "candidate_report_sha256": candidate["report_sha256"],
        "baseline_implementation_sha256": baseline["implementation_sha256"],
        "candidate_implementation_sha256": candidate["implementation_sha256"],
        "baseline": baseline["overall"],
        "candidate": metrics,
        "metric_delta": {
            name: (
                None
                if metrics[name] is None or baseline["overall"][name] is None
                else round(metrics[name] - baseline["overall"][name], 6)
            )
            for name in _RATIOS
        },
        "transitions": dict(delta_counts),
        "case_changes": changes,
        "remaining_misses": [
            {"language": lang, "kind": kind, "cases": count}
            for (lang, kind), count in sorted(
                priority.items(), key=lambda item: (-item[1], item[0])
            )
        ],
        "thresholds": limits,
        "checks": checks,
        "status": (
            "pass" if all(check["status"] == "pass" for check in checks) else "fail"
        ),
        "limitations": [
            "The comparison measures a frozen labeled sample. A digest identifies report content; independent attestation requires separate publisher evidence.",
            "A previously inspected holdout must be treated as a regression corpus for subsequent tuning.",
        ],
    }
    report["report_sha256"] = _digest(report)
    return report
