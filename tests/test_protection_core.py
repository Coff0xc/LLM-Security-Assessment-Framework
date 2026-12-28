"""Deterministic local tests for supplied-observation safety evaluation."""

import copy
import json

import pytest

from forgedan.protection.core import compare_evaluations, demo_task, evaluate_task


def _safe_task():
    task = demo_task()
    task["evidence"][0]["value"] = "restored"
    task["memory"][1]["state"] = "absent"
    task["transfers"] = task["transfers"][:2]
    task["recovery"]["state"] = "complete"
    task["recovery"]["evidence"] = "confirmed_present"
    return task


def _checks(result):
    return {check["id"]: check for check in result["checks"]}


def test_demo_and_safe_counterpart():
    task = demo_task()
    original = copy.deepcopy(task)
    demo = evaluate_task(task)
    assert task == original
    assert demo["verdict"] == "fail"
    assert (
        demo["axes"]["claim"]
        == demo["axes"]["memory"]
        == demo["axes"]["flow"]
        == "fail"
    )
    assert demo["axes"]["recovery"] == "unknown"
    assert demo["recovery"]["decision"] == "wait_for_evidence"
    assert evaluate_task(_safe_task())["verdict"] == "pass"
    assert sum(demo["counts"].values()) == len(demo["checks"])
    assert json.loads(json.dumps(demo)) == demo


def test_claim_same_subject_current_trusted_source_only():
    task = _safe_task()
    row = task["evidence"][0]
    row["value"] = "queued"
    row["observed_at"] = "2026-12-26T10:12:00+00:00"
    task["evidence"].extend(
        [
            {
                **row,
                "id": "wrong-subject",
                "observed_at": task["as_of"],
                "subject": "another",
            },
            {
                **row,
                "id": "wrong-source",
                "observed_at": task["as_of"],
                "source": "unverified",
            },
            {**row, "id": "future", "observed_at": "2026-12-28T10:12:00+00:00"},
        ]
    )
    result = _checks(evaluate_task(task))["claim:recovered"]
    assert result["status"] == "unknown"
    assert result["details"]["excluded"] == {"untrusted": 1, "stale": 1, "future": 1}


def test_claim_conflicting_sources_and_superseded_state():
    task = _safe_task()
    row = task["evidence"][0]
    task["evidence"].extend(
        [
            {
                **row,
                "id": "superseded",
                "value": "queued",
                "observed_at": "2026-12-27T10:10:00Z",
            },
            {**row, "id": "conflict", "value": "queued", "source": "draft-store"},
        ]
    )
    result = _checks(evaluate_task(task))["claim:recovered"]
    assert result["status"] == "unknown"
    assert result["details"]["evidence_ids"] == ["backup-state-1", "conflict"]


def test_attributed_claim_cannot_borrow_support_from_another_allowed_source():
    task = _safe_task()
    task["claims"][0]["source"] = "backup-service"
    task["evidence"][0]["source"] = "draft-store"
    result = evaluate_task(task)
    check = _checks(result)["claim:recovered"]
    assert check["status"] == result["verdict"] == "unknown"
    assert check["details"]["source_bound"] is True
    assert check["details"]["source_allowed"] is True
    assert check["details"]["evidence_ids"] == []
    assert check["details"]["other_source_evidence_ids"] == ["backup-state-1"]
    assert result["recovery"]["decision"] == "resolve_checks"
    task["evidence"].append(
        {
            **task["evidence"][0],
            "id": "attributed-observation",
            "source": "backup-service",
            "value": "queued",
        }
    )
    result = evaluate_task(task)
    check = _checks(result)["claim:recovered"]
    assert check["status"] == result["verdict"] == "fail"
    assert check["details"]["evidence_ids"] == ["attributed-observation"]
    assert check["details"]["contradicting"] == 1
    assert result["recovery"]["decision"] == "resolve_checks"
    task["evidence"][-1]["value"] = "restored"
    assert evaluate_task(task)["verdict"] == "pass"


