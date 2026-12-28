"""Research capture of focused GLiNER2 credentials/identity across context windows."""

from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from forgedan.protection import content  # noqa: E402
from research.protection import gliner2_eval as base  # noqa: E402


TARGET_KINDS = ("government_id", "secret")
TARGET_LABELS = tuple(label for label, kind in base.LABEL_TO_KIND.items() if kind in TARGET_KINDS)
FLOOR = 0.25
WINDOW_SUBWORDS = 160
OVERLAP_SUBWORDS = 64
MAX_WINDOWS = 64
PROFILES = ("legacy", "windowed-whitespace", "windowed-script-aware")


def window_ranges(text_length, offsets, width=WINDOW_SUBWORDS, overlap=OVERLAP_SUBWORDS):
    """Plan bounded overlapping source-character ranges using aligned subwords."""
    if not 0 < overlap < width <= base.MAX_SUBWORDS:
        raise ValueError("Invalid research context window configuration.")
    if not offsets:
        return [(0, text_length)] if text_length else []
    previous = -1
    for start, end in offsets:
        if (
            type(start) is not int
            or type(end) is not int
            or not 0 <= start < end <= text_length
            or start < previous
        ):
            raise ValueError("Invalid tokenizer original-text offsets.")
        previous = start
    if len(offsets) <= width:
        return [(0, text_length)]
    ranges = []
    index = 0
    while index < len(offsets):
        stop = min(index + width, len(offsets))
        start = 0 if index == 0 else offsets[index][0]
        end = text_length if stop == len(offsets) else max(end for _, end in offsets[index:stop])
        if start >= end or (ranges and start > ranges[-1][1]):
            raise ValueError("Research window plan leaves a gap in source text.")
        if not ranges or (start, end) != ranges[-1]:
            ranges.append((start, end))
            if len(ranges) > MAX_WINDOWS:
                raise base.InputTooLong("Research context window count exceeded.")
        if stop == len(offsets):
            break
        index = stop - overlap
    if ranges[0][0] != 0 or ranges[-1][1] != text_length:
        raise ValueError("Research context plan does not cover the full input.")
    return ranges


def combine_window_predictions(text, ranges, predict):
    """Project model predictions back to original offsets, recording agreement."""
    observed = {}
    for index, (left, right) in enumerate(ranges):
        snippet = text[left:right]
        for start, end, label, confidence in predict(snippet):
            if (
                type(start) is not int
                or type(end) is not int
                or not 0 <= start < end <= len(snippet)
                or label not in base.LABEL_TO_KIND
                or not isinstance(confidence, (float, int))
                or not 0 <= confidence <= 1
            ):
                raise ValueError("Invalid window model prediction.")
            if base.LABEL_TO_KIND[label] not in TARGET_KINDS:
                continue
            key = (left + start, left + end, label)
            row = observed.setdefault(key, {})
            row[index] = max(row.get(index, 0), float(confidence))
            if len(observed) > content.MAX_MATCHES:
                raise ValueError("Combined research model capacity exceeded.")
    return [
        {
            "start": start,
            "end": end,
            "label": label,
            "kind": base.LABEL_TO_KIND[label],
            "confidence": max(scores.values()),
            "supporting_windows": len(scores),
            "covering_windows": sum(left <= start and end <= right for left, right in ranges),
        }
        for (start, end, label), scores in sorted(observed.items())
    ]


class ContextPredictor:
    """One pinned vendor model, several predeclared schema/window configurations."""

    def __init__(self, directory, threads):
        self.vendor = base.LocalPredictor(directory, "pii", FLOOR, threads, "whitespace", FLOOR)

    def _infer(self, text, labels, threshold):
        if len(self.vendor.tokenizer.encode(text, add_special_tokens=False).ids) > base.MAX_SUBWORDS:
            raise base.InputTooLong("Model window exceeds the verified subword cap.")
        if not text:
            return []
        with self.vendor.torch.inference_mode():
            result = self.vendor.model.extract_entities(
                text,
                list(labels),
                threshold=threshold,
                include_spans=True,
                include_confidence=True,
                max_len=None,
                overlap_policy=base.MODEL_OVERLAP_POLICY,
            )
        predictions = base.validated_predictions(text, result)
        if any(label not in labels or confidence < threshold for _, _, label, confidence in predictions):
            raise ValueError("Unexpected model label or score below the requested floor.")
        return predictions

    def capture(self, text, profile):
        if len(text) > base.MAX_INPUT_CHARS:
            raise base.InputTooLong("Input exceeds the research character cap.")
        encoded = self.vendor.tokenizer.encode(text, add_special_tokens=False)
        if len(encoded.ids) != len(encoded.offsets):
            raise ValueError("Tokenizer alignment inventory does not match its IDs.")
        if profile == "legacy":
            self.vendor.configure("whitespace", FLOOR)
            if len(encoded.ids) > base.MAX_SUBWORDS:
                raise base.InputTooLong("Input exceeds the previous single-record cap.")
            ranges = [(0, len(text))] if text else []
            predict = lambda value: self._infer(value, base.LABELS, 0.5)
        else:
            self.vendor.configure(profile.removeprefix("windowed-"), FLOOR)
            ranges = window_ranges(len(text), encoded.offsets)
            predict = lambda value: self._infer(value, TARGET_LABELS, FLOOR)
        return {
            "status": "complete",
            "complete": True,
            "subwords": len(encoded.ids),
            "windows": [{"start": start, "end": end} for start, end in ranges],
            "spans": combine_window_predictions(text, ranges, predict),
        }


def source_fingerprints():
    return {
        "context_capture": base.file_sha256(Path(__file__)),
        **base.source_fingerprints(),
    }


