"""Prepare and optionally publish reproducible source evidence as a GitHub check."""

import json
from pathlib import Path
import re
import subprocess
from urllib.parse import urlsplit

from .workspace import normalize_repository
from .source_audit import _trusted_executable


def check_preview(repo, report, replay):
    """Build a deliberately scoped check result from a locally replayed comparison."""
    canonical = normalize_repository(repo)
    if (
        not isinstance(report, dict)
        or report.get("kind") != "github_commit_comparison"
        or not isinstance(report.get("repo"), str)
        or report["repo"].casefold() != canonical.casefold()
        or not isinstance(report.get("head_sha"), str)
        or not re.fullmatch(r"[0-9a-f]{40}", report["head_sha"])
        or not isinstance(report.get("report_sha256"), str)
        or not re.fullmatch(r"[0-9a-f]{64}", report["report_sha256"])
        or not isinstance(replay, dict)
    ):
        raise ValueError(
            "A valid, repository-bound source comparison report is required"
        )
    status = replay.get("status")
    if status == "observed" and replay.get("matches") is True:
        conclusion, title = "success", "Source evidence reproduced"
    elif (
        status == "mismatch"
        or replay.get("matches") is False
        and status not in ("unknown", None)
    ):
        conclusion, title = "failure", "Source evidence replay mismatch"
    else:
        conclusion, title = "neutral", "Source evidence incomplete or unavailable"
    return {
        "name": "FORGEDAN / Source evidence",
        "head_sha": report["head_sha"],
        "status": "completed",
        "conclusion": conclusion,
        "output": {
            "title": title,
            "summary": (
                f"Repository: `{canonical}`\n\n"
                f"Exact audited commit: `{report['head_sha']}`\n\n"
                f"Comparison report SHA-256: `{report['report_sha256']}`\n\n"
                "This check concerns reproduction of the selected source evidence. "
                "It does not establish runtime enforcement, general code security or the absence of defects."
            ),
        },
    }


def publish_check(repo, payload, *, confirm=False, runner=None):
    """Explicit operator action. No remote request is made in preview mode."""
    canonical = normalize_repository(repo)
    if (
        not isinstance(payload, dict)
        or payload.get("name") != "FORGEDAN / Source evidence"
        or not isinstance(payload.get("head_sha"), str)
        or not re.fullmatch(r"[0-9a-f]{40}", payload["head_sha"])
        or payload.get("conclusion") not in ("success", "failure", "neutral")
        or not isinstance(payload.get("output"), dict)
    ):
        raise ValueError("Invalid FORGEDAN check preview")
    if confirm is not True:
        return {"published": False, "repository": canonical, "payload": payload}
    gh = _trusted_executable("gh")
    if not gh:
        raise ValueError("GitHub CLI is unavailable")
    command = [
        str(Path(gh).resolve()),
        "api",
        "--hostname",
        "github.com",
        "--method",
        "POST",
        f"repos/{canonical}/check-runs",
        "--input",
        "-",
    ]
    try:
        result = (runner or subprocess.run)(
            command,
            input=json.dumps(payload).encode("utf-8"),
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            cwd=str(Path(gh).resolve().parent),
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        raise ValueError(
            "GitHub check publication could not complete; inspect GitHub before retrying"
        ) from None
    if result.returncode != 0 or len(result.stdout) > 1024 * 1024:
        raise ValueError(
            "GitHub check publication unavailable; confirm Checks: write permission and inspect current checks"
        )
    try:
        data = json.loads(result.stdout)
        if (
            type(data.get("id")) is not int
            or data.get("head_sha") != payload["head_sha"]
        ):
            raise ValueError()
    except (ValueError, TypeError, AttributeError, UnicodeError):
        raise ValueError(
            "GitHub returned an unverified publication response; inspect current checks"
        ) from None
    raw_url = data.get("html_url")
    url = None
    if isinstance(raw_url, str):
        try:
            parsed = urlsplit(raw_url)
            if (
                parsed.scheme == "https"
                and parsed.netloc == "github.com"
                and parsed.path.casefold().startswith("/" + canonical.casefold() + "/")
            ):
                url = raw_url
        except ValueError:
            pass
    return {
        "published": True,
        "repository": canonical,
        "check_id": data["id"],
        "head_sha": payload["head_sha"],
        "conclusion": payload["conclusion"],
        "url": url,
    }


def workflow_summary(directory):
    """Generate a safe GitHub Actions job summary from known report files."""
    root = Path(directory)
    rows = [
        "## FORGEDAN evidence",
        "",
        "Source evidence and release fixtures are scoped to this workflow run.",
        "",
    ]
    files = (
        ("source.json", "Source inventory"),
        ("replay.json", "Local replay"),
        ("linked.json", "Commit linkage"),
        ("gate.json", "Labeled gate"),
        ("pr-proof.json", "PR comparison"),
        ("pr-replay.json", "PR replay"),
        ("quality-cycle-regression-v2.json", "Regression quality release gate"),
        ("quality-cycle-regression-v3.json", "Natural record regression gate"),
    )
    for filename, title in files:
        path = root / filename
        state = "unavailable for this run"
        if (
            path.is_file()
            and not path.is_symlink()
            and path.stat().st_size <= 4 * 1024 * 1024
        ):
            try:
                report = json.loads(path.read_text(encoding="utf-8"))
                if not isinstance(report, dict):
                    raise ValueError()
                if isinstance(report.get("report"), dict):
                    report = report["report"]
                candidate = (
                    report.get("status")
                    or report.get("verdict")
                    or (report.get("binding") or {}).get("status")
                    or "recorded"
                )
                if candidate in (
                    "observed",
                    "unknown",
                    "mismatch",
                    "pass",
                    "fail",
                    "matched",
                    "recorded",
                ):
                    state = candidate
            except (ValueError, OSError, TypeError, AttributeError):
                state = "report unavailable or invalid"
        rows.append(f"- {title}: {state}")
    rows.extend(
        [
            "",
            "Download the workflow evidence artifact to reproduce the source report.",
            "Observed declarations and replay results do not establish universal runtime security.",
        ]
    )
    return "\n".join(rows) + "\n"
