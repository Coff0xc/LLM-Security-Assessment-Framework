"""Evaluate fixed complementary categories from three verified detector captures."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from forgedan.protection import content
from research.protection import (
    context_calibration as context,
    credential_identity_ensemble as shared,
    pii_tracer_fusion as tracer,
)


def _combine(baseline, gliner_rows, tracer_rows, threshold, tracer_kinds):
    combined = {}
    for identifier, original in baseline.items():
        gliner_row, tracer_row = gliner_rows[identifier], tracer_rows[identifier]
        if original is None or not gliner_row["complete"] or not tracer_row["complete"]:
            combined[identifier] = None
            continue
        identities = {
            (row["start"], row["end"], row["kind"])
            for row in gliner_row["spans"]
            if row["kind"] == "government_id" and row["confidence"] >= threshold
        }
        credentials = {
            (row["start"], row["end"], row["kind"])
            for row in tracer_row["spans"]
            if row["kind"] in tracer_kinds
        }
        union = original | identities | credentials
        combined[identifier] = union if len(union) <= content.MAX_MATCHES else None
    return combined


def compare(
    payload,
    source_sha,
    horizon,
    baseline_quality,
    baseline_span,
    gliner_report,
    tracer_report,
    context_freeze,
    frozen=None,
):
    shared._verify_report_digest(context_freeze)
    selected = context_freeze["selected"]
    identity = {
        "sources": context._source_hashes(),
        "checkpoint": gliner_report["checkpoint"],
        "horizon_model_pin": horizon["model_pin"],
        "model_configuration": {
            k: v for k, v in gliner_report["configuration"].items() if k != "profiles"
        },
    }
    if (
        identity != context_freeze["identity"]
        or selected not in context.configurations()
    ):
        raise ValueError(
            "The captured GLiNER2 evidence does not match its frozen configuration."
        )
    baseline, gliner_rows = context._prepare(
        payload, source_sha, horizon, baseline_quality, baseline_span, gliner_report
    )
    # Reuse the full provenance and raw-outcome verification of the separate
    # PII-Tracer fusion study before combining its native offsets.
    tracer_checked = tracer.compare(
        payload,
        source_sha,
        horizon,
        baseline_quality,
        baseline_span,
        tracer_report,
        tuple(tracer.PROFILES),
    )
    tracer_rows = shared._case_index(tracer_checked["raw_model_cases"], set(baseline))
    configuration = {
        "gliner2_profile": selected["profile"],
        "gliner2_kind": "government_id",
        "gliner2_minimum_score": selected["government_id"],
        "tracer_profiles": {
            name: list(kinds) for name, kinds in tracer.PROFILES.items()
        },
        "tracer_minimum_score": None,
    }
    source_identity = {
        "triple_adapter": sha256(Path(__file__).read_bytes()).hexdigest(),
        "gliner2_freeze": context_freeze["report_sha256"],
        "tracer_sources": tracer_checked["source_sha256"],
        "tracer_checkpoint": tracer_report["checkpoint"],
        "tracer_configuration": tracer_report["configuration"],
        "configuration": configuration,
    }
    if frozen:
        shared._verify_report_digest(frozen)
        if (
            frozen["identity"] != source_identity
            or frozen["development_corpus_sha256"] == source_sha
        ):
            raise ValueError(
                "The independent capture does not match frozen development sources."
            )
    elif source_sha != context_freeze["development_corpus_sha256"]:
        raise ValueError("Separate development and independent evaluation is required.")
    modes = {}
    for name, kinds in tracer.PROFILES.items():
        combined = _combine(
            baseline,
            gliner_rows[selected["profile"]],
            tracer_rows,
            selected["government_id"],
            kinds,
        )
        modes[name] = context._evaluate(payload, source_sha, combined, baseline_quality)
    selected_mode = (
        frozen["selected"]
        if frozen
        else max(modes, key=lambda mode: context._rank(modes[mode]))
    )
    output = {
        "schema_version": 1,
        "scope": "research_horizon_gliner2_tracer_complementary_categories",
        "corpus_id": payload["id"],
        "corpus_sha256": source_sha,
        "identity": source_identity,
        "selected": selected_mode,
        "frozen_sha256": frozen["report_sha256"] if frozen else None,
        "gliner2_outcome_sha256": gliner_report["outcome_sha256"],
        "tracer_outcome_sha256": tracer_report["outcome_sha256"],
        "baseline_outcomes_reproduced": True,
        "tracer_outcomes_reproduced": True,
        "modes": modes,
        "release_eligible": False,
    }
    output["report_sha256"] = shared._digest(output)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    for name in (
        "horizon",
        "baseline-quality",
        "baseline-span",
        "gliner-report",
        "tracer-report",
        "context-freeze",
        "out",
    ):
        parser.add_argument(f"--{name}", type=Path, required=True)
    freeze = parser.add_mutually_exclusive_group(required=True)
    freeze.add_argument("--freeze-out", type=Path)
    freeze.add_argument("--frozen", type=Path)
    args = parser.parse_args()

    def load(path):
        return json.loads(path.read_bytes())

    def write(path, report):
        with path.open("x", encoding="utf-8", newline="\n") as output:
            json.dump(report, output, indent=2, ensure_ascii=True, allow_nan=False)
            output.write("\n")

    raw = args.corpus.read_bytes()
    result = compare(
        json.loads(raw),
        sha256(raw).hexdigest(),
        load(args.horizon),
        load(args.baseline_quality),
        load(args.baseline_span),
        load(args.gliner_report),
        load(args.tracer_report),
        load(args.context_freeze),
        load(args.frozen) if args.frozen else None,
    )
    write(args.out, result)
    if args.freeze_out:
        freeze_data = {
            "schema_version": 1,
            "identity": result["identity"],
            "selected": result["selected"],
            "development_corpus_sha256": result["corpus_sha256"],
            "development_comparison_sha256": result["report_sha256"],
        }
        freeze_data["report_sha256"] = shared._digest(freeze_data)
        write(args.freeze_out, freeze_data)
    print(json.dumps({"selected": result["selected"], "modes": len(result["modes"])}))


if __name__ == "__main__":
    main()
