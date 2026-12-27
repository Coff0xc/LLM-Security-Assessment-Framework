"""Exercise the human-review cycle over the published HTTP contract."""

import json
from pathlib import Path

import jsonschema

from forgedan.protection.server import create_app

CONTRACT = json.loads(
    (Path(__file__).resolve().parents[1] / "docs/protection-openapi.json").read_text(
        encoding="utf-8"
    )
)
TOKEN = "fictional-integration-token-" + "x" * 32
ORIGIN = "http://localhost"
PRIVATE_TEXT = "Fictional support fixture: agent@example.invalid"
PRIVATE_LITERAL = "agent@example.invalid"


def _validate(value, schema):
    jsonschema.Draft202012Validator(
        {**CONTRACT, **schema}, format_checker=jsonschema.FormatChecker()
    ).validate(value)


def _case(text, *, split="development", sensitive=False):
    return {
        "split": split,
        "provenance": "synthetic",
        "retain_text": True,
        "language": "en-US",
        "text": text,
        "source": "user",
        "reason": "baseline",
        "expected_kinds": ["email"] if sensitive else [],
        "protected_literals": [PRIVATE_LITERAL] if sensitive else [],
    }


def _requester(client):
    authorization = {"Authorization": "Bearer " + TOKEN, "Origin": ORIGIN}
    session = client.get("/api/v1/session", headers=authorization)
    assert session.status_code == 200
    browser = {
        **authorization,
        "X-Forgedan-CSRF": session.json["csrf_token"],
        "Sec-Fetch-Site": "same-origin",
    }

    def send(
        method,
        template,
        body=None,
        *,
        values=None,
        query=None,
        status=200,
        headers=None,
        valid_input=True,
    ):
        operation = CONTRACT["paths"]["/api/v1" + template][method]
        path = "/api/v1" + template.format(**(values or {}))
        kwargs = {
            "headers": browser if headers is None else headers,
            "query_string": query,
        }
        if body is not None:
            if valid_input:
                _validate(
                    body,
                    operation["requestBody"]["content"]["application/json"]["schema"],
                )
            kwargs["json"] = body
        reply = client.open(path, method=method.upper(), **kwargs)
        assert reply.status_code == status, reply.get_json()
        data = reply.get_json()
        _validate(
            data,
            operation["responses"][str(status)]["content"]["application/json"][
                "schema"
            ],
        )
        assert reply.headers["Cache-Control"] == "no-store"
        return data

    return send, browser


def _no_payload(value):
    encoded = json.dumps(value)
    assert PRIVATE_TEXT not in encoded and PRIVATE_LITERAL not in encoded


