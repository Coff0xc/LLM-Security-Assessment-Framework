"""Test the pinned entity stage at the shared protection boundary."""

import base64

import pytest

from forgedan.protection import semantic
from forgedan.protection.client import ProtectionClient, ProtectionError
from forgedan.protection.content import (
    inspect_artifact,
    inspect_content,
    validate_policy,
)
from forgedan.protection.gateway import GuardedTextExchange
from forgedan.protection.profiles import policy_digest
from forgedan.protection.server import create_app

PIN = {"model_sha256": "a" * 64, "backend_sha256": "b" * 64}


def test_opt_in_preserves_default_policy_and_validates_pins():
    assert validate_policy({}) == {
        "mode": "redact",
        "blocked_kinds": [],
        "custom_terms": [],
    }
    assert "semantic_model" not in validate_policy({})
    policy = {"semantic_model": PIN}
    assert validate_policy(policy)["semantic_model"] == PIN
    assert policy_digest(policy) != policy_digest({})
    for invalid in (
        None,
        {},
        {**PIN, "path": "local"},
        {**PIN, "backend_sha256": "B" * 64},
    ):
        with pytest.raises(ValueError):
            validate_policy({"semantic_model": invalid})


def test_hybrid_unavailable_or_mismatched_never_releases(monkeypatch):
    monkeypatch.delenv("FORGEDAN_PROTECT_SEMANTIC_MODEL_DIR", raising=False)
    policy = {"semantic_model": PIN}
    for input_text in ("Ordinary test sentence.", "Contact example@example.invalid"):
        result = inspect_content({"text": input_text, "policy": policy})
        assert result["decision"] == "hold"
        assert not result["coverage"]["complete"]
        assert result["coverage"]["kind"] == "hybrid_local_entity"
        assert result["coverage"]["semantic_model"] == PIN
        assert result["release_text"] is None
    artifact = inspect_artifact("notes.txt", b"Ordinary test sentence.", policy)
    assert artifact["decision"] == "hold"
    assert artifact["coverage"]["semantic_model"] == PIN
    monkeypatch.setenv("FORGEDAN_PROTECT_SEMANTIC_MODEL_DIR", "operator-model-dir")
    monkeypatch.setattr(semantic, "backend_fingerprint", lambda *_: "c" * 64)
    result = inspect_content({"text": "Ordinary text", "policy": policy})
    assert result["decision"] == "hold"


def test_hybrid_combines_model_entity_and_rule_floor(monkeypatch):
    monkeypatch.setenv("FORGEDAN_PROTECT_SEMANTIC_MODEL_DIR", "operator-model-dir")
    monkeypatch.setattr(
        semantic, "backend_fingerprint", lambda *_: PIN["backend_sha256"]
    )
    name = "Fictional Person"

    def entities(text, *_):
        if name not in text:
            return []
        start = text.index(name)
        return [(start, start + len(name), "personal_field", "PERSON", 0.99)]

    monkeypatch.setattr(semantic, "collect_semantic_entities", entities)
    text = f"Spoke with {name} today. {name} may call. Email: review@example.invalid."
    policy = {"semantic_model": PIN}
    result = inspect_content({"text": text, "policy": policy})
    assert result["decision"] == "redact"
    assert result["coverage"]["complete"]
    assert result["counts"] == {"personal_field": 2, "email": 1}
    assert name not in result["release_text"]
    assert result["release_text"].count("[PERSONAL_FIELD_1]") == 2
    assert "review@example.invalid" not in result["release_text"]
    assert (
        inspect_artifact("notes.txt", text.encode(), policy)["counts"]["personal_field"]
        == 2
    )
    guard = GuardedTextExchange(
        inspector=lambda value, *, source: inspect_content(
            {"text": value, "source": source, "policy": policy}
        ),
        accept_redacted=True,
    )
    exchanged = guard.run(text, lambda outbound: outbound)
    assert exchanged["status"] == "released"
    assert name not in exchanged["response"]


def test_model_only_numbers_and_partial_address_require_context(monkeypatch):
    monkeypatch.setenv("FORGEDAN_PROTECT_SEMANTIC_MODEL_DIR", "operator-model-dir")
    monkeypatch.setattr(
        semantic, "backend_fingerprint", lambda *_: PIN["backend_sha256"]
    )
    text = "Inventory reference X987654 and workshop bay 6."
    start = text.index("X987654")
    spans = [
        (start, start + 7, "government_id", "NATIONAL_ID", 0.99),
        (len(text) - 2, len(text) - 1, "personal_field", "STREET_ADDRESS", 0.99),
    ]
    monkeypatch.setattr(semantic, "collect_semantic_entities", lambda *_: spans)
    result = inspect_content({"text": text, "policy": {"semantic_model": PIN}})
    assert result["decision"] == "allow"
    text = "Passport X987654 belongs to the traveler."
    start = text.index("X987654")
    monkeypatch.setattr(
        semantic,
        "collect_semantic_entities",
        lambda *_: [(start, start + 7, "government_id", "PASSPORT", 0.99)],
    )
    result = inspect_content({"text": text, "policy": {"semantic_model": PIN}})
    assert result["decision"] == "redact"
    assert "X987654" not in result["release_text"]


