"""Opt-in, offline semantic privacy spans from a pinned CPU ONNX checkpoint.

The application supplies an operator-managed local directory. No model download,
remote inference, external model code, or model-generated text is used here.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import platform
import re
from functools import lru_cache
from pathlib import Path
from threading import RLock

MODEL_ID = "Horizon-Labs/pii-redactor-small"
MODEL_REVISION = "d68e6d89698de9bd91c1dadc49d16479024b7213"
# Exact bytes of the quantized model and the two files consumed by this backend.
# Source: the publisher's SHA256SUMS at the immutable revision above.
_ARTIFACTS = {
    "config.json": (
        4758,
        "9dcc63e7feee779caf79932f9e400b22aab11dcbd4d173453071a139b2603a62",
    ),
    "tokenizer.json": (
        34363288,
        "ac6fc8196d1db9ef82e68f6088e8d77d711b8c6f07589cec7d9d59c4adfc9a1e",
    ),
    "model_quantized.onnx": (
        268496006,
        "0866ce86f352b1a1149049e87511aa68b1cb87958a3a4fa5ef5f63536d94ffa0",
    ),
}

MAX_SEMANTIC_CHARS = 100_000
MAX_SEMANTIC_TOKENS = 8192
MAX_SEMANTIC_MATCHES = 2048
_WINDOW = 510  # two additional special tokens make a 512-token model input
_OVERLAP = 128
_SPAN_THRESHOLD = 0.5
_LOCK = RLock()

# Generic locations, organizations, dates, ages, URLs and coordinates need
# privacy context beyond this model's label definitions. Retain those under
# the caller's deterministic rules, configured literals and policy review.
_KINDS = {
    "ACCOUNT_ID": "personal_field",
    "BANK_ACCOUNT": "personal_field",
    "CREDIT_CARD": "payment_card",
    "CREDIT_CARD_CVV": "payment_card",
    "DATE_OF_BIRTH": "personal_field",
    "DEVICE_ID": "personal_field",
    "DRIVER_LICENSE": "government_id",
    "EMAIL": "email",
    "LICENSE_NUMBER": "government_id",
    "MEDICAL_ID": "personal_field",
    "NATIONAL_ID": "government_id",
    "PASSPORT": "government_id",
    "PASSWORD": "secret",
    "PERSON": "personal_field",
    "PHONE": "telephone",
    "POSTCODE": "personal_field",
    "SECRET": "secret",
    "STREET_ADDRESS": "personal_field",
    "TAX_ID": "government_id",
    "USERNAME": "personal_field",
    "VEHICLE_ID": "personal_field",
}


def _digest(value):
    return hashlib.sha256(
        json.dumps(
            value, sort_keys=True, separators=(",", ":"), ensure_ascii=True
        ).encode("ascii")
    ).hexdigest()


MODEL_SHA256 = _digest(
    {"model": MODEL_ID, "revision": MODEL_REVISION, "artifacts": _ARTIFACTS}
)


def _check_expected(expected_sha256):
    if (
        not isinstance(expected_sha256, str)
        or not re.fullmatch(r"[0-9a-f]{64}", expected_sha256)
        or not hmac.compare_digest(expected_sha256, MODEL_SHA256)
    ):
        raise ValueError("Unsupported semantic model fingerprint.")


def _signature(root):
    try:
        entries = []
        for name, (size, _) in _ARTIFACTS.items():
            path = root / name
            if path.is_symlink() or not path.is_file():
                raise OSError()
            stat = path.stat()
            if stat.st_size != size:
                raise OSError()
            entries.append(
                (name, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns, stat.st_ino)
            )
        return tuple(entries)
    except OSError:
        raise RuntimeError("Required semantic model files are unavailable.") from None


def _location(model_dir):
    try:
        root = Path(model_dir).resolve(strict=True)
        if not root.is_dir():
            raise OSError()
    except (OSError, RuntimeError, TypeError, ValueError):
        raise RuntimeError("Semantic model directory is unavailable.") from None
    return root, _signature(root)


def _verify_bytes(name, raw):
    size, expected = _ARTIFACTS[name]
    if len(raw) != size or not hmac.compare_digest(
        hashlib.sha256(raw).hexdigest(), expected
    ):
        raise RuntimeError("Semantic model artifact integrity check failed.")


@lru_cache(maxsize=1)
def _verified(root, signature):
    for name, (size, expected) in _ARTIFACTS.items():
        digest = hashlib.sha256()
        received = 0
        try:
            with (root / name).open("rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    received += len(chunk)
                    if received > size:
                        raise RuntimeError(
                            "Semantic model artifact integrity check failed."
                        )
                    digest.update(chunk)
        except OSError:
            raise RuntimeError("Semantic model files are unavailable.") from None
        if received != size or not hmac.compare_digest(digest.hexdigest(), expected):
            raise RuntimeError("Semantic model artifact integrity check failed.")
    if _signature(root) != signature:
        raise RuntimeError("Semantic model files changed during verification.")


def _verify_checkpoint(model_dir, expected_sha256, *, recheck=False):
    _check_expected(expected_sha256)
    root, signature = _location(model_dir)
    with _LOCK:
        if recheck:
            # File metadata alone can miss a same-size rewrite, particularly
            # when the filesystem exposes coarse modification timestamps.
            _verified.cache_clear()
        _verified(root, signature)


def verify_model(model_dir: str, expected_sha256: str = MODEL_SHA256) -> str:
    """Recheck checkpoint bytes and return the stable bundle fingerprint."""
    _verify_checkpoint(model_dir, expected_sha256, recheck=True)
    return MODEL_SHA256


def _runtime():
    try:
        import numpy as np
        import onnxruntime as ort
        import tokenizers

        if not tokenizers.__version__.startswith("0."):
            raise RuntimeError()
    except Exception:
        raise RuntimeError("Local semantic model runtime is unavailable.") from None
    return np, ort, tokenizers


def backend_fingerprint(model_dir: str, model_sha256: str = MODEL_SHA256) -> str:
    """Bind the verified checkpoint to this backend and its inference runtime."""
    _verify_checkpoint(model_dir, model_sha256)
    np, ort, tokenizers = _runtime()
    try:
        backend = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    except OSError:
        raise RuntimeError("Semantic backend code is unavailable.") from None
    return _digest(
        {
            "model_sha256": MODEL_SHA256,
            "backend": backend,
            "numpy": np.__version__,
            "onnxruntime": ort.__version__,
            "tokenizers": tokenizers.__version__,
            "python": platform.python_version(),
            "system": platform.system(),
            "architecture": platform.machine(),
            "provider": "CPUExecutionProvider",
        }
    )


@lru_cache(maxsize=1)
def _load(root, signature):
    np, ort, tokenizers = _runtime()
    # Load from verified bytes rather than letting the runtime re-open a path.
    # This also prevents loading an unpinned external tensor-data file.
    try:
        data = {}
        for name, (size, _) in _ARTIFACTS.items():
            with (root / name).open("rb") as stream:
                data[name] = stream.read(size + 1)
            _verify_bytes(name, data[name])
        if _signature(root) != signature:
            raise RuntimeError()
        config = json.loads(data["config.json"])
        labels = [config["id2label"][str(i)] for i in range(len(config["id2label"]))]
        if not labels or labels[0] != "O":
            raise RuntimeError()
        tokenizer = tokenizers.Tokenizer.from_str(
            data["tokenizer.json"].decode("utf-8")
        )
        tokenizer.no_truncation()
        tokenizer.no_padding()
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.inter_op_num_threads = 1
        options.log_severity_level = 3
        session = ort.InferenceSession(
            data["model_quantized.onnx"], options, providers=["CPUExecutionProvider"]
        )
        if {item.name for item in session.get_inputs()} != {
            "input_ids",
            "attention_mask",
        }:
            raise RuntimeError()
        if [item.name for item in session.get_outputs()] != ["logits"]:
            raise RuntimeError()
        return (
            np,
            tokenizer,
            session,
            labels,
            config["cls_token_id"],
            config["sep_token_id"],
        )
    except Exception:
        raise RuntimeError("Verified semantic model could not be loaded.") from None


def _offsets(text, ids, offsets):
    if len(ids) != len(offsets) or len(ids) > MAX_SEMANTIC_TOKENS:
        raise RuntimeError("Semantic model token limit or coverage exceeded.")
    frontier = previous_start = 0
    for start, end in offsets:
        if (
            not isinstance(start, int)
            or not isinstance(end, int)
            or not 0 <= previous_start <= start < end <= len(text)
            or (start > frontier and text[frontier:start].strip())
        ):
            raise RuntimeError("Semantic tokenizer returned incomplete offsets.")
        previous_start = start
        frontier = max(frontier, end)
    if text[frontier:].strip():
        raise RuntimeError("Semantic tokenizer returned incomplete offsets.")


def _predict(np, session, ids, labels, cls, sep):
    # Prefer the prediction with the most surrounding tokens in overlap regions.
    # Every token is included, including the final short window.
    best = [(-1, "O", 0.0)] * len(ids)
    for start in range(0, len(ids), _WINDOW - _OVERLAP):
        window = ids[start : start + _WINDOW]
        inputs = np.asarray([[cls, *window, sep]], dtype=np.int64)
        scores = session.run(
            ["logits"], {"input_ids": inputs, "attention_mask": np.ones_like(inputs)}
        )[0]
        if (
            scores.shape != (1, len(window) + 2, len(labels))
            or not np.isfinite(scores).all()
        ):
            raise RuntimeError("Semantic model returned invalid token scores.")
        for index, logits in enumerate(scores[0, 1:-1]):
            context = min(index, len(window) - index - 1)
            if context > best[start + index][0]:
                label = int(np.argmax(logits))
                probability = float(1 / np.exp(logits - logits[label]).sum())
                best[start + index] = (context, labels[label], probability)
        if start + len(window) == len(ids):
            break
    return best


def _spans(text, offsets, predictions):
    matches = []
    entity = None
    start = end = 0
    confidence = []

    def finish():
        mean_score = sum(confidence) / len(confidence) if confidence else 0.0
        if entity in _KINDS and mean_score >= _SPAN_THRESHOLD:
            left, right = start, end
            while left < right and text[left].isspace():
                left += 1
            while right > left and text[right - 1].isspace():
                right -= 1
            if left < right:
                matches.append((left, right, _KINDS[entity], entity, mean_score))

    if len(offsets) != len(predictions):
        raise RuntimeError("Semantic model did not cover all tokens.")
    for (left, right), (context, tag, score) in zip(offsets, predictions):
        if context < 0:
            raise RuntimeError("Semantic model did not cover all tokens.")
        prefix, _, label = tag.partition("-")
        if prefix != "I" or label != entity:
            finish()
            entity = label if prefix in ("B", "I") else None
            start, end, confidence = left, right, []
        if entity is not None:
            end = max(end, right)
            confidence.append(score)
    finish()
    if len(matches) > MAX_SEMANTIC_MATCHES:
        raise RuntimeError("Semantic model finding capacity exceeded.")
    return matches


def collect_semantic_entities(text: str, model_dir: str, model_sha256: str) -> list:
    """Return validated spans, FORGEDAN kind, model label and mean confidence."""
    if not isinstance(text, str) or len(text) > MAX_SEMANTIC_CHARS:
        raise ValueError("Semantic model input exceeds its character limit.")
    _check_expected(model_sha256)
    root, signature = _location(model_dir)
    with _LOCK:
        _verified(root, signature)
        np, tokenizer, session, labels, cls, sep = _load(root, signature)
    try:
        encoding = tokenizer.encode(text, add_special_tokens=False)
        ids, offsets = encoding.ids, encoding.offsets
        _offsets(text, ids, offsets)
        predictions = _predict(np, session, ids, labels, cls, sep)
        return _spans(text, offsets, predictions)
    except Exception:
        raise RuntimeError(
            "Semantic model could not complete local text review."
        ) from None


def collect_semantic_matches(text: str, model_dir: str, model_sha256: str) -> list:
    """Return the existing detector's span triples, or raise on incomplete review."""
    return [
        (start, end, kind)
        for start, end, kind, _, _ in collect_semantic_entities(
            text, model_dir, model_sha256
        )
    ]


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Verify a local semantic model pin.")
    parser.add_argument("model_dir")
    args = parser.parse_args()
    try:
        model_sha256 = verify_model(args.model_dir)
        result = {
            "model_sha256": model_sha256,
            "backend_sha256": backend_fingerprint(args.model_dir, model_sha256),
        }
    except (ValueError, RuntimeError) as error:
        parser.exit(1, str(error) + "\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
