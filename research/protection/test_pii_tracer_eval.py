"""PII-Tracer research adapter tests requiring no checkpoint or network."""

import json
from types import SimpleNamespace

import pytest

from research.protection import pii_tracer_eval as tracer


def span(start, end, label, score=0.8):
    return SimpleNamespace(start=start, end=end, label=label, score=score)


def test_raw_vendor_offsets_and_coarse_taxonomy():
    text = "例a b例a b"
    predictions = tracer.validated_predictions(
        text,
        [span(0, 4, "account_number"), span(4, 8, "secret"), span(4, 8, "secret", 0.9)],
    )
    assert predictions == [
        {
            "start": 0,
            "end": 4,
            "label": "account_number",
            "kind": None,
            "confidence": 0.8,
        },
        {"start": 4, "end": 8, "label": "secret", "kind": "secret", "confidence": 0.9},
    ]
    assert tracer.mapped_spans(predictions) == [(4, 8, "secret")]
    assert text not in json.dumps(predictions, ensure_ascii=False)


@pytest.mark.parametrize(
    "candidate",
    [
        span(False, 2, "secret"),
        span(0, 4, "secret"),
        span(1, 1, "secret"),
        span(0, 2, "government_id"),
        span(0, 2, "secret", float("nan")),
        span(0, 2, "secret", 1.1),
    ],
)
def test_malformed_vendor_spans_fail_closed(candidate):
    with pytest.raises(ValueError):
        tracer.validated_predictions("abc", [candidate])


def test_no_taxonomy_inference_for_coarse_labels():
    assert tracer.LABEL_TO_KIND["account_number"] is None
    assert tracer.LABEL_TO_KIND["private_url"] is None
    assert tracer.LABEL_TO_KIND["other_pii"] is None
    assert "government_id" not in tracer.LABEL_TO_KIND.values()
    assert "payment_card" not in tracer.LABEL_TO_KIND.values()


def test_unavailable_input_is_held_and_error_omits_source(monkeypatch):
    predictor = tracer.LocalPredictor.__new__(tracer.LocalPredictor)
    predictor.raw_cache = {}
    predictor.raw_times = []
    text = "synthetic private phrase"

    def too_long(_):
        raise tracer.quality_eval.InputTooLong(text)

    monkeypatch.setattr(predictor, "_extract", too_long)
    with pytest.raises(tracer.quality_eval.InputTooLong):
        predictor(text)
    assert predictor.raw_result(text) == {
        "status": "unknown",
        "complete": False,
        "error": "input_limit",
        "spans": [],
    }
    with pytest.raises(tracer.quality_eval.InputTooLong):
        predictor(text)
    assert len(predictor.raw_times) == 1


def test_extra_model_asset_is_rejected_before_import(tmp_path):
    (tmp_path / "unreviewed.py").write_text("raise RuntimeError('never imported')")
    with pytest.raises(ValueError, match="Only the pinned"):
        tracer.verify_checkpoint(tmp_path)


def test_report_reuses_original_metrics_and_preserves_unmapped_spans(monkeypatch):
    predictor = tracer.LocalPredictor.__new__(tracer.LocalPredictor)
    predictor.raw_cache = {}
    predictor.raw_times = []
    predictor.manifest = {"model": "fixture"}
    predictor.runtime = {"device": "cpu"}
    predictor.load_seconds = 0
    text = "synthetic account value / private phrase"
    start = text.index("private phrase")
    predictions = tracer.validated_predictions(
        text,
        [span(10, 23, "account_number"), span(start, len(text), "secret")],
    )
    monkeypatch.setattr(predictor, "_extract", lambda _: (predictions, 6, 0.6))
    payload = {
        "id": "tracer-fixture",
        "policy": {"mode": "redact"},
        "cases": [
            {
                "id": "case-1",
                "language": "en",
                "text": text,
                "expected_kinds": ["secret"],
                "protected_literals": ["private phrase"],
            }
        ],
    }
    report = tracer.profile_report(
        payload, "fixture", predictor, ("candidate", "union"), 4, {}
    )
    assert report["modes"]["candidate"]["overall"]["released_literal_leaks"] == 0
    assert report["raw_model_cases"][0]["spans"] == predictions
    assert report["outcome_sha256"] == tracer.quality_eval.outcome_digest(report)
    encoded = json.dumps(report)
    assert "private phrase" not in encoded
    assert "account value" not in encoded
