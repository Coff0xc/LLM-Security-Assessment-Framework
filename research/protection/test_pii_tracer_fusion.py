"""Evidence-replay tests independent of actual model assets."""

import pytest

from research.protection import (
    gliner2_eval,
    pii_tracer_eval as tracer,
    pii_tracer_fusion as fusion,
)
from research.protection.test_credential_identity_ensemble import (
    fixture as horizon_fixture,
)


def sealed_model():
    corpus, horizon, baseline, baseline_spans, _ = horizon_fixture()
    predictor = tracer.LocalPredictor.__new__(tracer.LocalPredictor)
    predictor.raw_cache = {}
    predictor.raw_times = []
    predictor.manifest = {
        "model": tracer.MODEL,
        "revision": tracer.REVISION,
        "license": "MIT",
        "assets": {
            name: {"sha256": digest, "bytes": 1}
            for name, digest in tracer.ASSET_SHA256.items()
        },
        "official_metadata_sha256": "a" * 64,
    }
    predictor.manifest["model_fingerprint"] = fusion.shared._digest(predictor.manifest)
    predictor.runtime = {"device": "cpu", "packages": tracer.RUNTIME}
    predictor.load_seconds = 0.1

    def extract(text):
        if "lunar echo" in text:
            start = text.index("lunar echo")
            return (
                [
                    {
                        "start": 0,
                        "end": 6,
                        "label": "account_number",
                        "kind": None,
                        "confidence": 0.92,
                    },
                    {
                        "start": start,
                        "end": len(text),
                        "label": "secret",
                        "kind": "secret",
                        "confidence": 0.96,
                    },
                ],
                6,
                0.9,
            )
        return (
            [
                {
                    "start": 0,
                    "end": len(text),
                    "label": "private_person",
                    "kind": "personal_field",
                    "confidence": 0.6,
                },
            ],
            3,
            0.4,
        )

    predictor._extract = extract
    model = tracer.profile_report(
        corpus, "fixture", predictor, ("candidate",), 4, tracer.source_fingerprints()
    )
    model["report_sha256"] = fusion.shared._digest(model)
    return corpus, horizon, baseline, baseline_spans, model


def reseal(report):
    report["outcome_sha256"] = gliner2_eval.outcome_digest(report)
    report.pop("report_sha256", None)
    report["report_sha256"] = fusion.shared._digest(report)


def test_profiles_replay_horizon_and_standalone_and_measure_score_buckets():
    corpus, horizon, baseline, spans, model = sealed_model()
    report = fusion.compare(
        corpus, "fixture", horizon, baseline, spans, model, tuple(fusion.PROFILES)
    )
    assert (
        report["baseline_outcomes_reproduced"]
        and report["pii_tracer_outcomes_reproduced"]
    )
    assert report["modes"]["secret"]["overall"]["false_positive"] == 0
    assert report["modes"]["secret"]["overall"]["released_literal_leaks"] == 0
    assert report["modes"]["secret-personal"]["overall"]["false_positive"] == 1
    buckets = report["raw_vendor_score_buckets"]
    assert buckets["account_number"]["kind"] is None
    assert buckets["account_number"]["buckets"]["[0.9,0.95)"]["predicted_spans"] == 1
    assert buckets["secret"]["buckets"]["[0.95,1]"]["exact_annotation_spans"] == 1
    assert report["raw_model_cases"][0]["spans"][0]["kind"] is None


def test_fusion_rejects_digest_valid_but_unreviewed_checkpoint():
    corpus, horizon, baseline, spans, model = sealed_model()
    model["checkpoint"]["assets"]["modeling_pii_masking.py"]["sha256"] = "b" * 64
    reseal(model)
    with pytest.raises(ValueError, match="checkpoint identity"):
        fusion.compare(corpus, "fixture", horizon, baseline, spans, model, ("secret",))


def test_fusion_rejects_coarse_label_as_government_id():
    corpus, horizon, baseline, spans, model = sealed_model()
    model["raw_model_cases"][0]["spans"][0]["kind"] = "government_id"
    reseal(model)
    with pytest.raises(ValueError, match="Raw vendor mapping"):
        fusion.compare(corpus, "fixture", horizon, baseline, spans, model, ("secret",))


def test_fusion_rejects_changed_raw_offsets_that_do_not_replay():
    corpus, horizon, baseline, spans, model = sealed_model()
    model["raw_model_cases"][0]["spans"][1]["end"] -= 1
    reseal(model)
    with pytest.raises(ValueError, match="do not reproduce standalone"):
        fusion.compare(corpus, "fixture", horizon, baseline, spans, model, ("secret",))
