"""Offline semantic checkpoint validation and original-offset inference tests."""

import hashlib
import os
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from forgedan.protection import semantic


@pytest.fixture
def tiny_bundle(tmp_path, monkeypatch):
    raw = b"pinned checkpoint fixture"
    path = tmp_path / "model_quantized.onnx"
    path.write_bytes(raw)
    monkeypatch.setattr(
        semantic, "_ARTIFACTS", {path.name: (len(raw), hashlib.sha256(raw).hexdigest())}
    )
    semantic._verified.cache_clear()
    yield path
    semantic._verified.cache_clear()


def test_verify_pins_exact_bundle_and_detects_changed_bytes(tiny_bundle, monkeypatch):
    root = str(tiny_bundle.parent)
    assert semantic.verify_model(root) == semantic.MODEL_SHA256
    with pytest.raises(ValueError, match="Unsupported semantic model fingerprint"):
        semantic.verify_model(root, "0" * 64)
    # A filesystem can expose an identical signature for a same-size rewrite.
    # An explicit verification must still read the current bytes.
    location = semantic._location(root)
    monkeypatch.setattr(semantic, "_location", lambda _: location)
    tiny_bundle.write_bytes(b"x" * tiny_bundle.stat().st_size)
    with pytest.raises(RuntimeError, match="integrity check failed"):
        semantic.verify_model(root)


def test_missing_model_does_not_disclose_operator_path(tmp_path):
    missing = tmp_path / "private-operator-directory"
    with pytest.raises(RuntimeError) as caught:
        semantic.verify_model(str(missing))
    assert str(missing) not in str(caught.value)


def test_backend_fingerprint_includes_runtime(tiny_bundle, monkeypatch):
    runtime = [SimpleNamespace(__version__=str(i)) for i in range(3)]
    monkeypatch.setattr(semantic, "_runtime", lambda: runtime)
    root = str(tiny_bundle.parent)
    first = semantic.backend_fingerprint(root)
    assert first == semantic.backend_fingerprint(root)
    runtime[1].__version__ = "updated"
    assert semantic.backend_fingerprint(root) != first


def test_backend_fingerprint_rechecks_changed_file_state(tiny_bundle, monkeypatch):
    runtime = [SimpleNamespace(__version__=str(i)) for i in range(3)]
    monkeypatch.setattr(semantic, "_runtime", lambda: runtime)
    root = str(tiny_bundle.parent)
    semantic.backend_fingerprint(root)
    stat = tiny_bundle.stat()
    tiny_bundle.write_bytes(b"x" * stat.st_size)
    os.utime(tiny_bundle, ns=(stat.st_atime_ns, stat.st_mtime_ns + 2_000_000_000))
    with pytest.raises(RuntimeError, match="integrity check failed"):
        semantic.backend_fingerprint(root)


def test_offsets_preserve_unicode_and_reject_incomplete_coverage():
    source = "A 🙂 名"
    # Byte-level tokenization can represent one Unicode point in multiple tokens.
    semantic._offsets(source, [10, 11, 12, 13], [(0, 1), (2, 3), (2, 3), (4, 5)])
    for offsets in ([(0, 1), (4, 5)], [(0, 1), (2, 6)], [(2, 3), (0, 1)]):
        with pytest.raises(RuntimeError, match="incomplete offsets"):
            semantic._offsets(source, [1, 2], offsets)
    with pytest.raises(RuntimeError, match="token limit or coverage exceeded"):
        semantic._offsets(source, [1, 2], [(0, 1)])


def test_spans_group_bio_and_trim_padding_without_exposing_other_labels():
    text = " Ada Noor 2040 secret"
    offsets = [(0, 4), (4, 9), (9, 14), (14, 21)]
    scores = [
        (0, "B-PERSON", 0.9),
        (0, "I-PERSON", 0.8),
        (0, "B-DATE", 0.99),
        (0, "I-SECRET", 0.8),
    ]
    entities = semantic._spans(text, offsets, scores)
    assert [(text[a:b], kind, label) for a, b, kind, label, _ in entities] == [
        ("Ada Noor", "personal_field", "PERSON"),
        ("secret", "secret", "SECRET"),
    ]
    assert entities[0][-1] == pytest.approx(0.85)
    scores[-1] = (0, "B-SECRET", 0.2)
    assert semantic._spans(text, offsets, scores) == [entities[0]]
    with pytest.raises(RuntimeError, match="did not cover all tokens"):
        semantic._spans(text, offsets, scores[:-1])