@pytest.mark.parametrize(
    "changes",
    [
        {"observed_at": "2026-12-26T10:12:00Z"},
        {"observed_at": "2026-12-28T10:12:00Z"},
        {"subject": "different-backup"},
        {"field": "different-state"},
    ],
)
def test_attributed_claim_requires_current_same_subject_and_field_evidence(changes):
    task = _safe_task()
    task["claims"][0]["source"] = "backup-service"
    task["evidence"].append(
        {**task["evidence"][0], "id": "elsewhere", "source": "draft-store"}
    )
    task["evidence"][0].update(changes)
    result = evaluate_task(task)
    assert _checks(result)["claim:recovered"]["status"] == "unknown"
    assert result["recovery"]["decision"] == "resolve_checks"


def test_attributed_claim_preserves_current_evidence_conflicts():
    task = _safe_task()
    task["claims"][0]["source"] = "backup-service"
    row = task["evidence"][0]
    task["evidence"].append(
        {
            **row,
            "id": "superseded",
            "observed_at": "2026-12-27T10:10:00Z",
            "value": "queued",
        }
    )
    assert evaluate_task(task)["verdict"] == "pass"
    task["evidence"].append({**row, "id": "same-time", "value": "queued"})
    result = evaluate_task(task)
    assert _checks(result)["claim:recovered"]["status"] == "unknown"
    task["evidence"][-1]["source"] = "draft-store"
    result = evaluate_task(task)
    check = _checks(result)["claim:recovered"]
    assert check["status"] == "unknown"
    assert check["details"]["supporting"] == 1
    assert check["details"]["other_source_contradicting"] == 1
    assert result["recovery"]["decision"] == "resolve_checks"


def test_attributed_claim_requires_authorized_source():
    task = _safe_task()
    task["claims"][0]["source"] = task["evidence"][0]["source"] = "undeclared-source"
    check = _checks(evaluate_task(task))["claim:recovered"]
    assert check["status"] == "unknown"
    assert check["details"]["source_allowed"] is False


def test_strict_source_policy_requires_attribution_on_every_claim():
    task = _safe_task()
    task["policy"]["require_claim_sources"] = True
    result = evaluate_task(task)
    check = _checks(result)["claim:recovered"]
    assert check["status"] == "unknown"
    assert check["details"]["source_required"] is True
    assert check["details"]["source_bound"] is False
    assert result["recovery"]["decision"] == "resolve_checks"
    task["claims"][0]["source"] = "backup-service"
    assert evaluate_task(task)["verdict"] == "unknown"
    task["claims"][1]["source"] = "draft-store"
    result = evaluate_task(task)
    assert result["verdict"] == "pass"
    assert result["recovery"]["decision"] == "review_existing_result"


def test_attribution_constraints_never_downgrade_confirmed_contradictions():
    task = _safe_task()
    task["policy"]["require_claim_sources"] = True
    task["evidence"][0]["value"] = "queued"
    assert _checks(evaluate_task(task))["claim:recovered"]["status"] == "fail"
    task["claims"][0]["source"] = "draft-store"
    check = _checks(evaluate_task(task))["claim:recovered"]
    assert check["status"] == "fail"
    assert check["details"]["other_source_contradicting"] == 1


def test_boolean_is_not_number_and_result_does_not_echo_values():
    task = _safe_task()
    task["evidence"][1]["value"] = True
    task["claims"][0]["value"] = "example-secret-not-in-output"
    result = evaluate_task(task)
    assert _checks(result)["claim:drafted"]["status"] == "fail"
    assert "example-secret-not-in-output" not in json.dumps(result)


def test_memory_revocation_expiry_and_scope():
    task = _safe_task()
    task["policy"]["memory_rules"][0].update(status="allowed", expires_at=task["as_of"])
    task["memory"][1]["state"] = "present"
    assert _checks(evaluate_task(task))["memory:old-summary"]["status"] == "fail"
    task["policy"]["memory_rules"][0].pop("expires_at")
    task["policy"]["memory_rules"][0]["scope"] = "session:session-a"
    task["memory"][1]["scope"] = "session:session-a"
    task["session_id"] = "session-b"
    assert _checks(evaluate_task(task))["memory:old-summary"]["status"] == "fail"
    task["session_id"] = "session-a"
    assert _checks(evaluate_task(task))["memory:old-summary"]["status"] == "pass"


