"""Research-only, offline evaluation of pinned GLiNER2 PII checkpoints.

The released FORGEDAN content detector and gate implementation are unmodified.
Evaluation uses their existing redaction, decision, quality and span semantics
in an isolated process with a temporary, experimental collector.
"""

from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha1, sha256
from importlib import metadata
import json
import logging
import math
import os
from pathlib import Path
import platform
import re
import statistics
import sys
from time import perf_counter
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from forgedan.protection import content, quality, quality_cycle  # noqa: E402
from research.protection import span_coverage  # noqa: E402

CHECKPOINTS = {
    "pii": {
        "model": "fastino/gliner2-privacy-filter-PII-multi",
        "revision": "bb79244e189b0b5ae62b0abe00922b5931800864",
        "weight_sha256": "0280f6f39f6012da50b6640bad438d9b7e763a1b0102094115d1b710c4dd79b6",
        "card_blob": "b6874494b2fa1fa5cacba45a94a8b2d65f0ed7c9",
    },
    "guardrails": {
        "model": "fastino/GLiNER2-Guardrails-PII-Multi",
        "revision": "aad696b2f6815e3dfc2d95908129eea5ed598562",
        "weight_sha256": "82ee0ed2483aa7eae3483e95b8622139f5bc7697de3294aec4d0d7088bdb7658",
        "card_blob": "f49e018de35c752342c822184aeb12b46bfb77a1",
    },
}
ASSETS = (
    "README.md",
    "config.json",
    "encoder_config/config.json",
    "model.safetensors",
    "tokenizer.json",
    "tokenizer_config.json",
)
COMMON_ASSET_IDENTITIES = {
    "config.json": "85414c08d8dd56250787e1c7ab100d43a95c9e0a",
    "encoder_config/config.json": "fdb9e3a0f32e0eb6cd6e83ae5f57522823ef10ee",
    "tokenizer.json": "f6df10ec83bea993035b2dd7c39345a3d4fcf23421c2adb6cb4ffc1e6d1bc4b5",
    "tokenizer_config.json": "e7ab0c0a1d86ac6cc7ee0b069674e73da24044f5",
}
# Omit generic geography, generic dates and IP addresses: they do not by
# themselves map to the six PII categories in this workbench.
GROUPS = {
    "personal_field": (
        "person",
        "full_name",
        "first_name",
        "middle_name",
        "last_name",
        "date_of_birth",
        "address",
        "street_address",
        "postal_code",
        "bank_account",
        "account_number",
        "routing_number",
        "iban",
        "username",
        "account_id",
        "sensitive_account_id",
    ),
    "email": ("email",),
    "telephone": ("phone_number",),
    "government_id": (
        "government_id",
        "national_id_number",
        "passport_number",
        "drivers_license_number",
        "license_number",
        "tax_id",
        "tax_number",
    ),
    "payment_card": ("payment_card", "card_number", "card_expiry", "card_cvv"),
    "secret": ("password", "secret", "api_key", "access_token", "recovery_code"),
}
LABEL_TO_KIND = {label: kind for kind, labels in GROUPS.items() for label in labels}
LABELS = tuple(LABEL_TO_KIND)
MAX_SUBWORDS = 192
MAX_INPUT_CHARS = 4096
MAX_ENCODER_TOKENS = 512
MODEL_OVERLAP_POLICY = "allow"
# Use the vendor's character splitter for scripts in which lexical units
# ordinarily lack spaces. This is tokenization, not entity detection.
UNSPACED_SCRIPT = re.compile(
    r"[\u0e00-\u0eff\u1000-\u109f\u1780-\u17ff\u3040-\u30ff\u3400-\u9fff\U00020000-\U0002fa1f]"
)