def test_matches_wrapper_preserves_legacy_span_triples(monkeypatch):
    monkeypatch.setattr(
        semantic,
        "collect_semantic_entities",
        lambda *_: [(0, 4, "personal_field", "PERSON", 0.8)],
    )
    assert semantic.collect_semantic_matches("Tara", ".", semantic.MODEL_SHA256) == [
        (0, 4, "personal_field")
    ]


class MockSession:
    def __init__(self):
        self.windows = []

    def run(self, outputs, feeds):
        assert outputs == ["logits"]
        ids = feeds["input_ids"][0].tolist()
        assert feeds["attention_mask"].shape == (1, len(ids))
        self.windows.append(ids)
        logits = np.zeros((1, len(ids), 2), dtype=np.float32)
        logits[0, 1:-1, 1] = 10
        return [logits]


def test_overlapping_windows_review_every_token_and_end(monkeypatch):
    monkeypatch.setattr(semantic, "_WINDOW", 4)
    monkeypatch.setattr(semantic, "_OVERLAP", 2)
    session = MockSession()
    predictions = semantic._predict(
        np, session, list(range(7)), ["O", "B-PERSON"], 100, 101
    )
    assert session.windows == [
        [100, 0, 1, 2, 3, 101],
        [100, 2, 3, 4, 5, 101],
        [100, 4, 5, 6, 101],
    ]
    assert len(predictions) == 7
    assert all(tag == "B-PERSON" and score > 0.9 for _, tag, score in predictions)


def test_collection_fails_on_token_limit_and_inference_failure(monkeypatch):
    monkeypatch.setattr(semantic, "MAX_SEMANTIC_TOKENS", 2)
    with pytest.raises(RuntimeError, match="token limit or coverage exceeded"):
        semantic._offsets("abc", [1, 2, 3], [(0, 1), (1, 2), (2, 3)])

    class FailingSession:
        def run(self, *_):
            raise RuntimeError("internal inference details containing original input")

    tokenizer = SimpleNamespace(
        encode=lambda *args, **kwargs: SimpleNamespace(ids=[1], offsets=[(0, 1)])
    )
    monkeypatch.setattr(semantic, "_location", lambda _: (Path("."), ()))
    monkeypatch.setattr(semantic, "_verified", lambda *_: None)
    monkeypatch.setattr(
        semantic,
        "_load",
        lambda *_: (np, tokenizer, FailingSession(), ["O", "B-PERSON"], 1, 1),
    )
    with pytest.raises(
        RuntimeError, match="could not complete local text review"
    ) as caught:
        semantic.collect_semantic_matches("x", ".", semantic.MODEL_SHA256)
    assert "internal" not in str(caught.value)


@pytest.mark.skipif(
    not os.environ.get("FORGEDAN_TEST_SEMANTIC_MODEL_DIR"),
    reason="optional offline checkpoint is provisioned explicitly for local inference tests",
)
def test_real_pinned_model_multilingual_and_final_window():
    directory = os.environ["FORGEDAN_TEST_SEMANTIC_MODEL_DIR"]
    pin = semantic.verify_model(directory)
    for text, literal in (
        ("申請者の名前は坂本綾香です。", "坂本綾香"),
        ("我的姓名叫何晓雨。", "何晓雨"),
        ("신청인의 이름은 임서린입니다.", "임서린"),
        (
            "Le dossier indique que la personne concernée est Camille Orsini.",
            "Camille Orsini",
        ),
    ):
        spans = semantic.collect_semantic_matches(text, directory, pin)
        assert any(
            text[start:end] == literal and kind == "personal_field"
            for start, end, kind in spans
        )
    text = (
        "The project schedule remains unchanged. " * 150
    ) + "Mail coral@example.invalid."
    spans = semantic.collect_semantic_matches(text, directory, pin)
    assert any(
        text[start:end] == "coral@example.invalid" and kind == "email"
        for start, end, kind in spans
    )