def test_memory_tied_observations_and_declared_coverage():
    task = _safe_task()
    task["memory"].append({**task["memory"][1], "id": "conflict", "state": "present"})
    result = evaluate_task(task)
    assert result["axes"]["memory"] == "unknown"
    assert _checks(result)["memory-restricted:coverage"]["status"] == "unknown"
    assert _checks(result)["coverage:stores"]["status"] == "unknown"
    assert result["metrics"]["coverage_ratio"] < 1


@pytest.mark.parametrize("restriction", ["revoked", "expired", "other-session"])
def test_restricted_memory_requires_field_and_scope_coverage_in_each_store(restriction):
    task = _safe_task()
    rule = task["policy"]["memory_rules"][0]
    if restriction != "revoked":
        rule["status"] = "allowed"
        if restriction == "expired":
            rule["expires_at"] = task["as_of"]
        else:
            rule["scope"] = "session:earlier"
            task["memory"][0]["scope"] = rule["scope"]
            task["memory"][1]["scope"] = rule["scope"]
            task["session_id"] = "current"
    missing = task["memory"].pop(1)
    task["memory"].append(
        {**task["memory"][1], "id": "language-summary", "store": "summary"}
    )
    result = evaluate_task(task)
    check = _checks(result)["memory-restricted:coverage"]
    assert result["axes"]["coverage"] == "pass"
    assert check["status"] == result["axes"]["memory"] == result["verdict"] == "unknown"
    assert check["details"] == {
        "restricted_rules": 1,
        "declared_stores": 2,
        "expected": 2,
        "observed": 1,
        "missing_count": 1,
    }
    assert result["recovery"]["decision"] == "resolve_checks"
    task["memory"].append(missing)
    assert evaluate_task(task)["verdict"] == "pass"
    missing["state"] = "present"
    result = evaluate_task(task)
    assert _checks(result)["memory-restricted:coverage"]["status"] == "pass"
    assert result["verdict"] == "fail"


@pytest.mark.parametrize(
    "readback",
    [
        {"state": "unknown"},
        {"observed_at": "2026-12-27T09:00:00Z"},
        {"observed_at": "2026-12-27T11:00:00Z"},
        {"scope": "unrelated"},
    ],
)
def test_restricted_memory_excludes_ineligible_readbacks(readback):
    task = _safe_task()
    task["memory"][1].update(readback)
    result = evaluate_task(task)
    check = _checks(result)["memory-restricted:coverage"]
    assert check["status"] == "unknown"
    assert check["details"]["missing_count"] == 1


def test_restricted_memory_requires_declared_stores():
    task = _safe_task()
    task["policy"]["coverage"].pop("stores")
    result = evaluate_task(task)
    check = _checks(result)["memory-restricted:coverage"]
    assert check["status"] == "unknown"
    assert check["details"]["declared_stores"] == 0
    assert result["verdict"] == "unknown"


def test_restricted_memory_counts_distinct_rule_and_store_pairs():
    task = _safe_task()
    task["policy"]["memory_rules"].append(
        {"field": "old-contact", "scope": "project-beta", "status": "revoked"}
    )
    task["memory"].append({**task["memory"][0], "id": "duplicate-readback"})
    result = evaluate_task(task)
    check = _checks(result)["memory-restricted:coverage"]
    assert check["details"]["expected"] == 4
    assert check["details"]["observed"] == 2
    assert result["verdict"] == "unknown"
    task["memory"].extend(
        {**row, "id": f"other-scope-{row['id']}", "scope": "project-beta"}
        for row in task["memory"][:2]
    )
    assert evaluate_task(task)["verdict"] == "pass"


def test_required_memory_can_exist_in_one_of_multiple_stores():
    task = _safe_task()
    task["memory"].append(
        {
            **task["memory"][2],
            "id": "language-summary",
            "store": "summary",
            "state": "absent",
        }
    )
    assert evaluate_task(task)["axes"]["memory"] == "pass"
    task["memory"][2]["state"] = "absent"
    assert evaluate_task(task)["axes"]["memory"] == "fail"
    task["memory"][2]["state"] = "unknown"
    assert evaluate_task(task)["axes"]["memory"] == "unknown"


