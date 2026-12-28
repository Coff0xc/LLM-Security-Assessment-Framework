"""Run the pinned PII-Tracer model twice with entirely fresh prediction caches."""

from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from research.protection import (  # noqa: E402
    gliner2_eval as shared,
    gliner2_replay as receipt_builder,
    pii_tracer_eval as tracer,
)


def fresh_replay(payload, raw_sha256, predictor, modes, threads, sources):
    """The second evaluation invokes the model after all raw caches are discarded."""
    if predictor.raw_cache or predictor.raw_times:
        raise ValueError("Replay requires an unused local predictor")
    first = tracer.profile_report(
        payload, raw_sha256, predictor, modes, threads, sources
    )
    predictor.raw_cache.clear()
    predictor.raw_times.clear()
    replay = tracer.profile_report(
        payload, raw_sha256, predictor, modes, threads, sources
    )
    return first, replay


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("--model-dir", type=Path, required=True)
    parser.add_argument(
        "--mode", choices=("candidate", "union", "both"), default="both"
    )
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--replay-out", type=Path, required=True)
    parser.add_argument("--receipt-out", type=Path, required=True)
    args = parser.parse_args(argv)
    if not 1 <= args.threads <= 8:
        parser.error("CPU threads must be in 1–8")
    if (
        len(
            {
                path.resolve()
                for path in (args.corpus, args.out, args.replay_out, args.receipt_out)
            }
        )
        != 4
    ):
        parser.error("Corpus, reports and receipt require distinct paths")
    with args.corpus.open("rb") as source:
        raw = source.read(8 * 1024 * 1024 + 1)
    if len(raw) > 8 * 1024 * 1024:
        parser.error("Corpora may not exceed 8 MiB of encoded input")
    payload = json.loads(raw)
    shared.research_policy(payload)
    sources = tracer.source_fingerprints()
    driver_sha = shared.file_sha256(Path(__file__))
    builder_sha = shared.file_sha256(Path(receipt_builder.__file__))
    predictor = tracer.LocalPredictor(args.model_dir, args.threads)
    modes = ("candidate", "union") if args.mode == "both" else (args.mode,)
    first, replay = fresh_replay(
        payload, sha256(raw).hexdigest(), predictor, modes, args.threads, sources
    )
    if tracer.verify_checkpoint(args.model_dir) != predictor.manifest:
        raise RuntimeError("Pinned checkpoint changed during replay")
    if (
        tracer.source_fingerprints() != sources
        or shared.file_sha256(Path(__file__)) != driver_sha
        or shared.file_sha256(Path(receipt_builder.__file__)) != builder_sha
        or shared.file_sha256(args.corpus) != sha256(raw).hexdigest()
    ):
        raise RuntimeError(
            "Research driver, corpus or evaluator source changed during replay"
        )
    shared.save_report(args.out, first)
    matched = shared.save_report(args.replay_out, replay, first)
    receipt = receipt_builder.make_receipt(first, replay, driver_sha)
    receipt["receipt_builder_sha256"] = builder_sha
    receipt["receipt_sha256"] = shared.canonical_digest(receipt)
    args.receipt_out.parent.mkdir(parents=True, exist_ok=True)
    args.receipt_out.write_text(
        json.dumps(receipt, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    if not matched:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
