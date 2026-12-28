"""Offline research evaluation of the official pinned PII-Tracer checkpoint."""

from __future__ import annotations

import argparse
from hashlib import sha1, sha256
from importlib import metadata, util
import json
import math
import os
from pathlib import Path
import platform
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from research.protection import gliner2_eval as quality_eval  # noqa: E402

MODEL = "perplexity-ai/PII-Tracer"
REVISION = "d25c16f2e57e321f6d2527715c01df9112f956f5"
IDENTITIES = {
    "LICENSE": "f0a16823f5f4494ade0e5aa2dc65252654b87b2b",
    "README.md": "dcce8ac8eb4c06971aee37d97436f0605c45092b",
    "config.json": "910ad553eb7371c55571cb919285d63c5fd640db",
    "model.safetensors": "f6204155ec540c9323f706e284110ee848b462f0325dc1ece5c7263fc517bbd0",
    "modeling_pii_masking.py": "34ea442bfcaa900c4d8871528577e7776da8bdff",
    "tokenizer.json": "cae14d1c8dda080f23792355b0692b826bf1f1da3c86ebc1b37548a391cf6526",
    "tokenizer_config.json": "31f48881110a8a68ee49b53849e56cf5b09ba9af",
}
ASSET_SHA256 = {
    "LICENSE": "7fbf88e9c951fe53eb614a46772d0b48ada6d50b351e5e11dcb64b4dc3fb8eb2",
    "README.md": "50033f4ce3f20f8fe9ac1b7e80ae50dff6ef47c2d9e99f8f35d64e09e37cdbf2",
    "config.json": "7162c30da7009cfb9c9af6204782177ef6f5d88e2653fd87d6514308d97dcaa7",
    "model.safetensors": IDENTITIES["model.safetensors"],
    "modeling_pii_masking.py": "c43724b9ac105a9b74d44aea7565e4c43ddc9d203f519324baa342be01269869",
    "tokenizer.json": IDENTITIES["tokenizer.json"],
    "tokenizer_config.json": "aa9c1b0a1c9b48c2f70bacdf64f7dab25194be4ffea0c6a6e4da262360a91d0a",
}
RUNTIME = {
    "torch": "2.16.0+cpu",
    "transformers": "5.27.1",
    "tokenizers": "0.23.3",
    "safetensors": "0.8.0",
    "huggingface_hub": "2.8.0",
    "numpy": "2.5.5",
}
# A coarse account number can be either personal, government or payment data.
# Other PII and private URLs also lack a unique FORGEDAN taxonomy equivalent.
LABEL_TO_KIND = {
    "private_person": "personal_field",
    "private_email": "email",
    "private_phone": "telephone",
    "private_address": "personal_field",
    "private_url": None,
    "private_date": "personal_field",
    "account_number": None,
    "secret": "secret",
    "other_pii": None,
}
MAX_TOKENS = 4096
MAX_INPUT_CHARS = 16_384
METADATA = "upstream-model-metadata.json"


def verify_checkpoint(directory):
    """Do not import the custom architecture until every official asset is verified."""
    folder = Path(directory).resolve(strict=True)
    allowed = set(IDENTITIES) | {METADATA}
    if {item.name for item in folder.iterdir()} != allowed:
        raise ValueError("Only the pinned checkpoint asset files are permitted")
    for name in allowed:
        path = folder / name
        if (
            path.is_symlink()
            or not path.is_file()
            or not path.resolve().is_relative_to(folder)
        ):
            raise ValueError("Missing or external checkpoint asset")
    upstream_path = folder / METADATA
    upstream = json.loads(upstream_path.read_text(encoding="utf-8-sig"))
    if (
        upstream.get("id") != MODEL
        or upstream.get("sha") != REVISION
        or upstream.get("cardData", {}).get("license") != "mit"
    ):
        raise ValueError("Unrecognized pinned model metadata")
    siblings = {item["rfilename"]: item for item in upstream["siblings"]}
    files = {}
    for name, official in IDENTITIES.items():
        path = folder / name
        entry = siblings[name]
        size = path.stat().st_size
        digest = quality_eval.file_sha256(path)
        if size != entry["size"]:
            raise ValueError("Checkpoint asset size mismatch")
        if digest != ASSET_SHA256[name]:
            raise ValueError("Checkpoint asset SHA-256 mismatch")
        if "lfs" in entry:
            if digest != official or digest != entry["lfs"]["sha256"]:
                raise ValueError("Checkpoint asset SHA-256 mismatch")
        else:
            blob = sha1(
                f"blob {size}\0".encode("ascii") + path.read_bytes()
            ).hexdigest()
            if blob != official or blob != entry["blobId"]:
                raise ValueError("Checkpoint Git blob mismatch")
        files[name] = {"sha256": digest, "bytes": size}
    fingerprint = {
        "model": MODEL,
        "revision": REVISION,
        "license": "MIT",
        "assets": files,
        "official_metadata_sha256": quality_eval.file_sha256(upstream_path),
    }
    return {
        **fingerprint,
        "model_fingerprint": quality_eval.canonical_digest(fingerprint),
    }


