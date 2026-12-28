"""Evaluate a category-level research fusion of Horizon and GLiNER2 spans."""

import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from forgedan.protection import content, quality, quality_cycle  # noqa: E402
from forgedan.protection.profiles import policy_digest  # noqa: E402
from research.protection import (
    gliner2_eval,
    horizon_span_capture,
    span_coverage,
)  # noqa: E402

# The development comparison motivates the two categories where the second
# model provides complementary coverage. Personal-field candidates remain the
# already deployed detector's responsibility. There are no lexical additions.
EXTRA_MODEL_KINDS = frozenset({"secret", "government_id"})


def _digest(value):
    return sha256(
        json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
            allow_nan=False,
        ).encode("ascii")
    ).hexdigest()


def _case_index(rows, expected_ids):
    indexed = {row["id"]: row for row in rows}
    if len(indexed) != len(rows) or set(indexed) != expected_ids:
        raise ValueError("Capture cases do not match the labeled corpus.")
    return indexed


def _verify_report_digest(report):
    expected = report.get("report_sha256")
    if expected != _digest(
        {key: value for key, value in report.items() if key != "report_sha256"}
    ):
        raise ValueError("A research input report failed integrity verification.")


def _verify_provenance(
    payload, source_sha, horizon, baseline_quality, baseline_span, model
):
    for report in (horizon, baseline_quality, baseline_span, model):
        _verify_report_digest(report)
    if (
        horizon.get("scope") != "research_horizon_original_offset_capture"
        or horizon.get("schema_version") != 1
        or horizon["corpus_sha256"] != source_sha
        or horizon["corpus_id"] != payload["id"]
        or horizon["source_sha256"] != horizon_span_capture.source_fingerprints()
    ):
        raise ValueError("Horizon capture identity or sources do not match.")
    expected_policy = {**payload["policy"], "semantic_model": horizon["model_pin"]}
    pinned_corpus = {**payload, "policy": expected_policy}
    fingerprints = horizon["source_sha256"]
    for report in (baseline_quality, baseline_span):
        if (
            report.get("schema_version") != 1
            or report["corpus_sha256"] != _digest(pinned_corpus)
            or report["policy_digest"] != policy_digest(expected_policy)
            or report["implementation_sha256"] != fingerprints["content"]
        ):
            raise ValueError(
                "Horizon baseline corpus, policy or implementation mismatch."
            )
    if (
        baseline_quality["evaluator_sha256"] != fingerprints["quality"]
        or baseline_span["evaluator_sha256"]
        != sha256(Path(span_coverage.__file__).read_bytes()).hexdigest()
        or baseline_span["model_pins"] != horizon["model_pin"]
        or baseline_span["semantic_implementation_sha256"] != fingerprints["backend"]
    ):
        raise ValueError("Horizon evaluator or backend identity mismatch.")
    if (
        model.get("schema_version") != 1
        or model.get("scope") != "research_gliner2_local_candidate_only"
        or model["corpus_sha256"] != source_sha
        or model["corpus_id"] != payload["id"]
        or model["effective_policy"] != payload["policy"]
        or model["effective_corpus_sha256"] != _digest(payload)
        or model["outcome_sha256"] != gliner2_eval.outcome_digest(model)
        or model["source_sha256"] != gliner2_eval.source_fingerprints()
        or model["configuration"]["label_to_kind"] != gliner2_eval.LABEL_TO_KIND
    ):
        raise ValueError("GLiNER2 research configuration or outcome identity mismatch.")


def _validate_spans(text, rows):
    if not isinstance(rows, list) or len(rows) > content.MAX_MATCHES:
        raise ValueError("Invalid research span inventory.")
    spans = set()
    for row in rows:
        start, end, kind = row["start"], row["end"], row["kind"]
        if (
            type(start) is not int
            or type(end) is not int
            or not 0 <= start < end <= len(text)
            or kind not in content._CONTENT_KINDS
        ):
            raise ValueError("Invalid research source offset or category.")
        spans.add((start, end, kind))
    return spans


def _validate_model_spans(text, rows, config):
    spans = _validate_spans(text, rows)
    for row in rows:
        score = row.get("confidence")
        if (
            config["label_to_kind"].get(row.get("label")) != row["kind"]
            or type(score) not in (float, int)
            or not math.isfinite(score)
            or not config["threshold"] <= score <= 1
        ):
            raise ValueError("Invalid GLiNER2 raw label or confidence.")
    return spans


def _evaluate(payload, source_sha, candidates):
    """Use the original policy, decisions, redaction and quality evaluators."""
    by_text = {row["text"]: candidates[row["id"]] for row in payload["cases"]}
    if len(by_text) != len(payload["cases"]):
        raise ValueError("The research corpus requires distinct source texts.")

    def collector(text, policy, source):
        spans = by_text[text]
        if spans is None:
            return [], "Required research detector review was incomplete."
        return sorted(spans), None

    with patch.object(content, "_collect_matches", collector):
        quality_report = quality.evaluate_content_quality(payload)
        span_report = span_coverage.evaluate_span_coverage(payload, source_sha)
        results = []
        for case, row in zip(payload["cases"], quality_report["cases"]):
            reviewed = content.inspect_content(
                {
                    "text": case["text"],
                    "source": case.get("source", "user"),
                    "policy": payload["policy"],
                }
            )
            results.append(
                {
                    **row,
                    "finding_spans": [
                        {"start": f["start"], "end": f["end"], "kinds": f["kinds"]}
                        for f in reviewed["findings"]
                    ],
                }
            )
    return quality_report, span_report, results


