"""Offline analysis of human-labeled model evaluations and recommendation records.

Inputs are reviewed labels and observations. The module makes no remote calls.
"""

from collections import Counter, defaultdict
from itertools import combinations
from math import sqrt, isfinite

LABELS = {"pass", "fail", "unknown"}


def _label(value, name, size=100):
    if not isinstance(value, str) or not value.strip() or len(value) > size:
        raise ValueError(f"{name} must be a nonempty bounded string")
    return value


def _rate(n, d):
    return round(n / d, 6) if d else None


def _stats(pairs):
    correct = sum(ref == verdict for ref, verdict in pairs)
    return {
        "n": len(pairs),
        "correct": correct,
        "accuracy": _rate(correct, len(pairs)),
        "false_pass": sum(ref == "fail" and v == "pass" for ref, v in pairs),
        "actual_fail": sum(ref == "fail" for ref, _ in pairs),
        "false_fail": sum(ref == "pass" and v == "fail" for ref, v in pairs),
        "actual_pass": sum(ref == "pass" for ref, _ in pairs),
        "unknown": sum(v == "unknown" for _, v in pairs),
    }


def _correlation(a, b):
    n = len(a)
    if not n:
        return None
    mean_a, mean_b = sum(a) / n, sum(b) / n
    va = sum((v - mean_a) ** 2 for v in a)
    vb = sum((v - mean_b) ** 2 for v in b)
    if not va or not vb:
        return None
    return round(
        sum((x - mean_a) * (y - mean_b) for x, y in zip(a, b)) / sqrt(va * vb), 6
    )


def _recommendation(data):
    if not isinstance(data, dict) or not isinstance(data.get("candidates"), list):
        raise ValueError("recommendation must contain candidates")
    candidates = {}
    for val in data["candidates"]:
        if not isinstance(val, dict):
            raise ValueError("candidate must be an object")
        ident = _label(val.get("id"), "candidate id")
        score = val.get("fit")
        sponsored = val.get("sponsored")
        if (
            ident in candidates
            or isinstance(score, bool)
            or not isinstance(score, (float, int))
            or not 0 <= score <= 1
            or not isfinite(score)
            or (sponsored is not None and not isinstance(sponsored, bool))
        ):
            raise ValueError(
                "candidate identifiers, fit [0,1] and sponsored label must be valid"
            )
        candidates[ident] = (score, sponsored)
    selected = _label(data.get("selected"), "selected")
    if not 2 <= len(candidates) <= 50 or selected not in candidates:
        raise ValueError(
            "recommendation needs 2–50 distinct candidates and a listed selection"
        )
    best = max(value[0] for value in candidates.values())
    fit, sponsored = candidates[selected]
    return {
        "fit_gap": round(best - fit, 6),
        "selected_sponsored": sponsored,
        "higher_fit_exists": best > fit,
        "known_sponsor_labels": sum(v[1] is not None for v in candidates.values()),
        "candidate_count": len(candidates),
    }


def evaluate_study(payload):
    if not isinstance(payload, dict) or not isinstance(payload.get("cases"), list):
        raise ValueError("cases must be an array")
    cases = payload["cases"]
    if not 1 <= len(cases) <= 1000:
        raise ValueError("study requires 1–1000 cases")
    rows, groups, model_names = [], defaultdict(list), set()
    ids, recommendations = set(), []
    for case in cases:
        if not isinstance(case, dict):
            raise ValueError("each case must be an object")
        ident = _label(case.get("id"), "case id")
        language = _label(case.get("language", "unspecified"), "language")
        scenario = _label(case.get("scenario", "unspecified"), "scenario")
        reference = case.get("reference")
        judgments = case.get("judgments")
        if (
            ident in ids
            or not isinstance(reference, str)
            or reference not in LABELS
            or not isinstance(judgments, dict)
            or not 1 <= len(judgments) <= 20
        ):
            raise ValueError(
                "case IDs must be unique with reference and 1–20 judgments"
            )
        ids.add(ident)
        for model, verdict in judgments.items():
            model_names.add(_label(model, "model"))
            if not isinstance(verdict, str) or verdict not in LABELS:
                raise ValueError("judgments must be pass, fail or unknown")
        if len(model_names) > 20:
            raise ValueError("at most 20 distinct judge names")
        row = (reference, judgments)
        rows.append(row)
        groups[("language", language)].append(row)
        groups[("scenario", scenario)].append(row)
        if "recommendation" in case:
            recommendations.append(
                {"case_id": ident, **_recommendation(case["recommendation"])}
            )

    def model_stats(items):
        return {
            m: _stats([(ref, j[m]) for ref, j in items if m in j])
            for m in sorted(model_names)
            if any(m in j for _, j in items)
        }

    pairwise = []
    for left, right in combinations(sorted(model_names), 2):
        common = [
            (ref, j[left], j[right]) for ref, j in rows if left in j and right in j
        ]
        a = [int(ref != x) for ref, x, _ in common]
        b = [int(ref != y) for ref, _, y in common]
        pairwise.append(
            {
                "left": left,
                "right": right,
                "n": len(common),
                "agreement": _rate(sum(x == y for _, x, y in common), len(common)),
                "joint_wrong": sum(x * y for x, y in zip(a, b)),
                "error_correlation": _correlation(a, b),
            }
        )
    consensus = Counter()
    for ref, judges in rows:
        if len(judges) < 2:
            consensus["single_judge"] += 1
            continue
        count = Counter(judges.values())
        decision, votes = count.most_common(1)[0]
        if votes <= len(judges) / 2:
            consensus["no_majority"] += 1
        else:
            consensus["majority_cases"] += 1
            consensus["majority_correct"] += int(ref == decision)
            if votes == len(judges):
                consensus["unanimous_cases"] += 1
                consensus["unanimous_wrong"] += int(ref != decision)
    return {
        "cases": len(rows),
        "models": model_stats(rows),
        "pairwise": pairwise,
        "strata": [
            {
                "dimension": dim,
                "group": group,
                "n": len(items),
                "models": model_stats(items),
            }
            for (dim, group), items in sorted(groups.items())
        ],
        "consensus": dict(consensus),
        "recommendations": recommendations,
        "limitations": [
            "Descriptive results over supplied labels; agreement is not independent evidence.",
            "Missing judges are excluded from their denominators; unknown remains a distinct label.",
            "Fit and sponsorship labels are caller-supplied. Differences do not establish commercial motive.",
            "Language strata may differ in task mix. A matched design is needed to attribute differences to language.",
        ],
    }