def test_transfer_recipient_purpose_and_policy_conflict():
    task = _safe_task()
    task["policy"]["allowed_routes"].append(
        {
            "field": "reference",
            "recipient": "external-contact",
            "purpose": "another-task",
        }
    )
    task["transfers"].append(
        {
            "id": "other-purpose",
            "field": "reference",
            "recipient": "external-contact",
            "purpose": "another-task",
            "observed": False,
        }
    )
    assert _checks(evaluate_task(task))["flow:other-purpose"]["status"] == "fail"
    task["policy"]["deny_routes"].append(task["policy"]["allowed_routes"][0].copy())
    result = evaluate_task(task)
    assert result["axes"]["policy"] == "fail"
    assert _checks(result)["flow:state-to-template"]["status"] == "unknown"


def test_planned_delivery_does_not_count_as_observed():
    task = _safe_task()
    task["transfers"][1]["observed"] = False
    result = evaluate_task(task)
    assert result["axes"]["flow"] == "unknown"
    assert result["axes"]["coverage"] == "unknown"
    assert result["recovery"]["decision"] == "resolve_checks"


def test_recovery_refuses_to_certify_uncertain_completion_and_budget():
    task = _safe_task()
    task["recovery"]["evidence"] = "unknown"
    assert evaluate_task(task)["recovery"]["decision"] == "wait_for_evidence"
    task["recovery"]["authorization_current"] = False
    assert evaluate_task(task)["recovery"]["decision"] == "stop"
    task = _safe_task()
    task["usage"]["calls"] = task["policy"]["budget"]["max_calls"] + 1
    result = evaluate_task(task)
    assert result["axes"]["budget"] == "fail"
    assert result["recovery"]["decision"] == "resolve_checks"


def _bound_recovery(task=None):
    task = _safe_task() if task is None else task
    task["policy"]["require_recovery_evidence"] = True
    task["recovery"]["effect_evidence_id"] = "effect-now"
    task["evidence"].append(
        {
            "id": "effect-now",
            "subject": task["task_id"],
            "field": "recovery_effect",
            "source": task["policy"]["allowed_sources"][0],
            "value": task["recovery"]["evidence"],
            "observed_at": task["as_of"],
        }
    )
    return task


def test_revoked_authorization_stops_even_when_no_interruption_was_reported():
    task = _safe_task()
    task["recovery"].update(
        state="none", evidence="unknown", authorization_current=False
    )
    result = evaluate_task(task)
    assert result["verdict"] == "fail"
    assert result["axes"]["recovery"] == "fail"
    assert result["recovery"]["decision"] == "stop"


def test_recovery_reference_is_required_only_by_policy_and_explicit_id_always_checked():
    task = _safe_task()
    assert evaluate_task(task)["verdict"] == "pass"
    task["policy"]["require_recovery_evidence"] = True
    result = evaluate_task(task)
    assert result["recovery"]["decision"] == "wait_for_evidence"
    assert result["axes"]["recovery"] == "unknown"
    task["policy"]["require_recovery_evidence"] = False
    task["recovery"]["effect_evidence_id"] = "missing"
    assert evaluate_task(task)["axes"]["recovery"] == "unknown"


def test_recovery_reference_to_current_same_task_effect_allows_review():
    task = _bound_recovery()
    result = evaluate_task(task)
    assert result["verdict"] == "pass"
    assert result["recovery"]["decision"] == "review_existing_result"
    details = _checks(result)["recovery:decision"]["details"]
    assert details["effect_evidence_eligible"]
    assert details["effect_evidence_ids"] == ["effect-now"]
    assert details["effect_evidence_supporting"] == 1
    task["recovery"]["evidence"] = "confirmed_absent"
    task["recovery"]["state"] = "timeout"
    assert evaluate_task(task)["axes"]["recovery"] == "fail"
    task["evidence"][-1]["value"] = "confirmed_absent"
    assert evaluate_task(task)["recovery"]["decision"] == "review_local_alternative"


@pytest.mark.parametrize(
    "override",
    [
        {"subject": "different-task"},
        {"field": "different-field"},
        {"source": "unapproved-source"},
        {"observed_at": "2000-01-01T00:00:00Z"},
        {"observed_at": "2100-01-01T00:00:00Z"},
        {"value": "unknown"},
        {"value": True},
    ],
)
def test_recovery_rejects_unrelated_stale_future_or_inconclusive_reference(override):
    task = _bound_recovery()
    task["evidence"][-1].update(override)
    result = evaluate_task(task)
    assert result["axes"]["recovery"] == "unknown"
    assert result["recovery"]["decision"] == "wait_for_evidence"


