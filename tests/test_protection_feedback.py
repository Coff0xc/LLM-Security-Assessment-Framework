import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest
from cryptography.fernet import Fernet

from forgedan.protection import feedback
from forgedan.protection.feedback import (
    FeedbackConflict,
    FeedbackNotFound,
    FeedbackRegistry,
)
from forgedan.protection.quality import evaluate_content_quality
from forgedan.protection.quality import _digest as report_digest


def case(text="Write to sample@example.invalid", *, split="development", **changes):
    expected = ["email"] if "@" in text else []
    protected = ["sample@example.invalid"] if "sample@example.invalid" in text else []
    return {
        "split": split,
        "provenance": "synthetic",
        "retain_text": True,
        "language": "en-US",
        "text": text,
        "expected_kinds": expected,
        "protected_literals": protected,
        **changes,
    }


def approve(registry, payload):
    created = registry.submit(payload)
    return registry.review(created["id"], created["revision"], "approve")


def test_prior_run_import_validates_snapshot_and_keeps_origin(tmp_path):
    registry = FeedbackRegistry(tmp_path / "feedback.sqlite3")
    approve(registry, case(split="holdout"))
    frozen = registry.freeze("holdout")
    corpus = registry.export_snapshot(frozen["id"], include_text=True)
    baseline = evaluate_content_quality(corpus)
    baseline["engine_version"] = "1.3.0"
    baseline["report_sha256"] = report_digest(
        {k: v for k, v in baseline.items() if k != "report_sha256"}
    )
    imported = registry.import_run(frozen["id"], baseline)
    assert (
        imported["origin"] == "imported"
        and imported["first_recorded_holdout_use"] is False
    )
    assert registry.get_run(frozen["id"], imported["id"]) == imported
    assert registry.list_runs(frozen["id"])[0]["origin"] == "imported"
    malformed = {**baseline, "limitations": ["sample@example.invalid"]}
    malformed["report_sha256"] = report_digest(
        {k: v for k, v in malformed.items() if k != "report_sha256"}
    )
    with pytest.raises(ValueError, match="scope information"):
        registry.import_run(frozen["id"], malformed)
    wrong = {**baseline, "corpus_id": "another-corpus"}
    wrong["report_sha256"] = report_digest(
        {k: v for k, v in wrong.items() if k != "report_sha256"}
    )
    with pytest.raises(ValueError, match="does not match"):
        registry.import_run(frozen["id"], wrong)
    assert registry.evaluate(frozen["id"])["origin"] == "evaluated"


def test_review_snapshot_replay_and_retained_metrics(tmp_path):
    path = tmp_path / "feedback.sqlite3"
    registry = FeedbackRegistry(path)
    pending = registry.submit(case())
    identifier = pending["id"]
    assert pending["status"] == "pending"
    assert pending["revision"] == 1 and "text" not in pending
    assert "expected_kinds" not in registry.list_cases("development")[0]
    assert registry.get_case(identifier)["status"] == "pending"
    assert registry.get_case(identifier, include_text=True)["protected_literals"] == [
        "sample@example.invalid"
    ]
    with pytest.raises(FeedbackConflict):
        registry.freeze("development")
    reviewed = registry.review(identifier, 1, "approve")
    assert reviewed["status"] == "approved" and reviewed["revision"] == 2
    snapshot = registry.freeze("development", policy={"blocked_kinds": ["secret"]})
    snapshot_id = snapshot["id"]
    assert snapshot["available"] and snapshot["case_count"] == 1
    with pytest.raises(ValueError, match="explicit text disclosure"):
        registry.export_snapshot(snapshot_id)
    corpus = registry.export_snapshot(snapshot_id, include_text=True)
    assert corpus["cases"][0]["id"] == identifier
    evaluation = registry.evaluate(snapshot_id)
    assert evaluation["first_recorded_holdout_use"] is None
    assert evaluation["report"] == evaluate_content_quality(corpus)
    assert evaluation["report"]["corpus_sha256"] == snapshot["corpus_sha256"]
    assert "sample@example.invalid" not in json.dumps(evaluation)
    reopened = FeedbackRegistry(path)
    assert reopened.get_run(snapshot_id, evaluation["id"]) == evaluation
    assert (
        reopened.list_runs(snapshot_id)[0]["report_sha256"]
        == evaluation["report"]["report_sha256"]
    )
    assert reopened.list_snapshots("development") == [snapshot]
    assert reopened.summary()["development"] == {
        "pending": 0,
        "approved": 1,
        "rejected": 0,
        "revoked": 0,
        "expired": 0,
        "exposed": 0,
        "snapshots": 1,
        "runs": 1,
    }
    revoked = reopened.revoke(identifier, 2)
    assert revoked["revision"] == 3 and revoked["status"] == "revoked"
    assert not reopened.get_snapshot(snapshot_id)["available"]
    assert not reopened.list_snapshots("development")[0]["available"]
    for method in (
        lambda: reopened.export_snapshot(snapshot_id, include_text=True),
        lambda: reopened.evaluate(snapshot_id),
        lambda: reopened.get_case(identifier, include_text=True),
    ):
        with pytest.raises(FeedbackConflict):
            method()
    assert reopened.get_run(snapshot_id, evaluation["id"]) == evaluation
    with sqlite3.connect(str(path)) as db:
        assert (
            db.execute("SELECT payload FROM protection_feedback_cases").fetchone()[0]
            is None
        )


