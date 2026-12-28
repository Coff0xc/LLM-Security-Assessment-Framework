"""Replay pinned Horizon and PII-Tracer evidence for category-level research."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
import math
from pathlib import Path
import sys
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from forgedan.protection import content, quality_cycle  # noqa: E402
from forgedan.protection.profiles import policy_digest  # noqa: E402
from research.protection import (  # noqa: E402
    credential_identity_ensemble as shared,
    gliner2_eval,
    horizon_span_capture,
    pii_tracer_eval as tracer,
    span_coverage,
)

PROFILES = {
    "secret": ("secret",),
    "secret-personal": ("secret", "personal_field"),
}
BUCKETS = (
    (0.0, 0.5, "[0,0.5)"),
    (0.5, 0.75, "[0.5,0.75)"),
    (0.75, 0.9, "[0.75,0.9)"),
    (0.9, 0.95, "[0.9,0.95)"),
    (0.95, 1.01, "[0.95,1]"),
)


def _verify_provenance(
    payload, source_sha, horizon, baseline_quality, baseline_span, model
):
    for report in (horizon, baseline_quality, baseline_span, model):
        shared._verify_report_digest(report)
    if (
        horizon.get("scope") != "research_horizon_original_offset_capture"
        or horizon.get("schema_version") != 1
        or horizon["corpus_sha256"] != source_sha
        or horizon["corpus_id"] != payload["id"]
        or horizon["source_sha256"] != horizon_span_capture.source_fingerprints()
    ):
        raise ValueError("Horizon capture identity or sources do not match")
    expected_policy = {**payload["policy"], "semantic_model": horizon["model_pin"]}
    pinned_corpus = {**payload, "policy": expected_policy}
    fingerprints = horizon["source_sha256"]
    for report in (baseline_quality, baseline_span):
        if (
            report.get("schema_version") != 1
            or report["corpus_sha256"] != shared._digest(pinned_corpus)
            or report["policy_digest"] != policy_digest(expected_policy)
            or report["implementation_sha256"] != fingerprints["content"]
        ):
            raise ValueError(
                "Horizon baseline corpus, policy or implementation mismatch"
            )
    if (
        baseline_quality["evaluator_sha256"] != fingerprints["quality"]
        or baseline_span["evaluator_sha256"]
        != gliner2_eval.file_sha256(Path(span_coverage.__file__))
        or baseline_span["model_pins"] != horizon["model_pin"]
        or baseline_span["semantic_implementation_sha256"] != fingerprints["backend"]
    ):
        raise ValueError("Horizon evaluator or backend identity mismatch")
    config = model["configuration"]
    threads = config.get("cpu_threads")
    if (
        model.get("schema_version") != 1
        or model.get("scope") != "research_pii_tracer_local_candidate_only"
        or model["corpus_sha256"] != source_sha
        or model["corpus_id"] != payload["id"]
        or model["effective_policy"] != payload["policy"]
        or model["effective_corpus_sha256"] != shared._digest(payload)
        or model["outcome_sha256"] != gliner2_eval.outcome_digest(model)
        or model["source_sha256"] != tracer.source_fingerprints()
        or type(threads) is not int
        or not 1 <= threads <= 8
        or config != tracer.model_configuration(threads)
        or model["runtime"]["packages"] != tracer.RUNTIME
        or model["runtime"]["device"] != "cpu"
    ):
        raise ValueError("PII-Tracer configuration, runtime or outcome mismatch")
    checkpoint = model["checkpoint"]
    actual = {name: item["sha256"] for name, item in checkpoint["assets"].items()}
    if (
        checkpoint["model"] != tracer.MODEL
        or checkpoint["revision"] != tracer.REVISION
        or checkpoint["license"] != "MIT"
        or actual != tracer.ASSET_SHA256
        or checkpoint["model_fingerprint"]
        != shared._digest(
            {
                key: value
                for key, value in checkpoint.items()
                if key != "model_fingerprint"
            }
        )
    ):
        raise ValueError("PII-Tracer checkpoint identity mismatch")


def _validate_native(text, rows):
    if not isinstance(rows, list) or len(rows) > content.MAX_MATCHES:
        raise ValueError("Invalid native span inventory")
    result = tracer.validated_predictions(
        text,
        [
            SimpleNamespace(
                start=r["start"], end=r["end"], label=r["label"], score=r["confidence"]
            )
            for r in rows
        ],
    )
    if result != rows:
        raise ValueError("Raw vendor mapping, ordering or completeness mismatch")
    return result


def _annotation_occurrences(case):
    text = case["text"]
    occurrences = set()
    for literal in set(case["protected_literals"]):
        if not isinstance(literal, str) or not literal:
            raise ValueError("Invalid annotation literal")
        start = text.find(literal)
        while start >= 0:
            occurrences.add((start, start + len(literal)))
            start = text.find(literal, start + 1)
    return occurrences


def score_diagnostics(payload, model_rows):
    """Describe vendor scores against case labels and occurrence offsets."""
    counts = defaultdict(Counter)
    for case in payload["cases"]:
        occurrences = _annotation_occurrences(case)
        for row in model_rows[case["id"]]["spans"]:
            start, end, score = row["start"], row["end"], row["confidence"]
            bucket = next(name for lo, hi, name in BUCKETS if lo <= score < hi)
            values = counts[(row["label"], bucket)]
            overlap = any(start < b and a < end for a, b in occurrences)
            expected = row["kind"] in case["expected_kinds"]
            values.update(
                {
                    "predicted_spans": 1,
                    "annotation_overlap_spans": int(overlap),
                    "exact_annotation_spans": int((start, end) in occurrences),
                    "fully_contained_annotation_spans": int(
                        any(start <= a and b <= end for a, b in occurrences)
                    ),
                    "mapped_kind_expected_in_case_spans": int(expected),
                    "mapped_kind_expected_and_overlap_spans": int(expected and overlap),
                }
            )
    fields = (
        "predicted_spans",
        "annotation_overlap_spans",
        "exact_annotation_spans",
        "fully_contained_annotation_spans",
        "mapped_kind_expected_in_case_spans",
        "mapped_kind_expected_and_overlap_spans",
    )
    return {
        label: {
            "kind": tracer.LABEL_TO_KIND[label],
            "buckets": {
                name: {field: counts[(label, name)][field] for field in fields}
                for _, _, name in BUCKETS
            },
        }
        for label in tracer.LABEL_TO_KIND
    }


def _evaluated_mode(payload, source_sha, candidates):
    report, spans, cases = shared._evaluate(payload, source_sha, candidates)
    overall = report["overall"]
    counts = spans["overall"]["all"]
    limits = quality_cycle._THRESHOLDS
    gate = {
        "min_recall": overall["strict_recall"] is not None
        and overall["strict_recall"] >= limits["min_recall"],
        "min_precision": overall["precision"] is not None
        and overall["precision"] >= limits["min_precision"],
        "min_coverage": overall["coverage"] >= limits["min_coverage"],
        "max_literal_leaks": overall["released_literal_leaks"]
        <= limits["max_literal_leaks"],
        "complete_released_spans": counts["annotation_occurrences"] > 0
        and counts["released_uncovered_characters"] == 0,
    }
    return (
        {
            "overall": overall,
            "by_kind": report["by_kind"],
            "by_language": report["by_language"],
            "cases": cases,
            "span": {
                key: spans[key]
                for key in ("overall", "by_language", "by_expected_kind_set")
            },
            "absolute_gate": gate,
            "absolute_gate_pass": all(gate.values()),
            "paired_release_gate": "Separate experimental backend configuration.",
        },
        report,
        spans,
    )


def compare(
    payload, source_sha, horizon, baseline_quality, baseline_span, model, profiles
):
    if payload.get("policy") != {"mode": "redact"}:
        raise ValueError("Research fusion requires a labeled redact corpus")
    if not profiles or any(name not in PROFILES for name in profiles):
        raise ValueError("Unknown PII-Tracer fusion configuration")
    _verify_provenance(
        payload, source_sha, horizon, baseline_quality, baseline_span, model
    )
    ids = {row["id"] for row in payload["cases"]}
    if len(ids) != len(payload["cases"]):
        raise ValueError("Duplicate labeled corpus case identifiers")
    captured = shared._case_index(horizon["cases"], ids)
    model_rows = shared._case_index(model["raw_model_cases"], ids)
    baseline_rows = shared._case_index(baseline_quality["cases"], ids)
    baseline_candidates, combined, tracer_candidates = (
        {},
        {name: {} for name in profiles},
        {},
    )
    for case in payload["cases"]:
        identifier, text = case["id"], case["text"]
        base, second, expected = (
            captured[identifier],
            model_rows[identifier],
            baseline_rows[identifier],
        )
        if (
            type(base["complete"]) is not bool
            or base["complete"] != (expected["status"] != "unknown")
            or any(
                base[key] != expected[key]
                for key in ("status", "decision", "observed_kinds")
            )
            or type(second["complete"]) is not bool
            or second["status"] not in ("complete", "unknown", "not_run")
            or second["complete"] != (second["status"] == "complete")
            or (not base["complete"] and base["spans"])
            or (not second["complete"] and second["spans"])
        ):
            raise ValueError("Raw completion or Horizon outcome mismatch")
        native = _validate_native(text, second["spans"])
        if second["complete"]:
            token_count, sensitivity = (
                second["token_count"],
                second["document_sensitivity"],
            )
            if (
                type(token_count) is not int
                or not 0 <= token_count <= tracer.MAX_TOKENS
                or len(text) > tracer.MAX_INPUT_CHARS
                or type(sensitivity) not in (int, float)
                or not math.isfinite(sensitivity)
                or not 0 <= sensitivity <= 1
            ):
                raise ValueError("Invalid complete model coverage or sensitivity")
        baseline = (
            shared._validate_spans(text, base["spans"]) if base["complete"] else None
        )
        mapped = set(tracer.mapped_spans(native)) if second["complete"] else None
        baseline_candidates[identifier] = baseline
        tracer_candidates[identifier] = mapped
        for name in profiles:
            candidate = None
            if baseline is not None and mapped is not None:
                candidate = baseline | {
                    entry for entry in mapped if entry[2] in PROFILES[name]
                }
            combined[name][identifier] = (
                candidate
                if candidate is not None and len(candidate) <= content.MAX_MATCHES
                else None
            )

    baseline_mode, reproduced, reproduced_spans = _evaluated_mode(
        payload, source_sha, baseline_candidates
    )
    keys = ("overall", "by_language", "by_kind", "cases")
    if any(reproduced[key] != baseline_quality[key] for key in keys):
        raise ValueError("Horizon offsets do not reproduce deployed outcomes")
    span_keys = ("overall", "by_language", "by_expected_kind_set")
    if any(reproduced_spans[key] != baseline_span[key] for key in span_keys):
        raise ValueError("Horizon offsets do not reproduce deployed span counts")
    tracer_mode, _, _ = _evaluated_mode(payload, source_sha, tracer_candidates)
    original_mode = model["modes"].get("candidate")
    if original_mode is None or any(
        tracer_mode[key] != original_mode[key]
        for key in ("overall", "by_language", "by_kind", "span")
    ):
        raise ValueError(
            "PII-Tracer raw offsets do not reproduce standalone candidate outcomes"
        )
    original_cases = shared._case_index(original_mode["cases"], ids)
    if any(
        any(value != original_cases[row["id"]].get(key) for key, value in row.items())
        for row in tracer_mode["cases"]
    ):
        raise ValueError(
            "PII-Tracer raw offsets do not reproduce standalone case findings"
        )

    modes = {
        name: _evaluated_mode(payload, source_sha, combined[name])[0]
        for name in profiles
    }
    output = {
        "schema_version": 1,
        "scope": "research_horizon_plus_pii_tracer_category_fusion",
        "corpus_id": payload["id"],
        "corpus_sha256": source_sha,
        "checkpoint": model["checkpoint"],
        "configuration": {
            "horizon_model_pin": horizon["model_pin"],
            "pii_tracer_configuration": model["configuration"],
            "profiles": {name: list(PROFILES[name]) for name in profiles},
        },
        "source_sha256": {
            **tracer.source_fingerprints(),
            "fusion_adapter": gliner2_eval.file_sha256(Path(__file__)),
            "shared_fusion_helpers": gliner2_eval.file_sha256(Path(shared.__file__)),
        },
        "horizon_capture_sha256": horizon["report_sha256"],
        "horizon_baseline_report_sha256": baseline_quality["report_sha256"],
        "horizon_baseline_span_report_sha256": baseline_span["report_sha256"],
        "pii_tracer_report_sha256": model["report_sha256"],
        "pii_tracer_outcome_sha256": model["outcome_sha256"],
        "baseline_outcomes_reproduced": True,
        "pii_tracer_outcomes_reproduced": True,
        "baseline": baseline_mode,
        "raw_model_cases": model["raw_model_cases"],
        "raw_vendor_score_buckets": score_diagnostics(payload, model_rows),
        "quality_gate_thresholds": dict(quality_cycle._THRESHOLDS),
        "model_errors": model["model_errors"],
        "modes": modes,
        "release_eligible": False,
        "limitations": [
            "All raw vendor labels remain attributed to the standalone evidence, including null kind for unmapped labels.",
            "Only the fixed selected mapped categories add native spans to Horizon; no confidence floor or text expansion is applied.",
            "Bucket diagnostics measure annotation overlap and case-level expected-kind association, not calibrated span-level class probabilities.",
            "Cached evidence replay does not measure combined end-to-end inference timing or authorize a paired production release comparison.",
        ],
    }
    output["outcome_sha256"] = shared._digest(output)
    output["report_sha256"] = shared._digest(output)
    return output


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("--horizon-capture", required=True, type=Path)
    parser.add_argument("--horizon-quality", required=True, type=Path)
    parser.add_argument("--horizon-spans", required=True, type=Path)
    parser.add_argument("--model-report", required=True, type=Path)
    parser.add_argument("--profile", choices=("both", *PROFILES), default="both")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    with args.corpus.open("rb") as source:
        raw = source.read(8 * 1024 * 1024 + 1)
    if len(raw) > 8 * 1024 * 1024:
        parser.error("Corpus exceeds size limit")
    profiles = tuple(PROFILES) if args.profile == "both" else (args.profile,)
    report = compare(
        json.loads(raw),
        sha256(raw).hexdigest(),
        *[
            json.loads(path.read_text(encoding="utf-8"))
            for path in (
                args.horizon_capture,
                args.horizon_quality,
                args.horizon_spans,
                args.model_report,
            )
        ],
        profiles,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(report, indent=2, ensure_ascii=True, allow_nan=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    for name, mode in report["modes"].items():
        print(
            name,
            json.dumps(
                {**mode["overall"], "absolute_gate_pass": mode["absolute_gate_pass"]},
                ensure_ascii=True,
            ),
        )


if __name__ == "__main__":
    main()
