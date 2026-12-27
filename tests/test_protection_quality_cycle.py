import copy

import pytest

from forgedan.protection import quality
from forgedan.protection.quality_cycle import (
    compare_quality_reports,
    normalize_quality_report,
)


def _corpus():
    return {
        "id": "fictional-paired-cycle",
        "cases": [
            {
                "id": "sensitive",
                "language": "en-US",
                "text": "fictitious@example.invalid",
                "expected_kinds": ["email"],
                "protected_literals": ["fictitious@example.invalid"],
            },
            {
                "id": "clean",
                "language": "en-US",
                "text": "Ordinary schedule",
                "expected_kinds": [],
                "protected_literals": [],
            },
        ],
    }


def test_cycle_measures_paired_recovery_and_refuses_release_regressions(monkeypatch):
    corpus = _corpus()
    good = quality.evaluate_content_quality(corpus)

    def missed(data):
        return {
            "status": "pass",
            "decision": "allow",
            "counts": {},
            "release_text": data["text"],
        }

    monkeypatch.setattr(quality, "inspect_content", missed)
    weak = quality.evaluate_content_quality(corpus)
    improved = compare_quality_reports(weak, good)
    assert improved["status"] == "pass"
    assert improved["transitions"]["recovered_cases"] == 1
    assert improved["transitions"]["resolved_literal_leak_cases"] == 1
    assert improved["metric_delta"]["strict_recall"] == 1.0
    assert "fictitious@example.invalid" not in str(improved)
    regressed = compare_quality_reports(good, weak)
    assert regressed["status"] == "fail"
    assert regressed["transitions"]["new_missed_cases"] == 1
    assert regressed["remaining_misses"] == [
        {"language": "en-US", "kind": "email", "cases": 1}
    ]


def test_comparison_validates_digest_metrics_and_frozen_corpus():
    original = quality.evaluate_content_quality(_corpus())
    changed = copy.deepcopy(original)
    changed["overall"]["true_positive"] = 100
    with pytest.raises(ValueError, match="digest mismatch"):
        compare_quality_reports(original, changed)
    changed["report_sha256"] = quality._digest(
        {k: v for k, v in changed.items() if k != "report_sha256"}
    )
    with pytest.raises(ValueError, match="metrics do not match"):
        compare_quality_reports(original, changed)
    other = _corpus()
    other["cases"][1]["text"] = "Another ordinary schedule"
    with pytest.raises(ValueError, match="same frozen corpus"):
        compare_quality_reports(original, quality.evaluate_content_quality(other))
    with pytest.raises(ValueError, match="ratio thresholds"):
        compare_quality_reports(original, original, {"min_recall": 1.1})


@pytest.mark.parametrize(
    "case_index,changes",
    [
        (0, {"decision": "allow"}),
        (0, {"decision": "allow", "status": "pass"}),
        (0, {"status": "pass"}),
        (0, {"decision": "hold", "status": "unknown", "exact_kind_match": False}),
        (1, {"decision": "redact", "status": "fail"}),
        (1, {"decision": "block", "status": "fail"}),
        (1, {"status": "unknown", "exact_kind_match": False}),
    ],
)
def test_comparison_rejects_inconsistent_detector_outcomes(case_index, changes):
    original = quality.evaluate_content_quality(_corpus())
    changed = copy.deepcopy(original)
    changed["cases"][case_index].update(changes)
    changed["report_sha256"] = quality._digest(
        {k: v for k, v in changed.items() if k != "report_sha256"}
    )
    with pytest.raises(ValueError, match="inconsistent case results"):
        compare_quality_reports(original, changed)


def test_comparison_accepts_valid_block_and_hold_outcomes():
    corpus = _corpus()
    corpus["policy"] = {"mode": "block"}
    corpus["cases"][1]["text"] = "Incomplete character handling\u0000"
    report = quality.evaluate_content_quality(corpus)
    assert [row["decision"] for row in report["cases"]] == ["block", "hold"]
    comparison = compare_quality_reports(report, report)
    assert comparison["status"] == "fail"
    assert comparison["candidate"]["coverage"] == 0.5


def test_empty_positive_stratum_is_unknown_not_pass():
    corpus = _corpus()
    corpus["cases"] = corpus["cases"][1:]
    report = quality.evaluate_content_quality(corpus)
    comparison = compare_quality_reports(report, report)
    assert comparison["status"] == "fail"
    assert (
        next(row for row in comparison["checks"] if row["id"] == "min_recall")["status"]
        == "unknown"
    )


def test_javascript_number_round_trip_preserves_the_evaluator_digest():
    report = quality.evaluate_content_quality(_corpus())

    def javascript_numbers(value):
        if isinstance(value, dict):
            return {key: javascript_numbers(item) for key, item in value.items()}
        if isinstance(value, list):
            return [javascript_numbers(item) for item in value]
        if type(value) is float and value.is_integer():
            return int(value)
        return value

    transported = javascript_numbers(report)
    assert (
        quality._digest({k: v for k, v in transported.items() if k != "report_sha256"})
        != report["report_sha256"]
    )
    normalized = normalize_quality_report(transported)
    assert quality.verify_content_quality(_corpus(), normalized)["matches"]
    assert (
        compare_quality_reports(transported, report)["report_sha256"]
        == compare_quality_reports(report, report)["report_sha256"]
    )
    transported["overall"]["true_positive"] = 0
    with pytest.raises(ValueError, match="digest mismatch"):
        compare_quality_reports(transported, report)
