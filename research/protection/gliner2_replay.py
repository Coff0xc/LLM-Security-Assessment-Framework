"""Replay a frozen GLiNER2 profile twice using one verified model load."""

from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from research.protection import gliner2_eval as evaluator  # noqa: E402


def make_receipt(first, replay, driver_sha256):
    return {
        "schema_version": 1,
        "scope": "research_same_loaded_model_fresh_prediction_cache",
        "replay_driver_sha256": driver_sha256,
        "source_sha256": first["source_sha256"],
        "checkpoint_fingerprint": first["checkpoint"]["model_fingerprint"],
        "corpus_sha256": first["corpus_sha256"],
        "configuration": first["configuration"],
        "first_outcome_sha256": first["outcome_sha256"],
        "replay_outcome_sha256": replay["outcome_sha256"],
        "first_report_sha256": first["report_sha256"],
        "replay_report_sha256": replay["report_sha256"],
        "first_model_review_count": first["model_inference_timing"]["review_count"],
        "replay_model_review_count": replay["model_inference_timing"]["review_count"],
        "outcome_matches": first["outcome_sha256"] == replay["outcome_sha256"],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("--model-dir", type=Path, required=True)
    parser.add_argument(
        "--checkpoint", choices=tuple(evaluator.CHECKPOINTS), default="pii"
    )
    parser.add_argument(
        "--mode", choices=("candidate", "union", "both"), default="both"
    )
    parser.add_argument("--threshold", type=float, default=0.5)
    parser.add_argument("--personal-threshold", type=float)
    parser.add_argument(
        "--word-splitter", choices=("whitespace", "script-aware"), default="whitespace"
    )
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--replay-out", type=Path, required=True)
    parser.add_argument("--receipt-out", type=Path, required=True)
    args = parser.parse_args(argv)
    personal_threshold = (
        args.threshold if args.personal_threshold is None else args.personal_threshold
    )
    if not 0 < args.threshold <= personal_threshold <= 1 or not 1 <= args.threads <= 8:
        parser.error(
            "thresholds must be in (0,1] with personal >= raw, CPU threads in 1–8"
        )
    if (
        len({path.resolve() for path in (args.out, args.replay_out, args.receipt_out)})
        != 3
    ):
        parser.error("report, replay and receipt require distinct paths")
    with args.corpus.open("rb") as source:
        raw = source.read(8 * 1024 * 1024 + 1)
    if len(raw) > 8 * 1024 * 1024:
        parser.error("Corpora may not exceed 8 MiB of encoded input")
    payload = json.loads(raw)
    evaluator.research_policy(payload)
    source_sha = evaluator.source_fingerprints()
    driver_sha = evaluator.file_sha256(Path(__file__))
    predictor = evaluator.LocalPredictor(
        args.model_dir,
        args.checkpoint,
        args.threshold,
        args.threads,
        args.word_splitter,
        personal_threshold,
    )
    modes = ("candidate", "union") if args.mode == "both" else (args.mode,)
    first = evaluator.profile_report(
        payload, sha256(raw).hexdigest(), predictor, modes, args.threads, source_sha
    )
    # Discard offsets, errors and timing together. The model stays loaded,
    # but each case actually invokes its neural decoder again.
    predictor.raw_cache.clear()
    predictor.raw_times.clear()
    replay = evaluator.profile_report(
        payload, sha256(raw).hexdigest(), predictor, modes, args.threads, source_sha
    )
    if (
        evaluator.verify_checkpoint(args.model_dir, args.checkpoint)
        != predictor.manifest
    ):
        raise RuntimeError("Pinned checkpoint changed during replay")
    if (
        evaluator.source_fingerprints() != source_sha
        or evaluator.file_sha256(Path(__file__)) != driver_sha
    ):
        raise RuntimeError("Source changed during replay")
    evaluator.save_report(args.out, first)
    evaluator.save_report(args.replay_out, replay, first)
    receipt = make_receipt(first, replay, driver_sha)
    receipt["receipt_sha256"] = evaluator.canonical_digest(receipt)
    args.receipt_out.parent.mkdir(parents=True, exist_ok=True)
    args.receipt_out.write_text(
        json.dumps(receipt, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    print(json.dumps(receipt, ensure_ascii=True), flush=True)
    if not receipt["outcome_matches"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
