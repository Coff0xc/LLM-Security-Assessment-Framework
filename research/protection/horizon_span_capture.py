"""Research-only capture of original-offset spans from the deployed Horizon policy."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from forgedan.protection import content, quality, semantic  # noqa: E402


def _digest(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return sha256(raw.encode("ascii")).hexdigest()


def source_fingerprints():
    return {
        "capture": sha256(Path(__file__).read_bytes()).hexdigest(),
        "content": sha256(Path(content.__file__).read_bytes()).hexdigest(),
        "backend": sha256(Path(semantic.__file__).read_bytes()).hexdigest(),
        "quality": sha256(Path(quality.__file__).read_bytes()).hexdigest(),
    }


def capture(payload, source_sha, pin):
    """Run the existing inspector and retain only its raw finding offsets."""
    if payload.get("policy") != {"mode": "redact"}:
        raise ValueError("Research capture requires the labeled redact corpus policy.")
    cases = payload.get("cases")
    if not isinstance(cases, list) or not 1 <= len(cases) <= 500:
        raise ValueError("Expected a bounded labeled research corpus.")
    policy = {**payload["policy"], "semantic_model": pin}
    original = content._collect_matches
    rows, seen = [], set()
    for case in cases:
        identifier = case["id"]
        if identifier in seen:
            raise ValueError("Duplicate corpus case id.")
        seen.add(identifier)
        raw_matches = []

        def record(text, current_policy, source):
            matches, reason = original(text, current_policy, source)
            if reason is None:
                raw_matches.extend(matches)
            return matches, reason

        with patch.object(content, "_collect_matches", record):
            result = content.inspect_content(
                {
                    "text": case["text"],
                    "source": case.get("source", "user"),
                    "policy": policy,
                }
            )
        rows.append(
            {
                "id": identifier,
                "status": result["status"],
                "decision": result["decision"],
                "complete": result["coverage"]["complete"],
                "observed_kinds": sorted(result["counts"]),
                "spans": [
                    {"start": start, "end": end, "kind": kind}
                    for start, end, kind in sorted(set(raw_matches))
                ],
            }
        )
    report = {
        "schema_version": 1,
        "scope": "research_horizon_original_offset_capture",
        "corpus_sha256": source_sha,
        "corpus_id": payload["id"],
        "model_pin": pin,
        "source_sha256": source_fingerprints(),
        "cases": rows,
    }
    report["report_sha256"] = _digest(report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("--model-dir", required=True, type=Path)
    parser.add_argument("--pin", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    with args.corpus.open("rb") as source:
        raw = source.read(8 * 1024 * 1024 + 1)
    if len(raw) > 8 * 1024 * 1024:
        parser.error("Corpus exceeds size limit.")
    data = json.loads(raw)
    pin = content.validate_policy(
        {"semantic_model": json.loads(args.pin.read_text(encoding="utf-8"))}
    )["semantic_model"]
    model = str(args.model_dir.resolve())
    os.environ["FORGEDAN_PROTECT_SEMANTIC_MODEL_DIR"] = model
    before = source_fingerprints()
    if (
        semantic.verify_model(model) != pin["model_sha256"]
        or semantic.backend_fingerprint(model) != pin["backend_sha256"]
    ):
        raise ValueError("The supplied Horizon model and runtime must match the pin.")
    report = capture(data, sha256(raw).hexdigest(), pin)
    if (
        semantic.verify_model(model) != pin["model_sha256"]
        or semantic.backend_fingerprint(model) != pin["backend_sha256"]
        or source_fingerprints() != before
        or report["source_sha256"] != before
    ):
        raise RuntimeError(
            "Model assets or capture sources changed during the research run."
        )
    args.out.write_text(
        json.dumps(report, indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(f"Captured {len(report['cases'])} case outcomes from the verified backend.")


if __name__ == "__main__":
    main()