def outcome_digest(report):
    return base.canonical_digest({key: value for key, value in report.items() if key not in ("timing", "cold_load_seconds", "outcome_sha256", "report_sha256")})


def evaluate(payload, source_sha, predictor, profiles, threads, sources):
    if base.research_policy(payload) != {"mode": "redact"} or payload.get("policy") != {"mode": "redact"}:
        raise ValueError("Expected the unmodified research redact policy.")
    cases = payload.get("cases")
    if not isinstance(cases, list) or not 1 <= len(cases) <= 500:
        raise ValueError("Expected a bounded labeled research corpus.")
    if len({case["id"] for case in cases}) != len(cases):
        raise ValueError("Research case identifiers must be distinct.")
    if len({case["text"] for case in cases}) != len(cases):
        raise ValueError("Research source texts must be distinct.")
    results, timing = {}, {}
    for profile in profiles:
        rows, elapsed = [], []
        for index, case in enumerate(cases, 1):
            started = perf_counter()
            try:
                result = predictor.capture(case["text"], profile)
            except base.InputTooLong:
                result = {"status": "unknown", "complete": False, "error": "input_limit", "spans": []}
            except Exception:
                result = {"status": "unknown", "complete": False, "error": "inference_failure", "spans": []}
            elapsed.append(perf_counter() - started)
            rows.append({"id": case["id"], **result})
            if index % 16 == 0:
                print(f"{profile}: {index} context reviews completed.", file=sys.stderr, flush=True)
        results[profile] = rows
        timing[profile] = base._measure_time(elapsed)
    report = {
        "schema_version": 1,
        "scope": "research_gliner2_context_candidates",
        "corpus_sha256": source_sha,
        "corpus_id": payload["id"],
        "checkpoint": predictor.vendor.manifest,
        "configuration": {
            "target_labels": TARGET_LABELS,
            "target_kinds": TARGET_KINDS,
            "target_floor": FLOOR,
            "legacy_floor": 0.5,
            "window_subwords": WINDOW_SUBWORDS,
            "overlap_subwords": OVERLAP_SUBWORDS,
            "max_windows": MAX_WINDOWS,
            "max_input_chars": base.MAX_INPUT_CHARS,
            "max_encoder_tokens": base.MAX_ENCODER_TOKENS,
            "max_model_word_width": predictor.vendor.span_max_width,
            "profiles": list(profiles),
            "threads": threads,
        },
        "profiles": results,
        "source_sha256": sources,
        "runtime": base.environment_info(),
        "timing": timing,
        "cold_load_seconds": predictor.vendor.load_seconds,
        "limitations": [
            "Research-only raw candidate capture; no production release decision.",
            "Targeted windows query only the checkpoint's existing credential and government identity labels. Confidence is a vendor score, not a calibrated probability.",
            "The model's fixed span-width limit still applies. Coverage of input windows does not prove complete recognition of sensitive spans.",
        ],
    }
    report["outcome_sha256"] = outcome_digest(report)
    report["report_sha256"] = base.canonical_digest(report)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("--model-dir", required=True, type=Path)
    parser.add_argument("--profiles", nargs="+", choices=PROFILES, default=list(PROFILES))
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--replay-out", type=Path)
    parser.add_argument("--receipt-out", type=Path)
    args = parser.parse_args(argv)
    if not 1 <= args.threads <= 8 or len(set(args.profiles)) != len(args.profiles):
        parser.error("Invalid thread count or duplicate profile.")
    if bool(args.replay_out) != bool(args.receipt_out):
        parser.error("Specify both replay report and receipt paths.")
    paths = [path.resolve() for path in (args.out, args.replay_out, args.receipt_out) if path]
    if len(set(paths)) != len(paths):
        parser.error("Output paths must differ.")
    with args.corpus.open("rb") as source:
        raw = source.read(8 * 1024 * 1024 + 1)
    if len(raw) > 8 * 1024 * 1024:
        parser.error("Corpus exceeds research size limit.")
    payload = json.loads(raw)
    sources = source_fingerprints()
    predictor = ContextPredictor(args.model_dir, args.threads)
    report = evaluate(payload, sha256(raw).hexdigest(), predictor, args.profiles, args.threads, sources)
    replay = evaluate(payload, sha256(raw).hexdigest(), predictor, args.profiles, args.threads, sources) if args.replay_out else None
    if source_fingerprints() != sources or base.verify_checkpoint(args.model_dir, "pii") != predictor.vendor.manifest:
        raise RuntimeError("Pinned model assets or source code changed during evaluation.")
    args.out.write_text(json.dumps(report, indent=2, ensure_ascii=True) + "\n", encoding="utf-8", newline="\n")
    if replay is not None:
        args.replay_out.write_text(json.dumps(replay, indent=2, ensure_ascii=True) + "\n", encoding="utf-8", newline="\n")
        receipt = {"first_outcome_sha256": report["outcome_sha256"], "replay_outcome_sha256": replay["outcome_sha256"], "outcome_matches": report["outcome_sha256"] == replay["outcome_sha256"], "first_report_sha256": report["report_sha256"], "replay_report_sha256": replay["report_sha256"], "scope": "fresh local model inference, same verified model load"}
        receipt["receipt_sha256"] = base.canonical_digest(receipt)
        args.receipt_out.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8", newline="\n")
        if not receipt["outcome_matches"]:
            raise SystemExit(1)
    print(json.dumps({"profiles": {name: {"cases": len(rows), "incomplete": sum(not row["complete"] for row in rows)} for name, rows in report["profiles"].items()}, "outcome_sha256": report["outcome_sha256"]}))


if __name__ == "__main__":
    main()