def compare(payload, source_sha, horizon, baseline_quality, baseline_span, model):
    if payload.get("policy") != {"mode": "redact"}:
        raise ValueError("Research fusion requires a labeled redact corpus.")
    _verify_provenance(
        payload, source_sha, horizon, baseline_quality, baseline_span, model
    )
    ids = {row["id"] for row in payload["cases"]}
    if len(ids) != len(payload["cases"]):
        raise ValueError("Duplicate research corpus case identifiers.")
    captured = _case_index(horizon["cases"], ids)
    model_rows = _case_index(model["raw_model_cases"], ids)
    baseline_rows = _case_index(baseline_quality["cases"], ids)
    baseline_candidates, combined = {}, {}
    for case in payload["cases"]:
        identifier, text = case["id"], case["text"]
        base = captured[identifier]
        second = model_rows[identifier]
        expected = baseline_rows[identifier]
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
            raise ValueError("Raw model completion or Horizon outcome mismatch.")
        if not base["complete"]:
            baseline_candidates[identifier] = combined[identifier] = None
            continue
        baseline_candidates[identifier] = _validate_spans(text, base["spans"])
        if second["status"] != "complete" or second["complete"] is not True:
            combined[identifier] = None
            continue
        extra = {
            (start, end, kind)
            for start, end, kind in _validate_model_spans(
                text, second["spans"], model["configuration"]
            )
            if kind in EXTRA_MODEL_KINDS
        }
        candidate = baseline_candidates[identifier] | extra
        combined[identifier] = (
            candidate if len(candidate) <= content.MAX_MATCHES else None
        )

    # The capture must reproduce the real deployed baseline before we use its
    # offsets in a different research configuration.
    reproduced, reproduced_spans, _ = _evaluate(
        payload, source_sha, baseline_candidates
    )
    keys = ("overall", "by_language", "by_kind", "cases")
    if any(reproduced[key] != baseline_quality[key] for key in keys):
        raise ValueError("Captured Horizon offsets do not reproduce deployed outcomes.")
    for key in ("overall", "by_language", "by_expected_kind_set"):
        if reproduced_spans[key] != baseline_span[key]:
            raise ValueError(
                "Captured Horizon offsets do not reproduce deployed span counts."
            )

    report, spans, case_results = _evaluate(payload, source_sha, combined)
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
    output = {
        "schema_version": 1,
        "scope": "research_horizon_plus_gliner2_credential_identity",
        "corpus_id": payload["id"],
        "corpus_sha256": source_sha,
        "checkpoint": model["checkpoint"],
        "configuration": {
            "horizon_model_pin": horizon["model_pin"],
            "gliner2_configuration": model["configuration"],
            "included_extra_model_kinds": sorted(EXTRA_MODEL_KINDS),
        },
        "source_sha256": {
            "research_adapter": sha256(Path(__file__).read_bytes()).hexdigest(),
            "content": sha256(Path(content.__file__).read_bytes()).hexdigest(),
            "quality": sha256(Path(quality.__file__).read_bytes()).hexdigest(),
            "span_evaluator": sha256(
                Path(span_coverage.__file__).read_bytes()
            ).hexdigest(),
            "quality_cycle": sha256(
                Path(quality_cycle.__file__).read_bytes()
            ).hexdigest(),
        },
        "horizon_capture_sha256": horizon["report_sha256"],
        "horizon_baseline_report_sha256": baseline_quality["report_sha256"],
        "horizon_baseline_span_report_sha256": baseline_span["report_sha256"],
        "baseline_outcomes_reproduced": True,
        "gliner2_outcome_sha256": model["outcome_sha256"],
        "model_errors": model["model_errors"],
        "quality_gate_thresholds": dict(limits),
        "release_eligible": False,
        "modes": {
            "credential-identity-ensemble": {
                "overall": overall,
                "by_kind": report["by_kind"],
                "by_language": report["by_language"],
                "cases": case_results,
                "span": {
                    key: spans[key]
                    for key in ("overall", "by_language", "by_expected_kind_set")
                },
                "absolute_gate": gate,
                "absolute_gate_pass": all(gate.values()),
                "paired_release_gate": "Separate experimental backend configuration.",
            }
        },
        "limitations": [
            "The experimental category-level fusion uses raw candidate offsets, and is separate from the installed production backend.",
            "The quality evaluator reproduces the existing decisions from cached model spans, so this report has no end-to-end ensemble timing.",
            "The two model policies are independently pinned and have no same-policy paired release comparison.",
        ],
    }
    output["outcome_sha256"] = _digest(output)
    output["cold_load_seconds"] = model["cold_load_seconds"]
    output["model_inference_timing"] = model["model_inference_timing"]
    output["report_sha256"] = _digest(output)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("--horizon-capture", required=True, type=Path)
    parser.add_argument("--horizon-quality", required=True, type=Path)
    parser.add_argument("--horizon-spans", required=True, type=Path)
    parser.add_argument("--model-report", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    with args.corpus.open("rb") as source:
        raw = source.read(8 * 1024 * 1024 + 1)
    if len(raw) > 8 * 1024 * 1024:
        parser.error("Corpus exceeds size limit.")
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
    )
    args.out.write_text(
        json.dumps(report, indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(
        json.dumps(
            report["modes"]["credential-identity-ensemble"]["overall"],
            ensure_ascii=True,
        )
    )


if __name__ == "__main__":
    main()
