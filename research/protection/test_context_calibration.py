"""Offset alignment and confidence selection regression checks."""

import pytest

from research.protection import context_calibration as calibration
from research.protection import gliner2_context_study as capture


def test_complete_windows_preserve_original_unicode_offsets():
    text = "甲乙丙丁 戊己庚辛 壬癸"
    offsets = [(index, index + 1) for index, char in enumerate(text) if char != " "]
    ranges = capture.window_ranges(len(text), offsets, width=5, overlap=2)
    assert ranges[0][0] == 0 and ranges[-1][1] == len(text)
    assert all(
        left <= previous_end for (_, previous_end), (left, _) in zip(ranges, ranges[1:])
    )
    label = next(
        label
        for label in capture.TARGET_LABELS
        if capture.base.LABEL_TO_KIND[label] == "secret"
    )

    def predict(snippet):
        index = snippet.find("戊")
        return [(index, index + 1, label, 0.62)] if index >= 0 else []

    [span] = capture.combine_window_predictions(text, ranges, predict)
    assert text[span["start"] : span["end"]] == "戊"
    assert span["supporting_windows"] == span["covering_windows"] == 2
    assert span["confidence"] == 0.62


def test_window_validation_rejects_invalid_offsets_and_predictions():
    with pytest.raises(ValueError):
        capture.window_ranges(3, [(1, 2), (0, 1)])
    with pytest.raises(ValueError):
        capture.combine_window_predictions(
            "abc", [(0, 3)], lambda _: [(0, 4, capture.TARGET_LABELS[0], 0.5)]
        )


def test_confidence_filter_is_category_specific_and_fails_closed():
    original = {"a": {(0, 2, "email")}, "b": set(), "c": None}
    model = {
        "a": {
            "complete": True,
            "spans": [
                {"start": 2, "end": 4, "kind": "secret", "confidence": 0.4},
                {"start": 4, "end": 8, "kind": "government_id", "confidence": 0.4},
            ],
        },
        "b": {"complete": False, "spans": []},
        "c": {"complete": True, "spans": []},
    }
    assert calibration._fuse(
        original, model, {"secret": 0.35, "government_id": 0.5}
    ) == {
        "a": {(0, 2, "email"), (2, 4, "secret")},
        "b": None,
        "c": None,
    }


def test_selection_prioritizes_precision_coverage_and_clean_outcomes():
    def result(recall, precision, new_flags):
        return {
            "overall": {
                "strict_recall": recall,
                "precision": precision,
                "released_literal_leaks": 1,
            },
            "absolute_gate": {"precision": precision >= 0.95, "coverage": True},
            "new_clean_flags": new_flags,
            "spans": {"released_uncovered_characters": 3},
        }

    assert calibration._rank(result(0.7, 1, 0)) > calibration._rank(
        result(0.96, 0.95, 1)
    )
    assert calibration._rank(result(0.8, 1, 0)) > calibration._rank(result(0.7, 1, 0))