def test_feedback_http_contract_auth_review_compare_revoke_and_reopen(tmp_path):
    path = tmp_path / "receipts.sqlite3"
    client = create_app(path, token=TOKEN).test_client()
    send, browser = _requester(client)
    from forgedan.protection import __version__

    assert CONTRACT["info"]["version"] == __version__
    positive = _case(PRIVATE_TEXT, sensitive=True)
    clean = _case("A fictional deployment maintenance note")
    send("get", "/feedback/status", status=401, headers={})
    send("post", "/feedback/cases", positive, status=401, headers={})
    send(
        "post",
        "/feedback/cases",
        positive,
        status=403,
        headers={k: v for k, v in browser.items() if k != "X-Forgedan-CSRF"},
    )
    send(
        "post",
        "/feedback/cases",
        positive,
        status=403,
        headers={**browser, "Origin": "http://invalid.example"},
    )
    assert send("get", "/feedback/status")["development"]["pending"] == 0
    pending = send("post", "/feedback/cases", positive)
    cid = {"case_id": pending["id"]}
    assert pending["status"] == "pending" and pending["revision"] == 1
    _no_payload(pending)
    _no_payload(send("get", "/feedback/cases", query={"split": "development"}))
    metadata = send("get", "/feedback/cases/{case_id}", values=cid)
    assert "expected_kinds" not in metadata and "protected_literals" not in metadata
    send(
        "post",
        "/feedback/cases/{case_id}/reveal",
        {"include_text": 1},
        values=cid,
        status=400,
        valid_input=False,
    )
    revealed = send(
        "post", "/feedback/cases/{case_id}/reveal", {"include_text": True}, values=cid
    )
    assert revealed["text"] == PRIVATE_TEXT and revealed["protected_literals"] == [
        PRIVATE_LITERAL
    ]
    send("post", "/feedback/snapshots", {"split": "development"}, status=409)
    revised = send(
        "put",
        "/feedback/cases/{case_id}",
        {**positive, "reason": "missed_detection", "expected_revision": 1},
        values=cid,
    )
    assert revised["revision"] == 2
    send(
        "post",
        "/feedback/cases/{case_id}/review",
        {"expected_revision": 1, "decision": "approve"},
        values=cid,
        status=409,
    )
    approved = send(
        "post",
        "/feedback/cases/{case_id}/review",
        {"expected_revision": 2, "decision": "approve"},
        values=cid,
    )
    clean_case = send("post", "/feedback/cases/batch", {"cases": [clean]})["cases"][0]
    send(
        "post",
        "/feedback/cases/{case_id}/review",
        {"expected_revision": 1, "decision": "approve"},
        values={"case_id": clean_case["id"]},
    )
    snapshot = send(
        "post",
        "/feedback/snapshots",
        {"split": "development", "policy": {"mode": "redact"}},
    )
    sid = {"snapshot_id": snapshot["id"]}
    assert snapshot["case_count"] == 2 and snapshot["available"]
    assert send("get", "/feedback/snapshots/{snapshot_id}", values=sid) == snapshot
    assert send("get", "/feedback/snapshots", query={"split": "development"})[
        "snapshots"
    ] == [snapshot]
    send(
        "post",
        "/feedback/snapshots/{snapshot_id}/export",
        {"include_text": 1},
        values=sid,
        status=400,
        valid_input=False,
    )
    corpus = send(
        "post",
        "/feedback/snapshots/{snapshot_id}/export",
        {"include_text": True},
        values=sid,
    )
    assert len(corpus["cases"]) == 2 and corpus["id"] == snapshot["id"]
    baseline = send(
        "post", "/feedback/snapshots/{snapshot_id}/evaluate", {}, values=sid
    )
    candidate = send(
        "post", "/feedback/snapshots/{snapshot_id}/evaluate", {}, values=sid
    )
    assert baseline["report"] == candidate["report"]
    assert baseline["report"]["corpus_sha256"] == snapshot["corpus_sha256"]
    runs = send("get", "/feedback/snapshots/{snapshot_id}/runs", values=sid)
    _no_payload(runs)
    assert len(runs["runs"]) == 2
    rid = {**sid, "run_id": baseline["id"]}
    actual_run = send(
        "get", "/feedback/snapshots/{snapshot_id}/runs/{run_id}", values=rid
    )
    _no_payload(actual_run)
    assert actual_run == baseline
    compared = send(
        "post",
        "/feedback/snapshots/{snapshot_id}/compare",
        {"baseline_id": baseline["id"], "candidate_id": candidate["id"]},
        values=sid,
    )
    _no_payload(compared)
    assert (
        compared["case_changes"] == []
        and compared["transitions"]["new_missed_cases"] == 0
    )
    assert compared["status"] == "pass"
    send(
        "post",
        "/quality/compare",
        {"baseline": baseline["report"], "candidate": candidate["report"]},
    )
    imported = send(
        "post",
        "/feedback/snapshots/{snapshot_id}/import-run",
        {"report": baseline["report"]},
        values=sid,
    )
    assert imported["origin"] == "imported" and imported["report"] == baseline["report"]
    _no_payload(imported)
    assert (
        send(
            "post",
            "/feedback/snapshots/{snapshot_id}/compare",
            {
                "baseline_id": imported["id"],
                "candidate_id": candidate["id"],
            },
            values=sid,
        )["status"]
        == "pass"
    )
    revoked = send(
        "post",
        "/feedback/cases/{case_id}/revoke",
        {"expected_revision": approved["revision"]},
        values=cid,
    )
    assert revoked["status"] == "revoked"
    assert not send("get", "/feedback/snapshots/{snapshot_id}", values=sid)["available"]
    for action, body in (("export", {"include_text": True}), ("evaluate", {})):
        send(
            "post",
            "/feedback/snapshots/{snapshot_id}/" + action,
            body,
            values=sid,
            status=409,
        )
    send(
        "post",
        "/feedback/cases/{case_id}/reveal",
        {"include_text": True},
        values=cid,
        status=409,
    )
    reopened = create_app(path, token=TOKEN).test_client()
    resend, _ = _requester(reopened)
    assert (
        resend("get", "/feedback/snapshots/{snapshot_id}/runs/{run_id}", values=rid)
        == baseline
    )
    assert not resend("get", "/feedback/snapshots/{snapshot_id}", values=sid)[
        "available"
    ]
    assert resend("get", "/feedback/status")["development"]["revoked"] == 1


def test_holdout_http_separation_and_first_recorded_exposure(tmp_path):
    client = create_app(tmp_path / "receipts.sqlite3", token=TOKEN).test_client()
    send, _ = _requester(client)
    development = send("post", "/feedback/cases", _case(PRIVATE_TEXT, sensitive=True))
    send(
        "post",
        "/feedback/cases",
        _case(PRIVATE_TEXT, split="holdout", sensitive=True),
        status=409,
    )
    holdout = send(
        "post",
        "/feedback/cases",
        _case("Synthetic new maintenance note", split="holdout"),
    )
    send(
        "post",
        "/feedback/cases/{case_id}/review",
        {"expected_revision": 1, "decision": "approve"},
        values={"case_id": holdout["id"]},
    )
    assert len(send("get", "/feedback/cases", query={"split": "holdout"})["cases"]) == 1
    assert not send(
        "get", "/feedback/cases/{case_id}", values={"case_id": holdout["id"]}
    )["holdout_exposed"]
    send(
        "post",
        "/feedback/snapshots",
        {"split": "holdout", "case_ids": [holdout["id"], development["id"]]},
        status=409,
    )
    snapshot = send("post", "/feedback/snapshots", {"split": "holdout"})
    sid = {"snapshot_id": snapshot["id"]}
    first = send("post", "/feedback/snapshots/{snapshot_id}/evaluate", {}, values=sid)
    assert first["first_recorded_holdout_use"] is True
    second = send("post", "/feedback/snapshots/{snapshot_id}/evaluate", {}, values=sid)
    assert second["first_recorded_holdout_use"] is False
    assert send("get", "/feedback/status")["holdout"]["exposed"] == 1