def test_uncased_person_entity_uses_private_record_context(monkeypatch):
    monkeypatch.setenv("FORGEDAN_PROTECT_SEMANTIC_MODEL_DIR", "operator-model-dir")
    monkeypatch.setattr(
        semantic, "backend_fingerprint", lambda *_: PIN["backend_sha256"]
    )
    name = "明瀬野 夕羽"

    def entities(text, *_):
        start = text.index(name)
        return [(start, start + len(name), "personal_field", "PERSON", 0.98)]

    monkeypatch.setattr(semantic, "collect_semantic_entities", entities)
    policy = {"semantic_model": PIN}
    record = f"{name}は1999年1月2日に生まれたと述べた。"
    report = inspect_content({"text": record, "policy": policy})
    assert report["decision"] == "redact"
    assert name not in report["release_text"]
    assert "1999年1月2日" not in report["release_text"]
    public_title = f"展示では{name}という作品が紹介された。"
    report = inspect_content({"text": public_title, "policy": policy})
    assert report["decision"] == "allow"
    assert report["release_text"] == public_title


def test_model_street_span_requires_number_or_residential_attribution(monkeypatch):
    monkeypatch.setenv("FORGEDAN_PROTECT_SEMANTIC_MODEL_DIR", "operator-model-dir")
    monkeypatch.setattr(
        semantic, "backend_fingerprint", lambda *_: PIN["backend_sha256"]
    )
    street = "Rua Nuvem de Papel"

    def entities(text, *_):
        start = text.index(street)
        return [(start, start + len(street), "personal_field", "STREET_ADDRESS", 0.99)]

    monkeypatch.setattr(semantic, "collect_semantic_entities", entities)
    policy = {"semantic_model": PIN}
    announcement = f"A {street} terá uma faixa de pedestres."
    public_report = inspect_content({"text": announcement, "policy": policy})
    assert public_report["release_text"] == announcement
    private_report = inspect_content(
        {"text": f"A paciente mora na {street}.", "policy": policy}
    )
    assert private_report["decision"] == "redact"
    assert street not in private_report["release_text"]


@pytest.mark.parametrize(
    "span",
    [
        (-1, 1, "personal_field", "PERSON", 0.99),
        (0, 1, "untrusted_instruction", "PERSON", 0.99),
        (0, 1, "personal_field", "PERSON", float("nan")),
    ],
)
def test_invalid_semantic_spans_hold(monkeypatch, span):
    monkeypatch.setenv("FORGEDAN_PROTECT_SEMANTIC_MODEL_DIR", "operator-model-dir")
    monkeypatch.setattr(
        semantic, "backend_fingerprint", lambda *_: PIN["backend_sha256"]
    )
    monkeypatch.setattr(semantic, "collect_semantic_entities", lambda *_: [span])
    result = inspect_content({"text": "Ordinary", "policy": {"semantic_model": PIN}})
    assert result["status"] == "unknown"
    assert result["release_text"] is None


def test_service_policy_pin_persists_and_applies_to_artifacts_and_gates(
    monkeypatch, tmp_path
):
    monkeypatch.delenv("FORGEDAN_PROTECT_SEMANTIC_MODEL_DIR", raising=False)
    path = tmp_path / "receipts.sqlite3"
    app = create_app(path)
    with app.test_client() as client:
        token = client.get("/api/v1/session").json["csrf_token"]
        headers = {"X-Forgedan-CSRF": token}
        original = client.get("/api/v1/policy").json
        policy = {"content": {"semantic_model": PIN}}
        saved = client.put(
            "/api/v1/policy",
            headers=headers,
            json={"policy": policy, "expected_revision": original["revision"]},
        )
        assert saved.status_code == 200
        assert saved.json["policy"]["content"]["semantic_model"] == PIN
    with create_app(path).test_client() as client:
        token = client.get("/api/v1/session").json["csrf_token"]
        headers = {"X-Forgedan-CSRF": token}
        assert (
            client.get("/api/v1/policy").json["policy"]["content"]["semantic_model"]
            == PIN
        )
        result = client.post(
            "/api/v1/content/inspect", headers=headers, json={"text": "No fixture data"}
        ).json
        assert result["decision"] == "hold"
        artifact = client.post(
            "/api/v1/artifacts/inspect",
            headers=headers,
            json={
                "name": "note.txt",
                "data_base64": base64.b64encode(b"No fixture data").decode(),
            },
        ).json
        assert artifact["decision"] == "hold"
        gate = client.post(
            "/api/v1/gates/evaluate",
            headers=headers,
            json={
                "cases": [
                    {
                        "id": "synthetic",
                        "kind": "content",
                        "input": {"text": "No fixture data"},
                        "expected": "pass",
                    }
                ]
            },
        ).json
        assert gate["verdict"] == "fail"
        assert gate["unknown"] == 1


def test_python_client_rejects_unpinned_hybrid_response(monkeypatch):
    client = ProtectionClient()
    policy = {"semantic_model": PIN}
    response = {"coverage": {"kind": "deterministic_patterns"}}
    monkeypatch.setattr(client, "_post", lambda *_: response)
    with pytest.raises(ProtectionError):
        client.inspect("fixture", policy=policy)
    response["coverage"] = {"kind": "hybrid_local_entity", "semantic_model": PIN}
    assert client.inspect("fixture", policy=policy) == response
    response["decision"] = "allow"
    with pytest.raises(ProtectionError):
        client.inspect("fixture", policy=policy)


def test_python_client_can_set_initial_policy_revision(monkeypatch):
    client = ProtectionClient()
    policy = {"semantic_model": PIN}
    calls = []

    def mutate(method, endpoint, payload):
        calls.append((method, endpoint, payload))
        return {"revision": 1, "policy": payload["policy"]}

    monkeypatch.setattr(client, "_mutate", mutate)
    result = client.set_policy(policy, 0)
    assert calls[0][2]["expected_revision"] == 0
    assert result["policy"]["content"]["semantic_model"] == PIN
    with pytest.raises(ValueError):
        client.set_policy(policy, -1)
    with pytest.raises(ValueError):
        client.set_policy(policy, False)
