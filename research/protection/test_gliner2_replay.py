"""Contract test for same-process GLiNER2 replay receipts."""

from research.protection.gliner2_replay import make_receipt


def test_replay_receipt_binds_real_review_counts_and_driver_digest():
    first = {
        "source_sha256": {"research_adapter": "adapter"},
        "checkpoint": {"model_fingerprint": "model"},
        "corpus_sha256": "corpus",
        "configuration": {"threshold": 0.5},
        "outcome_sha256": "same",
        "report_sha256": "first-report",
        "model_inference_timing": {"review_count": 10},
    }
    replay = {
        **first,
        "report_sha256": "second-report",
        "model_inference_timing": {"review_count": 10},
    }
    result = make_receipt(first, replay, "driver")
    assert result["outcome_matches"]
    assert (
        result["first_model_review_count"] == result["replay_model_review_count"] == 10
    )
    assert result["replay_driver_sha256"] == "driver"
    replay["outcome_sha256"] = "different"
    assert not make_receipt(first, replay, "driver")["outcome_matches"]