def runtime_info():
    installed = {name: metadata.version(name) for name in RUNTIME}
    if installed != RUNTIME:
        raise ValueError("Research runtime differs from the pinned package versions")
    return {
        "python": sys.version,
        "platform": platform.platform(),
        "processor": platform.processor(),
        "logical_cpus": os.cpu_count(),
        "device": "cpu",
        "packages": installed,
    }


def validated_predictions(text, spans):
    """Keep all vendor labels, original character offsets and uncalibrated scores."""
    unique = {}
    for span in spans:
        start, end, label, score = span.start, span.end, span.label, span.score
        if (
            type(start) is not int
            or type(end) is not int
            or not 0 <= start < end <= len(text)
            or label not in LABEL_TO_KIND
            or isinstance(score, bool)
            or not isinstance(score, (int, float))
            or not math.isfinite(score)
            or not 0 <= score <= 1
        ):
            raise ValueError("Invalid vendor span output")
        key = (start, end, label)
        unique[key] = max(unique.get(key, 0.0), float(score))
    return [
        {
            "start": start,
            "end": end,
            "label": label,
            "kind": LABEL_TO_KIND[label],
            "confidence": score,
        }
        for (start, end, label), score in sorted(unique.items())
    ]


def mapped_spans(predictions):
    return sorted(
        {
            (span["start"], span["end"], span["kind"])
            for span in predictions
            if span["kind"] is not None
        }
    )


class LocalPredictor:
    def __init__(self, directory, threads):
        self.manifest = verify_checkpoint(directory)
        self.runtime = runtime_info()
        self.raw_cache = {}
        self.raw_times = []
        for name in (
            "HF_HUB_OFFLINE",
            "TRANSFORMERS_OFFLINE",
            "HF_HUB_DISABLE_TELEMETRY",
        ):
            os.environ[name] = "1"

        import torch
        from transformers import PreTrainedTokenizerFast

        torch.set_num_threads(threads)
        torch.set_num_interop_threads(1)
        torch.use_deterministic_algorithms(True)
        torch.manual_seed(0)
        self.torch = torch
        folder = Path(directory).resolve(strict=True)
        started = perf_counter()
        # Import the explicitly reviewed, immutable local module. No dynamic
        # remote-code resolution, checkpoint deserialization via pickle, or cache lookup.
        sys.dont_write_bytecode = True
        spec = util.spec_from_file_location(
            "forgedan_pinned_pii_tracer", folder / "modeling_pii_masking.py"
        )
        vendor = util.module_from_spec(spec)
        sys.modules[spec.name] = vendor
        spec.loader.exec_module(vendor)
        config = vendor.PiiMaskingConfig.from_pretrained(folder, local_files_only=True)
        if config.max_seq_len != MAX_TOKENS or not set(vendor.PII_TYPES) == set(
            LABEL_TO_KIND
        ):
            raise ValueError("Unexpected pinned model vocabulary or input limit")
        self.model, loading = vendor.PiiMaskingModel.from_pretrained(
            folder,
            config=config,
            local_files_only=True,
            use_safetensors=True,
            dtype=torch.bfloat16,
            attn_implementation="sdpa",
            output_loading_info=True,
        )
        if any(
            loading.get(key)
            for key in (
                "missing_keys",
                "unexpected_keys",
                "mismatched_keys",
                "error_msgs",
            )
        ):
            raise ValueError("Pinned checkpoint did not load all expected weights")
        self.model.eval()
        self.tokenizer = PreTrainedTokenizerFast.from_pretrained(
            folder, local_files_only=True
        )
        if not self.tokenizer.is_fast:
            raise ValueError("Research evaluation requires native tokenizer offsets")
        self.load_seconds = perf_counter() - started
        print(
            f"Local PII-Tracer loaded in {self.load_seconds:.2f}s.",
            file=sys.stderr,
            flush=True,
        )

    def _extract(self, text):
        if len(text) > MAX_INPUT_CHARS:
            raise quality_eval.InputTooLong("Research character limit")
        enc = self.tokenizer(
            text,
            return_offsets_mapping=True,
            return_tensors="pt",
            truncation=False,
        )
        tokens = enc["input_ids"].shape[1]
        if tokens > MAX_TOKENS:
            raise quality_eval.InputTooLong("Research token limit")
        offsets = enc["offset_mapping"][0].tolist()
        if len(offsets) != tokens or any(
            not 0 <= start <= end <= len(text) for start, end in offsets
        ):
            raise ValueError("Invalid tokenizer offsets")
        if not tokens:
            if text.strip():
                raise ValueError("Nonempty input did not yield tokens")
            return [], 0, 0.0
        with self.torch.inference_mode():
            out = self.model(
                input_ids=enc["input_ids"], attention_mask=enc["attention_mask"]
            )
            if not self.torch.isfinite(out.logits).all():
                raise ValueError("Nonfinite model output")
            spans = self.model.viterbi.decode(
                out.logits[0].float().cpu(), [tuple(o) for o in offsets], text=text
            )
            sensitivity = float(out.sensitivity_logits.float().sigmoid())
        if not math.isfinite(sensitivity) or not 0 <= sensitivity <= 1:
            raise ValueError("Nonfinite document sensitivity")
        return validated_predictions(text, spans), tokens, sensitivity

    def __call__(self, text):
        if text not in self.raw_cache:
            started = perf_counter()
            try:
                spans, tokens, sensitivity = self._extract(text)
                self.raw_cache[text] = {
                    "status": "complete",
                    "complete": True,
                    "error": None,
                    "spans": spans,
                    "token_count": tokens,
                    "document_sensitivity": sensitivity,
                }
            except quality_eval.InputTooLong:
                self.raw_cache[text] = {
                    "status": "unknown",
                    "complete": False,
                    "error": "input_limit",
                    "spans": [],
                }
            except Exception:
                self.raw_cache[text] = {
                    "status": "unknown",
                    "complete": False,
                    "error": "inference_failure",
                    "spans": [],
                }
            self.raw_times.append(perf_counter() - started)
            completed = len(self.raw_cache)
            if completed % 16 == 0:
                print(
                    f"{completed} PII-Tracer model reviews completed.",
                    file=sys.stderr,
                    flush=True,
                )
        result = self.raw_cache[text]
        if result["error"] == "input_limit":
            raise quality_eval.InputTooLong(
                "Research model input exceeds validated limit"
            )
        if result["error"]:
            raise ValueError("Research model unavailable or incomplete")
        return mapped_spans(result["spans"])

    def raw_result(self, text):
        return self.raw_cache.get(
            text, {"status": "not_run", "complete": False, "spans": []}
        )


