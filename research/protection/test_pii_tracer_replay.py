"""Check independent model invocations and same-loaded replay receipts."""

import pytest

from research.protection import pii_tracer_eval as tracer, pii_tracer_replay as replay


def test_replay_invokes_model_again_with_empty_prediction_and_timing_caches():
    predictor = tracer.LocalPredictor.__new__(tracer.LocalPredictor)
    predictor.raw_cache = {}
    predictor.raw_times = []
    predictor.manifest = {"model_fingerprint": "fixture"}
    predictor.runtime = {"device": "cpu"}
    predictor.load_seconds = 1
    calls = []
    text = "synthetic private phrase"
    literal = "private phrase"
    corpus = {
        "id": "replay-fixture",
        "policy": {"mode": "redact"},
        "cases": [
            {
                "id": "case-1",
                "language": "en",
                "text": text,
                "expected_kinds": ["secret"],
                "protected_literals": [literal],
            }
        ],
    }

    def extract(value):
        assert not predictor.raw_cache and not predictor.raw_times
        calls.append(value)
        return (
            [
                {
                    "start": value.index(literal),
                    "end": len(value),
                    "label": "secret",
                    "kind": "secret",
                    "confidence": 0.8,
                }
            ],
            3,
            0.9,
        )

    predictor._extract = extract
    first, second = replay.fresh_replay(
        corpus, "fixture", predictor, ("candidate", "union"), 4, {}
    )
    assert calls == [text, text]
    assert len(predictor.raw_cache) == len(predictor.raw_times) == 1
    assert first["outcome_sha256"] == second["outcome_sha256"]
    first["report_sha256"] = replay.shared.canonical_digest(first)
    second["report_sha256"] = replay.shared.canonical_digest(second)
    receipt = replay.receipt_builder.make_receipt(first, second, "driver")
    assert receipt["scope"] == "research_same_loaded_model_fresh_prediction_cache"
    assert (
        receipt["first_model_review_count"] == receipt["replay_model_review_count"] == 1
    )
    assert receipt["outcome_matches"]


def test_replay_rejects_prepopulated_prediction_or_timing_cache():
    predictor = tracer.LocalPredictor.__new__(tracer.LocalPredictor)
    predictor.raw_cache = {"fixture": {"spans": []}}
    predictor.raw_times = []
    with pytest.raises(ValueError, match="unused local predictor"):
        replay.fresh_replay({}, "fixture", predictor, ("candidate",), 4, {})
    predictor.raw_cache.clear()
    predictor.raw_times.append(0.1)
    with pytest.raises(ValueError, match="unused local predictor"):
        replay.fresh_replay({}, "fixture", predictor, ("candidate",), 4, {})
