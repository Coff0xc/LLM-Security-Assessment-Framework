"""Offline contract tests for the experimental GLiNER2 evaluation path."""

from hashlib import sha1, sha256
import json

import pytest

from research.protection import gliner2_eval as candidate
from forgedan.protection import content


def fixture(text, literal, expected=("secret",), policy=None):
    return {
        "id": "unit-model-evaluation",
        "policy": {"mode": "redact"} if policy is None else policy,
        "cases": [
            {
                "id": "sample",
                "language": "en",
                "text": text,
                "expected_kinds": list(expected),
                "protected_literals": [literal],
            }
        ],
    }


def test_original_offsets_preserve_repeated_mentions_without_text_lookup():
    text = "ovál / ovál"
    start = text.rindex("ovál")
    spans = candidate.validated_spans(
        text,
        {
            "entities": {
                "password": [
                    {
                        "text": "ovál",
                        "start": start,
                        "end": start + 4,
                        "confidence": 0.8,
                    }
                ]
            }
        },
    )
    assert spans == [(start, start + 4, "secret")]
    report = candidate.evaluate_candidate(
        fixture(text, "ovál"), "fixture", lambda _: spans, ("candidate",)
    )
    result = report["modes"]["candidate"]
    assert result["overall"]["released_literal_leaks"] == 1
    assert result["span"]["overall"]["all"]["released_uncovered_characters"] == 4
    assert result["cases"][0]["finding_spans"] == [
        {"start": start, "end": start + 4, "kinds": ["secret"]}
    ]
    assert text not in json.dumps(report, ensure_ascii=False)
    assert "ovál" not in json.dumps(report, ensure_ascii=False)


@pytest.mark.parametrize(
    "entity",
    [
        {"text": "misaligned", "start": 0, "end": 3, "confidence": 0.8},
        {"text": "abc", "start": 0, "end": 4, "confidence": 0.8},
        {"text": "abc", "start": 0, "end": 3, "confidence": float("nan")},
        {"text": "abc", "start": False, "end": 3, "confidence": 0.8},
    ],
)
def test_invalid_model_offsets_or_scores_fail_closed(entity):
    with pytest.raises(ValueError):
        candidate.validated_spans("abc", {"entities": {"secret": [entity]}})


def test_candidate_and_union_share_model_reviews_and_production_state_restores():
    text = "My contact is sample@example.invalid."
    literal = "sample@example.invalid"
    real = content._collect_matches
    calls = []
    report = candidate.evaluate_candidate(
        fixture(text, literal, ("email",)),
        "fixture",
        lambda value: calls.append(value) or [],
        ("candidate", "union"),
    )
    assert calls == [text]
    assert report["modes"]["candidate"]["overall"]["false_negative"] == 1
    assert report["modes"]["union"]["overall"]["true_positive"] == 1
    assert (
        report["modes"]["union"]["span"]["overall"]["all"][
            "released_uncovered_characters"
        ]
        == 0
    )
    assert content._collect_matches is real


def test_unknown_input_and_block_policy_preserve_no_release():
    text = "secretphrase"
    payload = fixture(
        text, text, policy={"mode": "redact", "blocked_kinds": ["secret"]}
    )
    report = candidate.evaluate_candidate(
        payload, "fixture", lambda _: [(0, len(text), "secret")], ("candidate",)
    )
    result = report["modes"]["candidate"]
    assert result["cases"][0]["decision"] == "block"
    assert result["span"]["overall"]["all"]["withheld_characters"] == len(text)

    def too_long(_):
        raise candidate.InputTooLong()

    report = candidate.evaluate_candidate(payload, "fixture", too_long, ("candidate",))
    result = report["modes"]["candidate"]
    assert result["overall"]["unknown_sensitive"] == 1
    assert result["overall"]["coverage"] == 0
    assert not result["absolute_gate_pass"]
    assert report["model_errors"] == {"input_limit": 1}


def test_pinned_checkpoint_rejects_equal_size_changed_bytes(tmp_path, monkeypatch):
    pointer = {
        "model": "publisher/test",
        "revision": "unit-test",
        "weight_sha256": sha256(b"fixed").hexdigest(),
        "card_blob": sha1(b"blob 5\0fixed").hexdigest(),
    }
    monkeypatch.setitem(candidate.CHECKPOINTS, "unit", pointer)
    monkeypatch.setattr(
        candidate,
        "COMMON_ASSET_IDENTITIES",
        {key: pointer["card_blob"] for key in candidate.COMMON_ASSET_IDENTITIES},
    )
    siblings = []
    for name in candidate.ASSETS:
        asset = tmp_path / name
        asset.parent.mkdir(parents=True, exist_ok=True)
        data = b"fixed"
        asset.write_bytes(data)
        entry = {"rfilename": name, "size": len(data)}
        if name == "model.safetensors":
            entry["lfs"] = {"sha256": pointer["weight_sha256"]}
        else:
            entry["blobId"] = sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
        siblings.append(entry)
    (tmp_path / "upstream-model-metadata.json").write_text(
        json.dumps(
            {
                "id": pointer["model"],
                "sha": pointer["revision"],
                "cardData": {"license": "apache-2.0"},
                "siblings": siblings,
            }
        ),
        encoding="utf-8",
    )
    assert candidate.verify_checkpoint(tmp_path, "unit")["license"] == "Apache-2.0"
    (tmp_path / "model.safetensors").write_bytes(b"other")
    with pytest.raises(ValueError, match="digest mismatch"):
        candidate.verify_checkpoint(tmp_path, "unit")


def test_category_confidence_filter_preserves_other_categories():
    raw = [
        (1, 3, "person", 0.67),
        (4, 8, "secret", 0.55),
        (9, 12, "national_id_number", 0.55),
        (13, 15, "full_name", 0.9),
    ]
    assert candidate.calibrated_spans(raw, 0.75) == [
        (4, 8, "secret"),
        (9, 12, "government_id"),
        (13, 15, "personal_field"),
    ]


def test_research_report_rejects_custom_terms():
    payload = fixture(
        "private term", "private term", policy={"custom_terms": ["private term"]}
    )
    with pytest.raises(ValueError, match="without custom terms"):
        candidate.evaluate_candidate(payload, "fixture", lambda _: [], ("candidate",))


def test_outcome_digest_excludes_all_timing_and_binds_cases():
    report = {
        "checkpoint": {"model_fingerprint": "model"},
        "cold_load_seconds": 0.1,
        "model_inference_timing": {"median_seconds": 0.2},
        "predictor_review_timing": {"median_seconds": 0.3},
        "raw_model_cases": [{"id": "case", "spans": [{"start": 0, "end": 2}]}],
        "modes": {
            "candidate": {
                "review_timing": {"median_seconds": 0.4},
                "overall": {"cases": 1},
            }
        },
    }
    digest = candidate.outcome_digest(report)
    report["cold_load_seconds"] = 50
    report["model_inference_timing"]["median_seconds"] = 100
    report["predictor_review_timing"]["median_seconds"] = 200
    report["modes"]["candidate"]["review_timing"]["median_seconds"] = 300
    assert candidate.outcome_digest(report) == digest
    report["raw_model_cases"][0]["spans"][0]["end"] = 3
    assert candidate.outcome_digest(report) != digest