def test_partition_lock_duplicate_guard_and_holdout_exposure(tmp_path):
    registry = FeedbackRegistry(tmp_path / "feedback.sqlite3")
    pending = registry.submit(case("A fictional inventory reference 320"))
    # Label, whitespace, case and Unicode compatibility edits cannot duplicate
    # a sample in another partition.
    with pytest.raises(FeedbackConflict, match="duplicate"):
        registry.submit(
            case(
                "  A FICTIONAL   INVENTORY reference ３２０  ",
                split="holdout",
                expected_kinds=["personal_field"],
            )
        )
    with pytest.raises(FeedbackConflict, match="immutable"):
        registry.revise(pending["id"], 1, case("New fixture", split="holdout"))
    revised = registry.revise(pending["id"], 1, case("Revised inventory fixture"))
    assert revised["revision"] == 2
    with pytest.raises(FeedbackConflict):
        registry.review(revised["id"], 1, "approve")
    development = registry.review(revised["id"], 2, "approve")
    with pytest.raises(FeedbackConflict, match="duplicate"):
        registry.submit(case("A fictional inventory reference 320", split="holdout"))
    holdout = approve(registry, case("A fictional release note", split="holdout"))
    assert not holdout["holdout_exposed"]
    with pytest.raises(FeedbackConflict):
        registry.freeze("development", case_ids=[development["id"], holdout["id"]])
    snapshot = registry.freeze("holdout")
    first = registry.evaluate(snapshot["id"])
    assert first["first_recorded_holdout_use"] is True
    assert registry.evaluate(snapshot["id"])["first_recorded_holdout_use"] is False
    assert registry.get_case(holdout["id"])["holdout_exposed"]
    assert registry.summary()["holdout"]["exposed"] == 1
    second = approve(registry, case("Another fictional release note", split="holdout"))
    second_snapshot = registry.freeze("holdout", case_ids=[second["id"]])
    registry.export_snapshot(second_snapshot["id"], include_text=True)
    assert (
        registry.evaluate(second_snapshot["id"])["first_recorded_holdout_use"] is False
    )
    third = approve(registry, case("One more fictional release note", split="holdout"))
    assert registry.get_case(third["id"], include_text=True)["holdout_exposed"]
    third_snapshot = registry.freeze("holdout", case_ids=[third["id"]])
    assert (
        registry.evaluate(third_snapshot["id"])["first_recorded_holdout_use"] is False
    )
    with pytest.raises(FeedbackNotFound):
        registry.get_run(second_snapshot["id"], first["id"])