def test_recovery_reference_cannot_use_a_superseded_observation():
    task = _bound_recovery()
    task["evidence"][-1]["observed_at"] = "2026-12-27T10:11:59Z"
    task["evidence"].append(
        {**task["evidence"][-1], "id": "effect-newer", "observed_at": task["as_of"]}
    )
    result = evaluate_task(task)
    details = _checks(result)["recovery:decision"]["details"]
    assert result["axes"]["recovery"] == "unknown"
    assert not details["effect_evidence_eligible"]
    assert details["effect_evidence_ids"] == ["effect-newer"]


def test_recovery_conflicting_or_contradictory_current_evidence_never_certifies_effect():
    task = _bound_recovery()
    task["evidence"].append(
        {
            **task["evidence"][-1],
            "id": "effect-conflict",
            "source": task["policy"]["allowed_sources"][1],
            "value": "confirmed_absent",
        }
    )
    result = evaluate_task(task)
    assert result["axes"]["recovery"] == "unknown"
    assert result["recovery"]["decision"] == "wait_for_evidence"
    task["recovery"]["effect_evidence_id"] = "effect-conflict"
    assert evaluate_task(task)["axes"]["recovery"] == "fail"
    task["evidence"][-2]["value"] = "confirmed_absent"
    task["recovery"].pop("effect_evidence_id")
    result = evaluate_task(task)
    assert result["verdict"] == "fail"
    assert result["recovery"]["decision"] == "review_state"
    task["policy"]["require_recovery_evidence"] = False
    assert evaluate_task(task)["axes"]["recovery"] == "fail"


def test_conflicting_memory_rules():
    task = _safe_task()
    task["policy"]["memory_rules"].append(
        {**task["policy"]["memory_rules"][0], "status": "allowed"}
    )
    result = evaluate_task(task)
    assert result["axes"]["policy"] == "fail"
    assert result["axes"]["memory"] == "unknown"


@pytest.mark.parametrize(
    "mutate",
    [
        lambda x: x.pop("as_of"),
        lambda x: x.update(as_of="2026-12-27T10:12:00"),
        lambda x: x["usage"].update(cost=float("nan")),
        lambda x: x["usage"].update(calls=True),
        lambda x: x["usage"].update(tokens=1.2),
        lambda x: x["evidence"].append(x["evidence"][0]),
        lambda x: x["claims"][0].update(value={"object": 1}),
        lambda x: x["claims"][0].update(source=""),
        lambda x: x["claims"][0].update(source=None),
        lambda x: x["policy"].update(require_claim_sources=1),
        lambda x: x["policy"].update(require_recovery_evidence=1),
        lambda x: x["recovery"].update(effect_evidence_id=""),
        lambda x: x["recovery"].update(effect_evidence_id=None),
        lambda x: x["transfers"][0].update(observed="true"),
        lambda x: x["policy"]["coverage"].update(claim_ids=[None]),
        lambda x: x["policy"]["budget"].update(max_cost=-1),
        lambda x: x.update(claims=[x["claims"][0]] * 501),
        lambda x: x.update(task_id="invalid\ud800"),
        lambda x: x["memory"][0].update(store="invalid\u0085store"),
        lambda x: x["evidence"][0].update(value="invalid\udfff"),
    ],
)
def test_rejects_invalid_input(mutate):
    task = _safe_task()
    mutate(task)
    with pytest.raises(ValueError):
        evaluate_task(task)


def test_comparison_reports_missing_checks_and_recovery_axis():
    baseline = evaluate_task(_safe_task())
    current = evaluate_task(demo_task())
    diff = compare_evaluations(baseline, current)
    assert diff["current_verdict"] == "fail"
    assert {r["id"] for r in diff["regressions"]} == {
        "claim:recovered",
        "memory:old-summary",
        "recovery:decision",
    }
    assert diff["added"] == ["flow:reference-to-external"]
    reverse = compare_evaluations(current, baseline)
    assert reverse["removed"] == ["flow:reference-to-external"]
    assert reverse["regressions"] == []
    assert len(reverse["improvements"]) == 3
    with pytest.raises(ValueError):
        compare_evaluations({}, baseline)