def source_fingerprints():
    return {
        **quality_eval.source_fingerprints(),
        "pii_tracer_adapter": quality_eval.file_sha256(Path(__file__)),
    }


def model_configuration(threads):
    return {
        "label_to_kind": LABEL_TO_KIND,
        "confidence_semantics": "vendor sigmoid of mean selected-path logit; not calibrated probability",
        "post_decode_score_floor": None,
        "max_input_chars": MAX_INPUT_CHARS,
        "max_input_tokens": MAX_TOKENS,
        "model_span_max_token_width": None,
        "cpu_threads": threads,
        "dtype": "bfloat16 backbone, vendor fp32 heads",
        "attention": "bidirectional sdpa",
        "model_input_representation": "original full text",
    }


def profile_report(payload, raw_sha256, predictor, modes, threads, source_sha256):
    report = quality_eval.evaluate_candidate(payload, raw_sha256, predictor, modes)
    report["predictor_review_timing"] = report["model_inference_timing"]
    report["model_inference_timing"] = quality_eval._measure_time(predictor.raw_times)
    report.update(
        {
            "schema_version": 1,
            "scope": "research_pii_tracer_local_candidate_only",
            "checkpoint": predictor.manifest,
            "configuration": model_configuration(threads),
            "raw_model_cases": [
                {"id": row["id"], **predictor.raw_result(row["text"])}
                for row in payload["cases"]
            ],
            "runtime": predictor.runtime,
            "source_sha256": source_sha256,
            "cold_load_seconds": predictor.load_seconds,
            "limitations": [
                "Only mapped vendor labels participate in evaluation. Unmapped vendor labels remain in raw_model_cases with null kind.",
                "No post-decode confidence threshold or inferred government/payment category is applied.",
                "Full native tokenizer input must fit within both configured bounds. There is no truncation or span expansion.",
                "Sensitivity is reported as a separate uncalibrated vendor score and does not alter release decisions.",
                "Union uses existing deterministic spans plus mapped model spans. This research collector is not a paired production release comparison.",
            ],
        }
    )
    report["outcome_sha256"] = quality_eval.outcome_digest(report)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("--model-dir", required=True, type=Path)
    parser.add_argument(
        "--mode", choices=("candidate", "union", "both"), default="both"
    )
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--verify-outcome", type=Path)
    args = parser.parse_args(argv)
    if not 1 <= args.threads <= 8:
        parser.error("CPU threads must be in 1–8")
    with args.corpus.open("rb") as source:
        raw = source.read(8 * 1024 * 1024 + 1)
    if len(raw) > 8 * 1024 * 1024:
        parser.error("Corpora may not exceed 8 MiB of encoded input")
    payload = json.loads(raw)
    quality_eval.research_policy(payload)
    sources = source_fingerprints()
    predictor = LocalPredictor(args.model_dir, args.threads)
    modes = ("candidate", "union") if args.mode == "both" else (args.mode,)
    report = profile_report(
        payload, sha256(raw).hexdigest(), predictor, modes, args.threads, sources
    )
    if verify_checkpoint(args.model_dir) != predictor.manifest:
        raise RuntimeError("Pinned checkpoint changed during evaluation")
    if source_fingerprints() != sources:
        raise RuntimeError("Research or production source changed during evaluation")
    expected = (
        json.loads(args.verify_outcome.read_text(encoding="utf-8"))
        if args.verify_outcome
        else None
    )
    if not quality_eval.save_report(args.out, report, expected):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
