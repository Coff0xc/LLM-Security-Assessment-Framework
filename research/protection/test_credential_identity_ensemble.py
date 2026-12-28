"""Contract checks for the research category-level fusion without model weights."""

import pytest

from forgedan.protection import content
from research.protection import credential_identity_ensemble as ensemble
from research.protection import gliner2_eval, horizon_span_capture


def seal(report):
    report.pop("report_sha256", None)
    report["report_sha256"] = ensemble._digest(report)


def seal_model(report):
    report["outcome_sha256"] = gliner2_eval.outcome_digest(report)
    seal(report)


def fixture():
    sensitive = "sample@example.invalid lunar echo"
    clean = "Public garden title"
    corpus = {
        "id": "fusion-test",
        "policy": {"mode": "redact"},
        "cases": [
            {
                "id": "sensitive",
                "language": "en",
                "text": sensitive,
                "expected_kinds": ["email", "secret"],
                "protected_literals": ["sample@example.invalid", "lunar echo"],
            },
            {
                "id": "clean",
                "language": "en",
                "text": clean,
                "expected_kinds": [],
                "protected_literals": [],
            },
        ],
    }
    base_span = (0, len("sample@example.invalid"), "email")
    target = (sensitive.index("lunar echo"), len(sensitive), "secret")
    pin = {"model_sha256": "a" * 64, "backend_sha256": "b" * 64}
    pinned_corpus = {**corpus, "policy": {**corpus["policy"], "semantic_model": pin}}
    base_report, base_spans, _ = ensemble._evaluate(
        pinned_corpus, "fixture", {"sensitive": {base_span}, "clean": set()}
    )
    horizon = {
        "schema_version": 1,
        "scope": "research_horizon_original_offset_capture",
        "corpus_sha256": "fixture",
        "corpus_id": corpus["id"],
        "model_pin": pin,
        "source_sha256": horizon_span_capture.source_fingerprints(),
        "cases": [
            {
                "id": "sensitive",
                "complete": True,
                "status": base_report["cases"][0]["status"],
                "decision": base_report["cases"][0]["decision"],
                "observed_kinds": base_report["cases"][0]["observed_kinds"],
                "spans": [
                    {"start": base_span[0], "end": base_span[1], "kind": base_span[2]}
                ],
            },
            {
                "id": "clean",
                "complete": True,
                "status": "pass",
                "decision": "allow",
                "observed_kinds": [],
                "spans": [],
            },
        ],
    }
    model = {
        "schema_version": 1,
        "scope": "research_gliner2_local_candidate_only",
        "corpus_sha256": "fixture",
        "corpus_id": corpus["id"],
        "effective_policy": corpus["policy"],
        "effective_corpus_sha256": ensemble._digest(corpus),
        "checkpoint": {"model": "fictional"},
        "configuration": {
            "label_to_kind": gliner2_eval.LABEL_TO_KIND,
            "threshold": 0.5,
        },
        "source_sha256": gliner2_eval.source_fingerprints(),
        "modes": {"candidate": {}},
        "model_errors": {},
        "cold_load_seconds": 0.1,
        "model_inference_timing": {},
        "raw_model_cases": [
            {
                "id": "sensitive",
                "status": "complete",
                "complete": True,
                "spans": [
                    {
                        "start": target[0],
                        "end": target[1],
                        "kind": target[2],
                        "label": "password",
                        "confidence": 0.9,
                    }
                ],
            },
            {
                "id": "clean",
                "status": "complete",
                "complete": True,
                "spans": [
                    {
                        "start": 0,
                        "end": len(clean),
                        "kind": "personal_field",
                        "label": "person",
                        "confidence": 0.9,
                    }
                ],
            },
        ],
    }

    seal(horizon)
    seal_model(model)
    return corpus, horizon, base_report, base_spans, model


def test_fusion_adds_credentials_without_public_personal_candidate():
    corpus, horizon, baseline, spans, model = fixture()
    report = ensemble.compare(corpus, "fixture", horizon, baseline, spans, model)
    result = report["modes"]["credential-identity-ensemble"]
    assert report["baseline_outcomes_reproduced"]
    assert result["overall"]["false_positive"] == 0
    assert result["overall"]["released_literal_leaks"] == 0
    assert result["span"]["overall"]["all"]["released_uncovered_characters"] == 0
    assert result["absolute_gate_pass"]


def test_fusion_holds_when_a_required_model_is_incomplete():
    corpus, horizon, baseline, spans, model = fixture()
    model["raw_model_cases"][0].update(status="unknown", complete=False, spans=[])
    seal_model(model)
    report = ensemble.compare(corpus, "fixture", horizon, baseline, spans, model)
    result = report["modes"]["credential-identity-ensemble"]
    assert result["overall"]["unknown_sensitive"] == 1
    assert not result["absolute_gate_pass"]


def test_fusion_rejects_mismatched_horizon_evidence():
    corpus, horizon, baseline, spans, model = fixture()
    horizon["cases"][0]["spans"] = []
    seal(horizon)
    with pytest.raises(ValueError, match="do not reproduce deployed outcomes"):
        ensemble.compare(corpus, "fixture", horizon, baseline, spans, model)


def test_fusion_rejects_valid_digest_with_wrong_baseline_policy():
    corpus, horizon, baseline, spans, model = fixture()
    baseline["policy_digest"] = "0" * 64
    seal(baseline)
    with pytest.raises(ValueError, match="baseline corpus, policy or implementation"):
        ensemble.compare(corpus, "fixture", horizon, baseline, spans, model)


def test_fusion_rejects_valid_report_digest_with_wrong_model_outcome():
    corpus, horizon, baseline, spans, model = fixture()
    model["outcome_sha256"] = "0" * 64
    seal(model)
    with pytest.raises(ValueError, match="configuration or outcome identity"):
        ensemble.compare(corpus, "fixture", horizon, baseline, spans, model)


def test_horizon_capture_preserves_original_offsets_and_restores_collector(monkeypatch):
    corpus, horizon, _, _, _ = fixture()

    def collector(text, policy, source):
        return (
            [(0, len("sample@example.invalid"), "email")] if "@" in text else []
        ), None

    monkeypatch.setattr(content, "_collect_matches", collector)
    result = horizon_span_capture.capture(corpus, "fixture", horizon["model_pin"])
    assert result["cases"][0]["spans"] == horizon["cases"][0]["spans"]
    assert result["cases"][0]["complete"]
    assert content._collect_matches is collector
