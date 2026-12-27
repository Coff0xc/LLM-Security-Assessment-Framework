"""Focused regression checks for the research-only completeness diagnostic."""

from hashlib import sha256
import json

from research.protection.span_coverage import (
    _case_counts,
    _digest,
    evaluate_span_coverage,
)


def test_partial_overlap_counts_original_characters_once_and_repeated_annotations():
    counts, partition = _case_counts(
        "Abc Abc",
        ["Abc", "Abc"],
        {
            "decision": "redact",
            "release_text": "[A]bc [B]",
            "findings": [
                {"start": 0, "end": 1},
                {"start": 4, "end": 6},
                {"start": 5, "end": 7},
            ],
        },
    )
    assert partition == "released"
    assert counts["annotation_occurrences"] == 2
    assert counts["annotation_characters"] == 6
    assert counts["full_occurrences"] == counts["partial_occurrences"] == 1
    assert counts["covered_characters"] == 4
    assert (
        counts["uncovered_characters"] == counts["released_uncovered_characters"] == 2
    )


def test_withheld_content_counts_no_release_independently_of_detection():
    counts, partition = _case_counts(
        "abc def",
        ["abc", "def"],
        {
            "decision": "hold",
            "release_text": None,
            "findings": [{"start": 0, "end": 3}],
        },
    )
    assert partition == "withheld"
    assert counts["full_occurrences"] == counts["absent_occurrences"] == 1
    assert counts["uncovered_characters"] == 3
    assert counts["withheld_characters"] == 6
    assert counts["released_uncovered_characters"] == 0


def test_actual_content_review_report_is_minimized_and_digest_is_reproducible():
    literal = "sample-visitor@example.invalid"
    payload = {
        "id": "test-corpus",
        "policy": {"mode": "redact"},
        "cases": [
            {
                "id": "test-case",
                "language": "en-US",
                "text": f"The fictional contact is {literal}",
                "expected_kinds": ["email"],
                "protected_literals": [literal],
            }
        ],
    }
    raw = json.dumps(payload).encode("utf-8")
    report = evaluate_span_coverage(payload, sha256(raw).hexdigest())
    assert report == evaluate_span_coverage(payload, sha256(raw).hexdigest())
    overall = report["overall"]["all"]
    assert overall["full_occurrences"] == overall["annotation_occurrences"] == 1
    assert overall["covered_characters"] == len(literal)
    assert overall["released_uncovered_characters"] == 0
    saved = dict(report)
    assert saved.pop("report_sha256") == _digest(saved)
    assert literal not in json.dumps(report)
    assert "test-case" not in json.dumps(report)
