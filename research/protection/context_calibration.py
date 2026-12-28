"""Development-only confidence selection and frozen independent context evaluation."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
import math
from pathlib import Path

from forgedan.protection import content, quality_cycle
from forgedan.protection.profiles import policy_digest
from research.protection import (
    credential_identity_ensemble as ensemble,
    gliner2_context_study as capture,
    gliner2_eval,
    horizon_span_capture,
    span_coverage,
)

THRESHOLDS = (0.35, 0.5, 0.65)
LEGACY = {"profile": "legacy", "government_id": 0.5, "secret": 0.5}


def configurations():
    return [LEGACY] + [
        {"profile": profile, "government_id": identity, "secret": secret}
        for profile in capture.PROFILES[1:]
        for identity in THRESHOLDS
        for secret in THRESHOLDS
    ]


def _source_hashes():
    return {
        "calibration": sha256(Path(__file__).read_bytes()).hexdigest(),
        "ensemble": sha256(Path(ensemble.__file__).read_bytes()).hexdigest(),
        "gate": sha256(Path(quality_cycle.__file__).read_bytes()).hexdigest(),
        "span": sha256(Path(span_coverage.__file__).read_bytes()).hexdigest(),
        **capture.source_fingerprints(),
    }


def _validate_context(text, row, profile):
    if type(row["complete"]) is not bool or row["status"] != (
        "complete" if row["complete"] else "unknown"
    ):
        raise ValueError("Invalid context completion state.")
    if not row["complete"]:
        if row["spans"]:
            raise ValueError("An incomplete context review cannot provide spans.")
        return
    windows = [(item["start"], item["end"]) for item in row["windows"]]
    if text and (not windows or windows[0][0] != 0 or windows[-1][1] != len(text)):
        raise ValueError("Context windows must cover the supplied text.")
    if len(windows) > capture.MAX_WINDOWS or any(
        not 0 <= left < right <= len(text) or (index and left > windows[index - 1][1])
        for index, (left, right) in enumerate(windows)
    ):
        raise ValueError("Invalid original-text window ranges.")
    ensemble._validate_spans(text, row["spans"])
    floor = 0.5 if profile == "legacy" else capture.FLOOR
    for span in row["spans"]:
        score = span["confidence"]
        covering = sum(
            left <= span["start"] and span["end"] <= right for left, right in windows
        )
        if (
            span["kind"] not in capture.TARGET_KINDS
            or gliner2_eval.LABEL_TO_KIND.get(span["label"]) != span["kind"]
            or not isinstance(score, (int, float))
            or not math.isfinite(score)
            or not floor <= score <= 1
            or span["covering_windows"] != covering
            or not 1 <= span["supporting_windows"] <= covering
        ):
            raise ValueError("Invalid context span confidence or window evidence.")


def _prepare(payload, source_sha, horizon, quality, spans, model):
    for report in (horizon, quality, spans, model):
        ensemble._verify_report_digest(report)
    if payload["policy"] != {"mode": "redact"}:
        raise ValueError("Expected the original redact policy.")
    if (
        horizon["scope"] != "research_horizon_original_offset_capture"
        or model["scope"] != "research_gliner2_context_candidates"
        or any(
            r["corpus_id"] != payload["id"] or r["corpus_sha256"] != source_sha
            for r in (horizon, model)
        )
        or horizon["source_sha256"] != horizon_span_capture.source_fingerprints()
        or model["source_sha256"] != capture.source_fingerprints()
        or model["outcome_sha256"] != capture.outcome_digest(model)
    ):
        raise ValueError("Raw evaluation provenance does not match this corpus.")
    expected_policy = {**payload["policy"], "semantic_model": horizon["model_pin"]}
    pinned = {**payload, "policy": expected_policy}
    fingerprint = horizon["source_sha256"]
    for report in (quality, spans):
        if (
            report["corpus_sha256"] != ensemble._digest(pinned)
            or report["policy_digest"] != policy_digest(expected_policy)
            or report["implementation_sha256"] != fingerprint["content"]
        ):
            raise ValueError("Baseline corpus, policy or implementation mismatch.")
    if (
        quality["evaluator_sha256"] != fingerprint["quality"]
        or spans["evaluator_sha256"] != _source_hashes()["span"]
        or spans["model_pins"] != horizon["model_pin"]
        or spans["semantic_implementation_sha256"] != fingerprint["backend"]
    ):
        raise ValueError("Baseline evaluator identity mismatch.")
    ids = {case["id"] for case in payload["cases"]}
    baseline_rows = ensemble._case_index(quality["cases"], ids)
    horizon_rows = ensemble._case_index(horizon["cases"], ids)
    model_rows = {
        profile: ensemble._case_index(rows, ids)
        for profile, rows in model["profiles"].items()
    }
    baseline = {}
    for case in payload["cases"]:
        identifier, text = case["id"], case["text"]
        row, expected = horizon_rows[identifier], baseline_rows[identifier]
        if (
            type(row["complete"]) is not bool
            or row["complete"] != (expected["status"] != "unknown")
            or any(
                row[k] != expected[k] for k in ("status", "decision", "observed_kinds")
            )
            or (not row["complete"] and row["spans"])
        ):
            raise ValueError("Baseline capture does not match original outcome.")
        baseline[identifier] = (
            ensemble._validate_spans(text, row["spans"]) if row["complete"] else None
        )
        for profile, rows in model_rows.items():
            _validate_context(text, rows[identifier], profile)
    reproduced, reproduced_spans, _ = ensemble._evaluate(payload, source_sha, baseline)
    if any(
        reproduced[k] != quality[k]
        for k in ("overall", "by_language", "by_kind", "cases")
    ) or any(
        reproduced_spans[k] != spans[k]
        for k in ("overall", "by_language", "by_expected_kind_set")
    ):
        raise ValueError("Baseline original offset outcomes could not be reproduced.")
    return baseline, model_rows


def _fuse(baseline, rows, config):
    result = {}
    for identifier, original in baseline.items():
        row = rows[identifier]
        if original is None or not row["complete"]:
            result[identifier] = None
            continue
        added = {
            (span["start"], span["end"], span["kind"])
            for span in row["spans"]
            if span["confidence"] >= config[span["kind"]]
        }
        union = original | added
        result[identifier] = union if len(union) <= content.MAX_MATCHES else None
    return result


def _subgroups(payload, results):
    counts = defaultdict(Counter)
    for case, row in zip(payload["cases"], results):
        text = case["text"]
        review = {
            "findings": row["finding_spans"],
            "decision": row["decision"],
            "release_text": "" if row["decision"] in ("allow", "redact") else None,
        }
        for literal in set(case["protected_literals"]):
            labels = ["long" if len(literal) >= 30 else "short"]
            if text.find(literal, text.find(literal) + 1) >= 0:
                labels.append("repeated")
            if "\n" in text:
                labels.append("multiline_record")
            if "secret" in case["expected_kinds"] and len(literal) >= 30:
                labels.append("long_in_credential_case")
            measure, _ = span_coverage._case_counts(text, [literal], review)
            for label in labels:
                counts[label].update({k: v for k, v in measure.items() if k != "cases"})
    return dict(counts)


def _confidence_bins(payload, rows):
    """Empirical span overlap diagnostics, not probability-calibrated scores."""
    bins = defaultdict(Counter)
    for case in payload["cases"]:
        text = case["text"]
        annotations = set()
        for literal in case["protected_literals"]:
            start = text.find(literal)
            while start >= 0:
                annotations.add((start, start + len(literal)))
                start = text.find(literal, start + 1)
        for span in rows[case["id"]]["spans"]:
            score = span["confidence"]
            bucket = next(
                bound for bound in (0.35, 0.5, 0.65, 0.8, 1.01) if score < bound
            )
            counter = bins[f"{span['kind']}:{bucket}"]
            counter["predictions"] += 1
            if span["kind"] in case["expected_kinds"]:
                start, end = span["start"], span["end"]
                counter["annotation_overlap"] += any(
                    start < right and left < end for left, right in annotations
                )
                counter["exact_annotation"] += (start, end) in annotations
    return dict(bins)


def _evaluate(payload, source_sha, candidate, baseline_quality):
    report, spans, cases = ensemble._evaluate(payload, source_sha, candidate)
    overall, counts = report["overall"], spans["overall"]["all"]
    limits = quality_cycle._THRESHOLDS
    gate = {
        "recall": (overall["strict_recall"] or 0) >= limits["min_recall"],
        "precision": (overall["precision"] or 0) >= limits["min_precision"],
        "coverage": overall["coverage"] >= limits["min_coverage"],
        "literal_leaks": overall["released_literal_leaks"]
        <= limits["max_literal_leaks"],
        "released_span": counts["annotation_occurrences"] > 0
        and counts["released_uncovered_characters"] == 0,
    }
    clean_new = sum(
        not base["expected_kinds"]
        and not base["observed_kinds"]
        and bool(row["observed_kinds"])
        for base, row in zip(baseline_quality["cases"], cases)
    )
    return {
        "overall": overall,
        "by_kind": report["by_kind"],
        "spans": counts,
        "subgroups": _subgroups(payload, cases),
        "new_clean_flags": clean_new,
        "absolute_gate": gate,
        "cases": cases,
    }


def _rank(result):
    overall, gate = result["overall"], result["absolute_gate"]
    qualified = (
        gate["precision"] and gate["coverage"] and result["new_clean_flags"] == 0
    )
    return (
        qualified,
        overall["strict_recall"] if qualified else overall["precision"] or 0,
        overall["strict_recall"] or 0,
        -overall["released_literal_leaks"],
        -result["spans"]["released_uncovered_characters"],
    )


def compare(
    payload, source_sha, horizon, baseline_quality, baseline_span, model, frozen=None
):
    baseline, rows = _prepare(
        payload, source_sha, horizon, baseline_quality, baseline_span, model
    )
    identity = {
        "sources": _source_hashes(),
        "checkpoint": model["checkpoint"],
        "horizon_model_pin": horizon["model_pin"],
        "model_configuration": {
            k: v for k, v in model["configuration"].items() if k != "profiles"
        },
    }
    if frozen:
        ensemble._verify_report_digest(frozen)
        if (
            frozen["identity"] != identity
            or frozen["development_corpus_sha256"] == source_sha
        ):
            raise ValueError(
                "Frozen development configuration does not match holdout execution."
            )
        if frozen["selected"] not in configurations():
            raise ValueError("Unknown frozen configuration.")
        configs = [LEGACY, frozen["selected"]]
    else:
        configs = configurations()
    configs = list({ensemble._digest(config): config for config in configs}.values())
    results = []
    for config in configs:
        candidate = _fuse(baseline, rows[config["profile"]], config)
        results.append(
            {
                "configuration": config,
                **_evaluate(payload, source_sha, candidate, baseline_quality),
            }
        )
    selected = (
        frozen["selected"] if frozen else max(results, key=_rank)["configuration"]
    )
    report = {
        "schema_version": 1,
        "scope": "research_context_confidence_comparison",
        "corpus_id": payload["id"],
        "corpus_sha256": source_sha,
        "identity": identity,
        "baseline_outcomes_reproduced": True,
        "model_outcome_sha256": model["outcome_sha256"],
        "selected": selected,
        "frozen_sha256": frozen["report_sha256"] if frozen else None,
        "confidence_bins": {
            profile: _confidence_bins(payload, values)
            for profile, values in rows.items()
        },
        "baseline": _evaluate(payload, source_sha, baseline, baseline_quality),
        "results": results,
        "release_eligible": False,
    }
    report["report_sha256"] = ensemble._digest(report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    for name in ("horizon", "baseline-quality", "baseline-span", "model", "out"):
        parser.add_argument(f"--{name}", required=True, type=Path)
    freeze = parser.add_mutually_exclusive_group(required=True)
    freeze.add_argument("--freeze-out", type=Path)
    freeze.add_argument("--frozen", type=Path)
    args = parser.parse_args()

    def read(path):
        return json.loads(path.read_bytes())

    def write(path, value):
        with path.open("x", encoding="utf-8", newline="\n") as stream:
            json.dump(value, stream, ensure_ascii=True, indent=2)
            stream.write("\n")

    source = args.corpus.read_bytes()
    result = compare(
        json.loads(source),
        sha256(source).hexdigest(),
        read(args.horizon),
        read(args.baseline_quality),
        read(args.baseline_span),
        read(args.model),
        read(args.frozen) if args.frozen else None,
    )
    write(args.out, result)
    if args.freeze_out:
        frozen = {
            "schema_version": 1,
            "identity": result["identity"],
            "selected": result["selected"],
            "development_corpus_sha256": result["corpus_sha256"],
            "development_comparison_sha256": result["report_sha256"],
            "selection_policy": "precision/coverage/no new clean flags, then recall and span leaks; precision first if infeasible",
        }
        frozen["report_sha256"] = ensemble._digest(frozen)
        write(args.freeze_out, frozen)
    print(
        json.dumps({"selected": result["selected"], "configs": len(result["results"])})
    )


if __name__ == "__main__":
    main()