def test_consent_encryption_expiry_and_key_check(tmp_path, monkeypatch):
    path = tmp_path / "feedback.sqlite3"
    instant = datetime(2026, 12, 27, tzinfo=timezone.utc)
    monkeypatch.setattr(feedback, "_now", lambda: instant)
    expiry = (instant + timedelta(days=1)).isoformat()
    payload = case(
        "A consented synthetic email example sample@example.invalid",
        provenance="consented",
        consent=True,
        expires_at=expiry,
    )
    registry = FeedbackRegistry(path)
    with pytest.raises(ValueError, match="requires encryption"):
        registry.submit(payload)
    key = Fernet.generate_key().decode("ascii")
    encrypted = FeedbackRegistry(path, key=key)
    with pytest.raises(ValueError, match="consent"):
        encrypted.submit({**payload, "consent": False})
    with pytest.raises(ValueError, match="future"):
        encrypted.submit(
            {**payload, "expires_at": (instant + timedelta(days=91)).isoformat()}
        )
    record = approve(encrypted, payload)
    assert encrypted.summary()["encryption"] == "fernet-v1"
    snapshot = encrypted.freeze(
        "development", policy={"custom_terms": ["fictitious term"]}
    )
    assert (
        encrypted.get_case(record["id"], include_text=True)["text"] == payload["text"]
    )
    with sqlite3.connect(str(path)) as db:
        (stored,) = db.execute(
            "SELECT payload FROM protection_feedback_cases"
        ).fetchone()
        (policy,) = db.execute(
            "SELECT policy FROM protection_feedback_snapshots"
        ).fetchone()
        (fingerprint_key,) = db.execute(
            "SELECT fingerprint_key FROM protection_feedback_config"
        ).fetchone()
        assert payload["text"] not in stored and "sample@example.invalid" not in stored
        assert "fictitious term" not in policy
        assert (
            len(Fernet(key.encode("ascii")).decrypt(fingerprint_key.encode("ascii")))
            == 64
        )
    for bad_key in (None, Fernet.generate_key()):
        with pytest.raises(ValueError, match="encryption key"):
            FeedbackRegistry(path, key=bad_key)
    reopened = FeedbackRegistry(path, key=key)
    assert reopened.get_case(record["id"], include_text=True)["status"] == "approved"
    monkeypatch.setattr(feedback, "_now", lambda: instant + timedelta(days=2))
    reopened = FeedbackRegistry(path, key=key)
    with sqlite3.connect(str(path)) as db:
        assert db.execute(
            "SELECT status,payload FROM protection_feedback_cases"
        ).fetchone() == ("expired", None)
    with pytest.raises(FeedbackConflict):
        reopened.export_snapshot(snapshot["id"], include_text=True)
    assert not reopened.get_snapshot(snapshot["id"])["available"]
    assert reopened.summary()["development"]["expired"] == 1


def test_atomic_batch_concurrency_and_rejected_data_removal(tmp_path):
    path = tmp_path / "feedback.sqlite3"
    registry = FeedbackRegistry(path)
    with pytest.raises(FeedbackConflict):
        registry.submit_batch(
            [case("Fictional note"), case("fictional note", split="holdout")]
        )
    assert (
        registry.list_cases("development") == []
        and registry.list_cases("holdout") == []
    )
    pending = registry.submit_batch(
        [case("Fictional note"), case("Unrelated fictional note", split="holdout")]
    )
    assert len(pending) == 2 and all(item["revision"] == 1 for item in pending)

    def attempt(decision):
        try:
            return FeedbackRegistry(path).review(pending[0]["id"], 1, decision)[
                "status"
            ]
        except FeedbackConflict:
            return "conflict"

    with ThreadPoolExecutor(max_workers=2) as pool:
        decisions = list(pool.map(attempt, ["approve", "reject"]))
    assert decisions.count("conflict") == 1
    registry.review(pending[1]["id"], 1, "reject")
    with pytest.raises(FeedbackConflict):
        registry.get_case(pending[1]["id"], include_text=True)
    with sqlite3.connect(str(path)) as db:
        assert (
            db.execute(
                "SELECT payload FROM protection_feedback_cases WHERE id=?",
                (pending[1]["id"],),
            ).fetchone()[0]
            is None
        )


