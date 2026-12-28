"""Research diagnostic for completeness of annotated original-character spans."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
from itertools import accumulate
import json
from pathlib import Path
import re
import sys

SCHEMA_VERSION = 1
_PARTITIONS = ("all", "released", "withheld")
_FIELDS = (
    "cases",
    "annotation_occurrences",
    "annotation_characters",
    "full_occurrences",
    "partial_occurrences",
    "absent_occurrences",
    "covered_characters",
    "uncovered_characters",
    "released_uncovered_characters",
    "withheld_characters",
)


def _canonical(value):
    return json.dumps(
        value, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode("ascii")


def _digest(value):
    return sha256(_canonical(value)).hexdigest()


def _case_counts(text, protected_literals, result):
    """Measure union coverage of original offsets, independent of release."""
    if not isinstance(text, str) or not isinstance(protected_literals, list):
        raise ValueError("Invalid span evaluation case.")
    if any(
        not isinstance(value, str) or not value or value not in text
        for value in protected_literals
    ):
        raise ValueError("Invalid annotation literal.")
    if (
        not isinstance(result, dict)
        or not isinstance(result.get("findings"), list)
        or "release_text" not in result
    ):
        raise ValueError("Invalid review findings.")
    release = result.get("release_text")
    decision = result.get("decision")
    if (
        decision not in {"allow", "redact", "block", "hold"}
        or (isinstance(release, str) != (decision in {"allow", "redact"}))
        or (release is not None and not isinstance(release, str))
    ):
        raise ValueError("Invalid review release decision.")

    # A prefix sum makes each intersection measurement constant time, including
    # repeated and overlapping annotations. A character contributes once to the
    # coverage union even if multiple detector findings overlap it.
    covered = bytearray(len(text))
    for finding in result["findings"]:
        start, end = finding["start"], finding["end"]
        if (
            type(start) is not int
            or type(end) is not int
            or not 0 <= start < end <= len(text)
        ):
            raise ValueError("Invalid finding offsets.")
        covered[start:end] = b"\x01" * (end - start)
    prefix = list(accumulate(covered, initial=0))

    counts = Counter(cases=1)
    for literal in set(protected_literals):
        width = len(literal)
        start = text.find(literal)
        while start >= 0:
            overlap = prefix[start + width] - prefix[start]
            counts["annotation_occurrences"] += 1
            counts["annotation_characters"] += width
            if overlap == width:
                counts["full_occurrences"] += 1
            elif overlap:
                counts["partial_occurrences"] += 1
            else:
                counts["absent_occurrences"] += 1
            counts["covered_characters"] += overlap
            counts["uncovered_characters"] += width - overlap
            if release is None:
                counts["withheld_characters"] += width
            else:
                counts["released_uncovered_characters"] += width - overlap
            start = text.find(literal, start + 1)
    return counts, "withheld" if release is None else "released"


def _group():
    return {partition: Counter() for partition in _PARTITIONS}


def _summarize(group):
    return {
        partition: {field: group[partition][field] for field in _FIELDS}
        for partition in _PARTITIONS
    }


def evaluate_span_coverage(payload, corpus_bytes_sha256):
    """Evaluate the installed/explicitly selected local content implementation."""
    from forgedan.protection import __version__, content
    from forgedan.protection.profiles import policy_digest

    if not isinstance(payload, dict) or set(payload) - {
        "id",
        "description",
        "policy",
        "cases",
    }:
        raise ValueError("Provide a labeled corpus.")
    if len(_canonical(payload)) > 2 * 1024 * 1024:
        raise ValueError("Corpus size exceeds the supported limit.")
    cases = payload.get("cases")
    if not isinstance(cases, list) or not 1 <= len(cases) <= 500:
        raise ValueError("Corpus must contain 1–500 labeled cases.")
    policy = content.validate_policy(payload.get("policy"))
    overall = _group()
    languages, kind_sets = defaultdict(_group), defaultdict(_group)
    seen = set()
    for row in cases:
        ident, language = row["id"], row["language"]
        if not isinstance(ident, str) or not ident or len(ident) > 120 or ident in seen:
            raise ValueError("Invalid or duplicate case identifier.")
        seen.add(ident)
        if not isinstance(language, str) or not re.fullmatch(
            r"[A-Za-z0-9-]{1,40}", language
        ):
            raise ValueError("Expected a language tag.")
        text, expected, literals = (
            row["text"],
            row["expected_kinds"],
            row["protected_literals"],
        )
        if (
            not isinstance(text, str)
            or len(text) > content.MAX_TEXT_CHARS
            or not isinstance(expected, list)
            or any(
                not isinstance(kind, str) or kind not in content._CONTENT_KINDS
                for kind in expected
            )
            or len(set(expected)) != len(expected)
            or not isinstance(literals, list)
            or len(literals) > 64
            or (literals and not expected)
        ):
            raise ValueError("Invalid span evaluation fixture.")
        result = content.inspect_content(
            {"text": text, "source": row.get("source", "user"), "policy": policy}
        )
        counts, partition = _case_counts(text, literals, result)
        key = "+".join(sorted(expected)) if expected else "clean"
        for group in (overall, languages[language], kind_sets[key]):
            group["all"].update(counts)
            group[partition].update(counts)

    report = {
        "schema_version": SCHEMA_VERSION,
        "corpus_sha256": _digest(payload),
        "corpus_bytes_sha256": corpus_bytes_sha256,
        "policy_digest": policy_digest(policy),
        "engine_version": __version__,
        "implementation_sha256": sha256(
            Path(content.__file__).read_bytes()
        ).hexdigest(),
        "evaluator_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
        "overall": _summarize(overall),
        "by_language": {
            key: _summarize(value) for key, value in sorted(languages.items())
        },
        "by_expected_kind_set": {
            key: _summarize(value) for key, value in sorted(kind_sets.items())
        },
    }
    if "semantic_model" in policy:
        from forgedan.protection import semantic

        report["model_pins"] = policy["semantic_model"]
        report["semantic_implementation_sha256"] = sha256(
            Path(semantic.__file__).read_bytes()
        ).hexdigest()
    report["report_sha256"] = _digest(report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument(
        "--require-complete-release",
        action="store_true",
        help="Fail if any annotated source character remains uncovered in released cases.",
    )
    parser.add_argument(
        "--implementation-root", type=Path, default=Path(__file__).resolve().parents[2]
    )
    args = parser.parse_args()
    try:
        root = args.implementation_root.resolve(strict=True)
        if not (root / "forgedan" / "protection" / "content.py").is_file():
            raise ValueError(
                "Implementation root must contain the local protection package."
            )
        sys.path.insert(0, str(root))
        with args.corpus.open("rb") as stream:
            raw = stream.read(8 * 1024 * 1024 + 1)
        if len(raw) > 8 * 1024 * 1024:
            raise ValueError("Corpus file exceeds the supported limit.")
        report = evaluate_span_coverage(json.loads(raw), sha256(raw).hexdigest())
        output = json.dumps(report, sort_keys=True, indent=2, ensure_ascii=True) + "\n"
        if args.out:
            with args.out.open("w", encoding="utf-8", newline="\n") as stream:
                stream.write(output)
        else:
            print(output, end="")
    except (OSError, ValueError, TypeError, KeyError, RuntimeError):
        parser.exit(1, "Span coverage evaluation could not complete.\n")
    if args.require_complete_release:
        counts = report["overall"]["all"]
        if not counts["annotation_occurrences"]:
            parser.exit(1, "Complete release gate requires annotated occurrences.\n")
        if counts["released_uncovered_characters"]:
            parser.exit(1, "Complete release gate failed.\n")


if __name__ == "__main__":
    main()
