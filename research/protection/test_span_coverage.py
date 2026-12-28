"""Focused regression checks for the research-only completeness diagnostic."""

from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

import pytest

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


@pytest.mark.parametrize(
    ("protected_literals", "expected_kinds", "policy", "returncode"),
    [
        (["sample@example.invalid"], ["email"], {"mode": "redact"}, 0),
        (["sample@example.invalid extra"], ["email"], {"mode": "redact"}, 1),
        (["sample@example.invalid extra"], ["email"], {"mode": "block"}, 0),
        ([], [], {"mode": "redact"}, 1),
    ],
)
def test_complete_release_gate_preserves_report(
    tmp_path, protected_literals, expected_kinds, policy, returncode
):
    corpus = tmp_path / "corpus.json"
    output = tmp_path / "report.json"
    text = "sample@example.invalid extra" if protected_literals else "ordinary note"
    corpus.write_text(
        json.dumps(
            {
                "id": "gate-test",
                "policy": policy,
                "cases": [
                    {
                        "id": "one",
                        "language": "en-US",
                        "text": text,
                        "expected_kinds": expected_kinds,
                        "protected_literals": protected_literals,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    script = Path(__file__).with_name("span_coverage.py")
    result = subprocess.run(
        [
            sys.executable,
            str(script),
            str(corpus),
            "--out",
            str(output),
            "--require-complete-release",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == returncode, result.stderr
    report = json.loads(output.read_text(encoding="utf-8"))
    counts = report["overall"]["all"]
    assert bool(counts["annotation_occurrences"]) == bool(protected_literals)
    assert bool(counts["released_uncovered_characters"]) == bool(
        returncode and protected_literals
    )