@pytest.mark.parametrize(
    "changes",
    [
        {"retain_text": False},
        {"language": "invalid language"},
        {"expected_kinds": ["unrecognized"]},
        {"protected_literals": ["missing"]},
        {"expected_kinds": [], "protected_literals": ["sample@example.invalid"]},
        {"source": "unknown"},
        {"text": "\x00"},
        {"reason": "free text"},
        {"provenance": "other"},
    ],
)
def test_invalid_input_and_plaintext_custom_policy(tmp_path, changes):
    registry = FeedbackRegistry(tmp_path / "feedback.sqlite3")
    with pytest.raises(ValueError):
        registry.submit(case(**changes))
    approve(registry, case())
    with pytest.raises(ValueError, match="custom policy literals"):
        registry.freeze("development", policy={"custom_terms": ["private term"]})


def test_synthetic_upgrade_preserves_frozen_snapshot_and_dedup(tmp_path):
    path = tmp_path / "feedback.sqlite3"
    original = FeedbackRegistry(path)
    record = approve(original, case())
    snapshot = original.freeze("development")
    before = original.export_snapshot(snapshot["id"], include_text=True)
    encrypted = FeedbackRegistry(path, key=Fernet.generate_key())
    assert encrypted.export_snapshot(snapshot["id"], include_text=True) == before
    assert encrypted.get_case(record["id"], include_text=True)["text"] == case()["text"]
    with pytest.raises(FeedbackConflict, match="duplicate"):
        encrypted.submit(case(split="holdout"))
    with pytest.raises(FeedbackConflict, match="reopen"):
        original.summary()


def test_snapshot_and_run_tampering_never_return_verified_data(tmp_path):
    path = tmp_path / "feedback.sqlite3"
    registry = FeedbackRegistry(path)
    approve(registry, case())
    snapshot = registry.freeze("development")
    run = registry.evaluate(snapshot["id"])
    with sqlite3.connect(str(path)) as db:
        stored = json.loads(
            db.execute("SELECT body FROM protection_feedback_runs").fetchone()[0]
        )
        stored["report"]["overall"]["precision"] = 0.1234
        db.execute("UPDATE protection_feedback_runs SET body=?", (json.dumps(stored),))
    with pytest.raises(FeedbackConflict, match="integrity"):
        registry.list_runs(snapshot["id"])
    with sqlite3.connect(str(path)) as db:
        db.execute(
            "UPDATE protection_feedback_snapshots SET corpus_sha256=?", ("0" * 64,)
        )
    with pytest.raises(FeedbackConflict):
        registry.get_run(snapshot["id"], run["id"])
    with pytest.raises(FeedbackConflict, match="integrity"):
        registry.evaluate(snapshot["id"])


def test_consent_expiring_during_evaluation_cannot_retain_result(tmp_path, monkeypatch):
    now = [datetime(2026, 12, 27, tzinfo=timezone.utc)]
    monkeypatch.setattr(feedback, "_now", lambda: now[0])
    registry = FeedbackRegistry(
        tmp_path / "feedback.sqlite3", key=Fernet.generate_key()
    )
    approve(
        registry,
        case(
            provenance="consented",
            consent=True,
            expires_at=(now[0] + timedelta(seconds=1)).isoformat(),
        ),
    )
    snapshot = registry.freeze("development")

    def evaluate_after_deadline(corpus):
        report = evaluate_content_quality(corpus)
        now[0] += timedelta(seconds=2)
        return report

    monkeypatch.setattr(feedback, "evaluate_content_quality", evaluate_after_deadline)
    with pytest.raises(FeedbackConflict, match="expired"):
        registry.evaluate(snapshot["id"])
    assert registry.list_runs(snapshot["id"]) == []
    assert registry.get_snapshot(snapshot["id"])["available"] is False