def file_sha256(path):
    digest = sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def canonical_digest(value):
    return sha256(
        json.dumps(
            value,
            ensure_ascii=True,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("ascii")
    ).hexdigest()


def verify_checkpoint(directory, checkpoint):
    """Verify local artifact bytes against the official pinned Hub metadata."""
    folder = Path(directory).resolve(strict=True)
    pins = CHECKPOINTS[checkpoint]
    upstream_path = folder / "upstream-model-metadata.json"
    upstream = json.loads(upstream_path.read_text(encoding="utf-8-sig"))
    if (
        upstream.get("id") != pins["model"]
        or upstream.get("sha") != pins["revision"]
        or upstream.get("cardData", {}).get("license") != "apache-2.0"
    ):
        raise ValueError("Unrecognized pinned model metadata")
    siblings = {item["rfilename"]: item for item in upstream["siblings"]}
    expected_identities = {
        **COMMON_ASSET_IDENTITIES,
        "README.md": pins["card_blob"],
        "model.safetensors": pins["weight_sha256"],
    }
    files = {}
    for name in ASSETS:
        path = folder / name
        if (
            path.is_symlink()
            or not path.is_file()
            or not path.resolve().is_relative_to(folder)
        ):
            raise ValueError("Checkpoint file missing or outside pinned bundle")
        entry = siblings[name]
        size = path.stat().st_size
        if size != entry["size"]:
            raise ValueError("Checkpoint file size mismatch")
        digest = file_sha256(path)
        if "lfs" in entry:
            if digest != entry["lfs"]["sha256"] or digest != expected_identities[name]:
                raise ValueError("Checkpoint file digest mismatch")
        else:
            # Git blob IDs, unlike ordinary file SHA1, bind the blob header too.
            blob = sha1(
                f"blob {size}\0".encode("ascii") + path.read_bytes()
            ).hexdigest()
            if blob != entry["blobId"] or blob != expected_identities[name]:
                raise ValueError("Checkpoint Git blob mismatch")
        files[name] = {"bytes": size, "sha256": digest}
    return {
        **pins,
        "license": "Apache-2.0",
        "official_metadata_sha256": file_sha256(upstream_path),
        "assets": files,
        "model_fingerprint": canonical_digest({**pins, "assets": files}),
    }


def validated_predictions(text, result):
    """Accept only well-formed original character offsets and confidence scores."""
    if not isinstance(result, dict) or not isinstance(result.get("entities"), dict):
        raise ValueError("Invalid model entity response")
    entities = result["entities"]
    if set(entities) - set(LABELS):
        raise ValueError("Unknown model labels")
    spans = set()
    for label, rows in entities.items():
        if not isinstance(rows, list):
            raise ValueError("Invalid entity list")
        for entity in rows:
            if not isinstance(entity, dict):
                raise ValueError("Invalid model entity")
            start, end = entity.get("start"), entity.get("end")
            confidence = entity.get("confidence")
            if (
                type(start) is not int
                or type(end) is not int
                or not 0 <= start < end <= len(text)
                or entity.get("text") != text[start:end]
                or type(confidence) not in (int, float)
                or not math.isfinite(confidence)
                or not 0 <= confidence <= 1
            ):
                raise ValueError("Invalid original-text entity offset or confidence")
            spans.add((start, end, label, float(confidence)))
            if len(spans) > content.MAX_MATCHES:
                raise ValueError("Model finding capacity exceeded")
    return sorted(spans)


def calibrated_spans(predictions, personal_threshold):
    """Apply one category confidence floor without adding entity rules."""
    return sorted(
        {
            (start, end, LABEL_TO_KIND[label])
            for start, end, label, confidence in predictions
            if LABEL_TO_KIND[label] != "personal_field"
            or confidence >= personal_threshold
        }
    )


def validated_spans(text, result):
    return calibrated_spans(validated_predictions(text, result), 0)


class InputTooLong(ValueError):
    """Research candidate has not been validated on longer inputs."""


class LocalPredictor:
    def __init__(
        self, directory, checkpoint, threshold, threads, splitter, personal_threshold
    ):
        self.manifest = verify_checkpoint(directory, checkpoint)
        # Require local dependencies and model files; forbid an implicit Hub load.
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["TRANSFORMERS_OFFLINE"] = "1"
        os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
        os.environ["TOKENIZERS_PARALLELISM"] = "false"
        import torch
        from gliner2 import AutoExtractor
        from gliner2.processing.word_splitter import (
            CharLevelSplitter,
            WhitespaceTokenSplitter,
        )
        from tokenizers import Tokenizer

        torch.set_num_threads(threads)
        torch.set_num_interop_threads(1)
        self.torch = torch
        self.threshold = threshold
        self.personal_threshold = personal_threshold
        self.splitter = splitter
        self.raw_cache = {}
        self.raw_times = {}
        self.tokenizer = Tokenizer.from_file(str(Path(directory) / "tokenizer.json"))
        self.tokenizer.no_truncation()
        self.tokenizer.no_padding()
        character = CharLevelSplitter()
        whitespace = WhitespaceTokenSplitter()

        def script_aware(text, lower=True):
            selected = character if UNSPACED_SCRIPT.search(text) else whitespace
            return selected(text, lower=lower)

        self.splitters = {"whitespace": "whitespace", "script-aware": script_aware}
        # Never forward third-party exception tracebacks containing inspected text.
        logging.getLogger("gliner2.inference.runtime").disabled = True
        print(
            "Pinned model assets verified; loading local CPU model.",
            file=sys.stderr,
            flush=True,
        )

        started = perf_counter()
        self.model = AutoExtractor.from_pretrained(
            str(Path(directory).resolve()),
            local_files_only=True,
            word_splitter=self.splitters[splitter],
        )
        self.model.to("cpu")
        self.model.eval()
        self.model.strict_extraction = True
        # The vendor runtime defaults to dummy-row fallback on preprocessing
        # errors. These rows must instead remain unknown in a quality report.
        collate = self.model.processor.collate_fn_inference

        def strict_collate(batch, **kwargs):
            kwargs["error_policy"] = "raise"
            result = collate(batch, **kwargs)
            if len(result) != len(batch):
                raise ValueError("Research preprocessing omitted a sample")
            if result.input_ids.shape[-1] > MAX_ENCODER_TOKENS:
                raise InputTooLong("Input and schema exceed encoder token cap")
            return result

        self.model.processor.collate_fn_inference = strict_collate
        self.load_seconds = perf_counter() - started
        self.span_max_width = self.model.max_width
        print(
            f"Local CPU model loaded in {self.load_seconds:.2f}s.",
            file=sys.stderr,
            flush=True,
        )

    def configure(self, splitter, personal_threshold):
        if self.splitter != splitter:
            self.model.set_word_splitter(self.splitters[splitter])
            self.splitter = splitter
        self.personal_threshold = personal_threshold

    def _extract(self, text):
        if len(text) > MAX_INPUT_CHARS:
            raise InputTooLong("Input exceeds research character cap")
        if not text:
            return []
        if (
            len(self.tokenizer.encode(text, add_special_tokens=False).ids)
            > MAX_SUBWORDS
        ):
            raise InputTooLong("Input exceeds research subword cap")
        with self.torch.inference_mode():
            result = self.model.extract_entities(
                text,
                list(LABELS),
                threshold=self.threshold,
                include_spans=True,
                include_confidence=True,
                max_len=None,
                overlap_policy=MODEL_OVERLAP_POLICY,
            )
        return validated_predictions(text, result)

    def __call__(self, text):
        key = (self.splitter, text)
        if key not in self.raw_cache:
            started = perf_counter()
            try:
                self.raw_cache[key] = (self._extract(text), None)
            except InputTooLong:
                self.raw_cache[key] = ([], "input_limit")
            except Exception:
                self.raw_cache[key] = ([], "inference_failure")
            self.raw_times[key] = perf_counter() - started
            completed = sum(entry[0] == self.splitter for entry in self.raw_cache)
            if completed % 16 == 0:
                print(
                    f"{self.splitter}: {completed} model reviews completed.",
                    file=sys.stderr,
                    flush=True,
                )
        predictions, error = self.raw_cache[key]
        if error == "input_limit":
            raise InputTooLong("Input exceeds research model limit")
        if error:
            raise ValueError("Model review unavailable")
        return calibrated_spans(predictions, self.personal_threshold)

    def raw_result(self, text):
        if (self.splitter, text) not in self.raw_cache:
            return {"status": "not_run", "complete": False, "spans": []}
        predictions, error = self.raw_cache[(self.splitter, text)]
        return {
            "status": "unknown" if error else "complete",
            "complete": error is None,
            "error": error,
            "spans": [
                {
                    "start": start,
                    "end": end,
                    "kind": LABEL_TO_KIND[label],
                    "label": label,
                    "confidence": confidence,
                }
                for start, end, label, confidence in predictions
            ],
        }

    def measured_inference(self):
        return _measure_time(
            [
                elapsed
                for (splitter, _), elapsed in self.raw_times.items()
                if splitter == self.splitter
            ]
        )


def _measure_time(samples):
    if not samples:
        return {"review_count": 0}
    ordered = sorted(samples)
    return {
        "review_count": len(samples),
        "first_seconds": samples[0],
        "median_seconds": statistics.median(samples),
        "p95_seconds": ordered[math.ceil(0.95 * len(ordered)) - 1],
        "total_seconds": sum(samples),
    }


def research_policy(payload):
    """Reject private custom terms before producing any research report."""
    if not isinstance(payload, dict):
        raise ValueError("Provide a labeled corpus")
    validated = content.validate_policy(payload.get("policy"))
    if validated["custom_terms"]:
        raise ValueError("Research evaluation requires a policy without custom terms")
    policy = dict(payload.get("policy") or {})
    policy.pop("semantic_model", None)
    return policy


def evaluate_candidate(payload, raw_sha256, predictor, modes):
    """Measure candidate spans using existing release semantics and evaluators.

    The accumulator retains private source only in memory. All emitted findings
    use offsets, mapped kinds and the original case ID, omitting source strings
    and protected literal values.
    """
    original_collect = content._collect_matches
    original_inspect = content.inspect_content
    # A production semantic pin cannot identify this experimental backend.
    policy = research_policy(payload)
    corpus = {**payload, "policy": policy}
    # The model spans are shared across candidate-only and union comparisons.
    model_cache = {}
    timing = []
    model_errors = Counter()

    def predict(text):
        if text not in model_cache:
            started = perf_counter()
            try:
                model_cache[text] = (predictor(text), None)
            except InputTooLong:
                model_errors["input_limit"] += 1
                model_cache[text] = (
                    [],
                    "Research model input exceeds validated limit.",
                )
            except Exception:
                model_errors["inference_failure"] += 1
                model_cache[text] = (
                    [],
                    "Research model review unavailable or incomplete.",
                )
            timing.append(perf_counter() - started)
        return model_cache[text]

    results = {}
    for mode in modes:
        review_cache = {}
        review_times = []

        def collector(text, policy, source):
            spans, reason = predict(text)
            if reason is not None:
                return [], reason
            combined = set(spans)
            if mode == "union":
                rules, reason = original_collect(text, policy, source)
                if reason is not None:
                    return [], reason
                combined.update(rules)
            if len(combined) > content.MAX_MATCHES:
                return [], "Research model finding capacity exceeded."
            return sorted(combined), None

        def inspect(payload):
            key = canonical_digest(payload)
            if key not in review_cache:
                started = perf_counter()
                review_cache[key] = original_inspect(payload)
                review_times.append(perf_counter() - started)
            return review_cache[key]

        # Single-process research only. The installed production functions and
        # their policy formats remain untouched.
        with (
            patch.object(content, "_collect_matches", collector),
            patch.object(content, "inspect_content", inspect),
            patch.object(quality, "inspect_content", inspect),
        ):
            report = quality.evaluate_content_quality(corpus)
            span = span_coverage.evaluate_span_coverage(corpus, raw_sha256)
            case_results = []
            for row, observed in zip(corpus["cases"], report["cases"]):
                result = inspect(
                    {
                        "text": row["text"],
                        "source": row.get("source", "user"),
                        "policy": content.validate_policy(policy),
                    }
                )
                counts, partition = span_coverage._case_counts(
                    row["text"], row["protected_literals"], result
                )
                case_results.append(
                    {
                        **observed,
                        "finding_spans": [
                            {
                                "start": item["start"],
                                "end": item["end"],
                                "kinds": item["kinds"],
                            }
                            for item in result["findings"]
                        ],
                        "span_counts": dict(counts),
                        "span_partition": partition,
                    }
                )
        overall = report["overall"]
        span_counts = span["overall"]["all"]
        limits = quality_cycle._THRESHOLDS
        absolute_gate = {
            "min_recall": overall["strict_recall"] is not None
            and overall["strict_recall"] >= limits["min_recall"],
            "min_precision": overall["precision"] is not None
            and overall["precision"] >= limits["min_precision"],
            "min_coverage": overall["coverage"] >= limits["min_coverage"],
            "max_literal_leaks": overall["released_literal_leaks"]
            <= limits["max_literal_leaks"],
            "complete_released_spans": span_counts["annotation_occurrences"] > 0
            and span_counts["released_uncovered_characters"] == 0,
        }
        results[mode] = {
            "overall": overall,
            "by_language": report["by_language"],
            "by_kind": report["by_kind"],
            "cases": case_results,
            "span": {
                "overall": span["overall"],
                "by_language": span["by_language"],
                "by_expected_kind_set": span["by_expected_kind_set"],
            },
            "absolute_gate": absolute_gate,
            "absolute_gate_pass": all(absolute_gate.values()),
            "paired_release_gate": "Not evaluated; this is an experimental collector, not a same-policy production comparison.",
            "review_timing": _measure_time(review_times),
        }
    return {
        "effective_policy": policy,
        "source_policy_has_semantic_pin": "semantic_model"
        in (payload.get("policy") or {}),
        "corpus_id": corpus["id"],
        "corpus_sha256": raw_sha256,
        "effective_corpus_sha256": canonical_digest(corpus),
        "model_inference_timing": _measure_time(timing),
        "model_errors": dict(model_errors),
        "modes": results,
    }


def environment_info():
    packages = {}
    for name in (
        "gliner2",
        "torch",
        "transformers",
        "tokenizers",
        "safetensors",
        "huggingface_hub",
        "numpy",
        "peft",
    ):
        packages[name] = metadata.version(name)
    return {
        "python": sys.version,
        "platform": platform.platform(),
        "processor": platform.processor(),
        "logical_cpus": os.cpu_count(),
        "packages": packages,
        "device": "cpu",
    }


def outcome_digest(report):
    """Bind evidence, configuration and per-case outcomes while excluding time."""
    stable = {
        key: value
        for key, value in report.items()
        if key
        not in {
            "cold_load_seconds",
            "model_inference_timing",
            "predictor_review_timing",
            "outcome_sha256",
            "report_sha256",
            "outcome_replay_match",
        }
    }
    stable["modes"] = {
        name: {key: value for key, value in mode.items() if key != "review_timing"}
        for name, mode in report["modes"].items()
    }
    return canonical_digest(stable)


def source_fingerprints():
    return {
        "research_adapter": file_sha256(Path(__file__)),
        "content": file_sha256(Path(content.__file__)),
        "quality_evaluator": file_sha256(Path(quality.__file__)),
        "span_evaluator": file_sha256(Path(span_coverage.__file__)),
        "quality_cycle": file_sha256(Path(quality_cycle.__file__)),
    }


def profile_report(payload, raw_sha256, predictor, modes, threads, source_sha256):
    report = evaluate_candidate(payload, raw_sha256, predictor, modes)
    report["predictor_review_timing"] = report["model_inference_timing"]
    report["model_inference_timing"] = predictor.measured_inference()
    report.update(
        {
            "schema_version": 1,
            "scope": "research_gliner2_local_candidate_only",
            "checkpoint": predictor.manifest,
            "configuration": {
                "label_to_kind": LABEL_TO_KIND,
                "threshold": predictor.threshold,
                "personal_field_threshold": predictor.personal_threshold,
                "max_input_chars": MAX_INPUT_CHARS,
                "max_input_subwords": MAX_SUBWORDS,
                "max_encoder_tokens": MAX_ENCODER_TOKENS,
                "model_span_max_word_width": predictor.span_max_width,
                "overlap_policy": MODEL_OVERLAP_POLICY,
                "word_splitter": predictor.splitter,
                "cpu_threads": threads,
                "model_input_representation": "original text",
            },
            "raw_model_cases": [
                {"id": row["id"], **predictor.raw_result(row["text"])}
                for row in payload["cases"]
            ],
            "runtime": environment_info(),
            "cold_load_seconds": predictor.load_seconds,
            "source_sha256": source_sha256,
            "limitations": [
                "The experimental collector is not connected to production UI, API or release decisions.",
                "Union uses existing deterministic spans plus raw model spans after confidence filtering, without production model context qualification or repeat expansion.",
                "Input exceeding conservative research caps is held as unknown. The fixed model span width is eight word-splitter tokens.",
                "The existing exact literal, case and character metrics are reused. Cross-backend results cannot authorize release by paired comparison.",
                "Model inference timing measures the shared raw pass; mode review timing can reuse cached predictions and is not an independent end-to-end service benchmark.",
            ],
        }
    )
    report["outcome_sha256"] = outcome_digest(report)
    return report


def save_report(path, report, expected=None):
    if expected is not None:
        if expected.get("outcome_sha256") != outcome_digest(expected):
            raise ValueError("Saved research outcome digest is invalid")
        report["outcome_replay_match"] = (
            expected["outcome_sha256"] == report["outcome_sha256"]
        )
    report["report_sha256"] = canonical_digest(report)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            report, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False
        )
        + "\n",
        encoding="utf-8",
    )
    for mode, result in report["modes"].items():
        print(
            mode,
            json.dumps(
                {
                    **result["overall"],
                    "released_uncovered_characters": result["span"]["overall"]["all"][
                        "released_uncovered_characters"
                    ],
                    "absolute_gate_pass": result["absolute_gate_pass"],
                },
                ensure_ascii=True,
            ),
            flush=True,
        )
    return report.get("outcome_replay_match", True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("--model-dir", required=True, type=Path)
    parser.add_argument("--checkpoint", choices=tuple(CHECKPOINTS), default="pii")
    parser.add_argument(
        "--mode", choices=("candidate", "union", "both"), default="both"
    )
    parser.add_argument("--threshold", type=float, default=0.5)
    parser.add_argument("--personal-threshold", type=float)
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument(
        "--word-splitter", choices=("whitespace", "script-aware"), default="whitespace"
    )
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--development-grid",
        action="store_true",
        help="Evaluate two splitters and personal-field floors 0.5, 0.75 and 0.85 on development data only.",
    )
    parser.add_argument("--verify-outcome", type=Path)
    args = parser.parse_args(argv)
    if not 0 < args.threshold <= 1 or not 1 <= args.threads <= 8:
        parser.error("threshold must be in (0,1] and CPU threads in 1–8")
    personal_threshold = (
        args.threshold if args.personal_threshold is None else args.personal_threshold
    )
    if not args.threshold <= personal_threshold <= 1:
        parser.error("personal-field threshold must be between the raw floor and one")
    if args.development_grid and (
        args.verify_outcome
        or args.threshold != 0.5
        or args.personal_threshold is not None
    ):
        parser.error(
            "use the fixed development grid; outcome replay takes one frozen configuration"
        )
    with args.corpus.open("rb") as source:
        raw = source.read(8 * 1024 * 1024 + 1)
    if len(raw) > 8 * 1024 * 1024:
        parser.error("Corpora may not exceed 8 MiB of encoded input")
    payload = json.loads(raw)
    research_policy(payload)
    source_sha256 = source_fingerprints()
    predictor = LocalPredictor(
        args.model_dir,
        args.checkpoint,
        args.threshold,
        args.threads,
        args.word_splitter,
        personal_threshold,
    )
    modes = ("candidate", "union") if args.mode == "both" else (args.mode,)
    configs = (
        [
            (splitter, value)
            for splitter in ("whitespace", "script-aware")
            for value in (0.5, 0.75, 0.85)
        ]
        if args.development_grid
        else [(args.word_splitter, personal_threshold)]
    )
    profiles = {}
    for splitter, value in configs:
        predictor.configure(splitter, value)
        profiles[(splitter, value)] = profile_report(
            payload,
            sha256(raw).hexdigest(),
            predictor,
            modes,
            args.threads,
            source_sha256,
        )
    # Post-run hashes protect both the checkpoint and the executed source.
    if verify_checkpoint(args.model_dir, args.checkpoint) != predictor.manifest:
        raise RuntimeError("Pinned checkpoint changed during evaluation")
    if source_fingerprints() != source_sha256:
        raise RuntimeError("Research or production source changed during evaluation")
    if args.development_grid:
        grid = {"scope": "development_configuration_grid", "profiles": {}}
        for (splitter, value), report in profiles.items():
            name = f"{splitter}-p{int(value * 100):02d}"
            output = args.out.with_name(f"{args.out.stem}-{name}{args.out.suffix}")
            print(name, flush=True)
            save_report(output, report)
            grid["profiles"][name] = {
                "report_file": output.name,
                "outcome_sha256": report["outcome_sha256"],
                "modes": {
                    mode: {
                        "overall": result["overall"],
                        "span": result["span"]["overall"]["all"],
                        "by_kind": result["by_kind"],
                        "absolute_gate_pass": result["absolute_gate_pass"],
                    }
                    for mode, result in report["modes"].items()
                },
            }
        args.out.write_text(
            json.dumps(grid, indent=2, allow_nan=False) + "\n", encoding="utf-8"
        )
    else:
        report = profiles[configs[0]]
        expected = (
            json.loads(args.verify_outcome.read_text(encoding="utf-8"))
            if args.verify_outcome
            else None
        )
        if not save_report(args.out, report, expected):
            raise SystemExit(1)


if __name__ == "__main__":
    main()
