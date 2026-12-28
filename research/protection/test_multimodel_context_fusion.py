"""Check category complementarity and complete-review enforcement."""

from research.protection.multimodel_context_fusion import _combine


def test_combination_preserves_fixed_categories_and_fails_closed():
    baseline = {"a": {(0, 3, "email")}, "b": set(), "c": set()}
    gliner = {
        "a": {
            "complete": True,
            "spans": [
                {"start": 4, "end": 8, "kind": "government_id", "confidence": 0.7},
                {"start": 9, "end": 11, "kind": "secret", "confidence": 0.99},
                {"start": 12, "end": 15, "kind": "government_id", "confidence": 0.4},
            ],
        },
        "b": {"complete": False, "spans": []},
        "c": {"complete": True, "spans": []},
    }
    tracer = {
        "a": {
            "complete": True,
            "spans": [
                {"start": 16, "end": 60, "kind": "secret"},
                {"start": 61, "end": 66, "kind": None},
                {"start": 67, "end": 73, "kind": "personal_field"},
            ],
        },
        "b": {"complete": True, "spans": []},
        "c": {"complete": False, "spans": []},
    }
    assert _combine(baseline, gliner, tracer, 0.65, ("secret",)) == {
        "a": {(0, 3, "email"), (4, 8, "government_id"), (16, 60, "secret")},
        "b": None,
        "c": None,
    }
