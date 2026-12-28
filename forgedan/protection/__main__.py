"""Run the workbench or use its checks without starting an HTTP server."""

import argparse
import ipaddress
import json
import os
from pathlib import Path
import sys
from urllib.parse import urlsplit

from . import __version__
from .assurance import collect_assurance, inspect_github, verify_assurance
from .content import inspect_artifact, inspect_content
from .core import demo_task, evaluate_task
from .gates import evaluate_gate, gate_junit
from .github_checks import check_preview, publish_check, workflow_summary
from .github_registry import GitHubRegistry
from .github_workflow import GitHubWorkflow
from .jsonio import strict_loads
from .quality import evaluate_content_quality, verify_content_quality
from .quality_cycle import compare_quality_reports, normalize_quality_report
from .source_audit import audit_source, verify_source_audit
from .study import evaluate_study
from .workspace import DeveloperWorkspace


def _read(path, maximum=2 * 1024 * 1024):
    with Path(path).open("rb") as stream:
        data = stream.read(maximum + 1)
    if len(data) > maximum:
        raise ValueError("Input exceeds the supported size")
    return data


def _json(path):
    return strict_loads(_read(path))


def _serve(args):
    try:
        from waitress import serve
        from .server import create_app, MAX_BODY
    except ImportError as exc:
        raise ValueError(
            "HTTP service requires pip install 'forgedan[protect]'"
        ) from exc
    try:
        loopback = ipaddress.ip_address(args.host).is_loopback
    except ValueError:
        loopback = args.host == "localhost"
    token = os.environ.get("FORGEDAN_PROTECT_TOKEN")
    if not loopback and not token:
        raise ValueError("Non-loopback binding requires FORGEDAN_PROTECT_TOKEN")
    hosts = args.allowed_host or ["localhost", "127.0.0.1", "[::1]"]
    if args.origin:
        origin_host = urlsplit(args.origin).hostname
        if origin_host and origin_host not in hosts:
            hosts.append(origin_host)
    app = create_app(
        args.database,
        token=token,
        allowed_hosts=hosts,
        external_origin=args.origin,
        history_limit=args.history_limit,
        memory_key=os.environ.get("FORGEDAN_PROTECT_MEMORY_KEY") or None,
        feedback_key=os.environ.get("FORGEDAN_PROTECT_FEEDBACK_KEY") or None,
        source_root=args.source_root
        or (Path.cwd() if (Path.cwd() / ".git").exists() else None),
        github_repositories=args.github_repo
        or [
            item.strip()
            for item in os.environ.get("FORGEDAN_PROTECT_GITHUB_REPOS", "").split(",")
            if item.strip()
        ],
        github_cache=args.github_cache,
        github_webhook_secret=os.environ.get("FORGEDAN_PROTECT_GITHUB_WEBHOOK_SECRET")
        or None,
    )
    print(
        f"FORGEDAN protection workbench {__version__} ("
        f"{'authenticated' if token else 'loopback'})",
        flush=True,
    )
    print(f"Database: {Path(args.database).expanduser().resolve()}", flush=True)
    print(f"Listening: {args.host}:{args.port}", flush=True)
    serve(
        app,
        host=args.host,
        port=args.port,
        threads=args.threads,
        connection_limit=80,
        channel_timeout=30,
        max_request_header_size=32768,
        max_request_body_size=MAX_BODY,
        expose_tracebacks=False,
        clear_untrusted_proxy_headers=True,
    )
    return None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)
    serve = commands.add_parser("serve", help="Start the production WSGI workbench")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8765)
    serve.add_argument(
        "--database",
        default=os.environ.get(
            "FORGEDAN_PROTECT_DB",
            str(Path.home() / ".forgedan" / "protection" / "receipts.sqlite3"),
        ),
    )
    serve.add_argument("--allowed-host", action="append")
    serve.add_argument(
        "--origin", help="External HTTPS origin, when using a TLS reverse proxy"
    )
    serve.add_argument("--history-limit", type=int, default=1000)
    serve.add_argument("--threads", type=int, default=4)
    serve.add_argument(
        "--source-root",
        default=os.environ.get("FORGEDAN_PROTECT_SOURCE_ROOT"),
        help="One authorized local Git checkout",
    )
    serve.add_argument(
        "--github-repo",
        action="append",
        help="Additional authorized github.com owner/name",
    )
    serve.add_argument(
        "--github-cache",
        default=os.environ.get("FORGEDAN_PROTECT_GITHUB_CACHE"),
        help="Dedicated local exact-object cache for authorized GitHub repositories",
    )
    platform_worker = commands.add_parser(
        "platform-worker", help="Process persistent task evaluation jobs"
    )
    platform_worker.add_argument(
        "--database",
        default=os.environ.get(
            "FORGEDAN_PROTECT_DB",
            str(Path.home() / ".forgedan" / "protection" / "receipts.sqlite3"),
        ),
    )
    platform_worker.add_argument(
        "--once", action="store_true", help="Drain available jobs and exit"
    )
    migrate = commands.add_parser(
        "memory-encrypt", help="Explicitly encrypt or rotate the local memory vault"
    )
    migrate.add_argument(
        "--database",
        default=os.environ.get(
            "FORGEDAN_PROTECT_DB",
            str(Path.home() / ".forgedan" / "protection" / "receipts.sqlite3"),
        ),
    )
    commands.add_parser("demo", help="Print a fictional task evidence example")
    for name in ("evaluate", "study", "inspect"):
        sub = commands.add_parser(name)
        sub.add_argument("input", help="Path to UTF-8 JSON")
    gate = commands.add_parser("gate", help="Run labeled content/task release fixtures")
    gate.add_argument("input", help="Path to UTF-8 JSON")
    gate.add_argument("--out", help="Optional path to a new JSON report")
    gate.add_argument("--junit", help="Optional path to a new JUnit XML report")
    file_command = commands.add_parser(
        "artifact", help="Inspect a local supported file"
    )
    file_command.add_argument("input")
    file_command.add_argument("--policy", help="Optional content policy JSON")
    for name in (
        "source-audit",
        "source-verify",
        "assurance-collect",
        "assurance-verify",
    ):
        sub = commands.add_parser(name)
        sub.add_argument("--root", default=".")
        sub.add_argument("--out", help="Write a new JSON report")
        if name.endswith("verify"):
            sub.add_argument("input", help="Previously exported report")
            sub.add_argument(
                "--allow-incomplete",
                action="store_true",
                help="Accept a matching replay with incomplete audit coverage; mismatch still fails",
            )
        else:
            sub.add_argument(
                "--revision",
                default="HEAD" if name == "assurance-collect" else None,
                help="HEAD or an exact local commit SHA",
            )
        if name == "assurance-collect":
            sub.add_argument("--repo", help="Explicit github.com owner/name")
        if name == "source-audit":
            sub.add_argument(
                "--require-rule",
                action="append",
                default=[],
                help="Require observed evidence for this rule (repeatable)",
            )
            sub.add_argument(
                "--require-application-rule",
                action="append",
                default=[],
                help="Require observed application-source evidence (repeatable)",
            )
    github = commands.add_parser(
        "github-inspect", help="Read authorized GitHub metadata using authenticated gh"
    )
    github.add_argument("repo")
    github.add_argument("--ref")
    github.add_argument("--out", help="Write a new JSON snapshot")
    review = commands.add_parser(
        "github-review",
        help="Review exact source evidence for an authorized GitHub PR or commit pair",
    )
    review.add_argument("--repo", required=True)
    review.add_argument("--pr", type=int, help="Pull request number")
    review.add_argument("--base-sha")
    review.add_argument("--head-sha")
    review.add_argument(
        "--prepare",
        action="store_true",
        help="Fetch only the explicitly requested exact commits, read-only",
    )
    review.add_argument(
        "--retain",
        action="store_true",
        help="Retain the completed review in the local registry",
    )
    review.add_argument("--out", help="Write a new JSON review")
    review_verify = commands.add_parser(
        "github-review-verify",
        help="Reproduce a saved GitHub review from local cached objects",
    )
    review_verify.add_argument("input")
    review_verify.add_argument("--repo", required=True)
    review_verify.add_argument("--out")
    check = commands.add_parser(
        "github-check",
        help="Prepare a GitHub check result; publish only with explicit opt-in",
    )
    check.add_argument(
        "input", help="Previously exported GitHub source comparison report"
    )
    check.add_argument("--repo", required=True)
    check.add_argument(
        "--publish",
        action="store_true",
        help="Explicitly create a GitHub check with authorized write credentials",
    )
    check.add_argument("--out")
    summary = commands.add_parser(
        "github-summary", help="Render a bounded GitHub Actions evidence job summary"
    )
    summary.add_argument("--directory", required=True)
    for command in (review, review_verify, check):
        command.add_argument(
            "--database",
            default=os.environ.get(
                "FORGEDAN_PROTECT_DB",
                str(Path.home() / ".forgedan" / "protection" / "receipts.sqlite3"),
            ),
        )
        command.add_argument(
            "--github-cache", default=os.environ.get("FORGEDAN_PROTECT_GITHUB_CACHE")
        )
    quality = commands.add_parser(
        "quality", help="Evaluate content protection against a labeled corpus"
    )
    quality.add_argument("input")
    quality.add_argument("--out", help="Write a new JSON quality report")
    quality.add_argument(
        "--min-recall",
        type=float,
        help="Optional minimum strict sensitive-case recall (0–1)",
    )
    quality.add_argument(
        "--min-precision", type=float, help="Optional minimum decided precision (0–1)"
    )
    quality.add_argument(
        "--min-coverage", type=float, help="Optional minimum decided coverage (0–1)"
    )
    quality.add_argument(
        "--max-literal-leaks",
        type=int,
        help="Optional maximum annotated literals released",
    )
    quality_verify = commands.add_parser(
        "quality-verify", help="Re-run a frozen source corpus and compare report digest"
    )
    quality_verify.add_argument("input", help="Labeled corpus JSON")
    quality_verify.add_argument("report", help="Previously exported report")
    quality_verify.add_argument("--out", help="Write a new JSON verification report")
    quality_compare = commands.add_parser(
        "quality-compare",
        help="Compare two quality reports on the same frozen labels and evaluate release thresholds",
    )
    quality_compare.add_argument("baseline", help="Prior content quality report")
    quality_compare.add_argument("candidate", help="Candidate content quality report")
    quality_compare.add_argument(
        "--thresholds", help="Optional JSON object with release thresholds"
    )
    quality_compare.add_argument("--out", help="Write a new JSON comparison report")
    args = parser.parse_args(argv)
    try:
        if args.command == "serve":
            if not 1 <= args.port <= 65535 or not 1 <= args.threads <= 32:
                raise ValueError("Invalid port or thread count")
            return _serve(args)
        if args.command == "platform-worker":
            from ..platform2.worker import run_worker

            return run_worker(args.database, once=args.once)
        if args.command == "demo":
            result = demo_task()
        elif args.command == "memory-encrypt":
            from .memory import MemoryVault

            base = Path(args.database).expanduser().resolve()
            path = base.with_name(base.stem + "-memory.sqlite3")
            new_key = os.environ.get("FORGEDAN_PROTECT_MEMORY_NEW_KEY")
            if not new_key or not path.is_file():
                raise ValueError(
                    "An existing vault and FORGEDAN_PROTECT_MEMORY_NEW_KEY are required"
                )
            vault = MemoryVault(
                path, key=os.environ.get("FORGEDAN_PROTECT_MEMORY_KEY") or None
            )
            result = vault.encrypt_or_rotate(new_key)
        elif args.command == "evaluate":
            result = evaluate_task(_json(args.input))
        elif args.command == "study":
            result = evaluate_study(_json(args.input))
        elif args.command == "inspect":
            result = inspect_content(_json(args.input))
        elif args.command == "gate":
            result = evaluate_gate(_json(args.input))
            if args.out:
                with Path(args.out).open("x", encoding="utf-8", newline="\n") as file:
                    json.dump(
                        result, file, ensure_ascii=False, indent=2, allow_nan=False
                    )
            if args.junit:
                with Path(args.junit).open("xb") as file:
                    file.write(gate_junit(result))
        elif args.command == "source-audit":
            result = audit_source(Path(args.root), revision=args.revision)
        elif args.command == "source-verify":
            result = verify_source_audit(_json(args.input), Path(args.root))
        elif args.command == "github-inspect":
            result = inspect_github(args.repo, args.ref)
        elif args.command == "github-summary":
            print(workflow_summary(args.directory), end="")
            return 0
        elif args.command in ("github-review", "github-review-verify", "github-check"):
            db_path = Path(args.database).expanduser().resolve()
            registry = GitHubRegistry(
                db_path.with_name(db_path.stem + "-github.sqlite3")
            )
            workspace = DeveloperWorkspace(repositories=[args.repo], registry=registry)
            workflow = GitHubWorkflow(
                workspace,
                registry,
                args.github_cache or db_path.with_name(db_path.stem + "-github-cache"),
            )
            if args.command == "github-review":
                request_data = {
                    "repo": args.repo,
                    "prepare": args.prepare,
                    "retain": args.retain,
                }
                if args.pr is not None:
                    if args.base_sha or args.head_sha:
                        raise ValueError(
                            "Select either --pr or --base-sha and --head-sha"
                        )
                    request_data["pull_number"] = args.pr
                else:
                    request_data.update(base_sha=args.base_sha, head_sha=args.head_sha)
                result = workflow.review(request_data)
            else:
                imported = _json(args.input)
                report = (
                    imported.get("report", imported)
                    if isinstance(imported, dict)
                    else imported
                )
                if (
                    not isinstance(report, dict)
                    or not isinstance(report.get("repo"), str)
                    or (report["repo"].casefold() != args.repo.casefold())
                ):
                    raise ValueError(
                        "Report repository does not match the selected repository"
                    )
                replay = workflow.verify_review(report)
                if args.command == "github-review-verify":
                    result = replay
                else:
                    preview = check_preview(args.repo, report, replay)
                    # A remote write is deliberately unavailable unless the operator
                    # selected --publish and the repository identity is re-established.
                    if args.publish:
                        workflow._fresh_source_permission(args.repo)
                    result = publish_check(args.repo, preview, confirm=args.publish)
        elif args.command == "quality":
            if any(
                value is not None and not 0 <= value <= 1
                for value in (args.min_recall, args.min_precision, args.min_coverage)
            ) or (args.max_literal_leaks is not None and args.max_literal_leaks < 0):
                raise ValueError("Invalid quality thresholds")
            result = evaluate_content_quality(_json(args.input))
        elif args.command == "quality-verify":
            result = verify_content_quality(
                _json(args.input), normalize_quality_report(_json(args.report))
            )
        elif args.command == "quality-compare":
            result = compare_quality_reports(
                _json(args.baseline),
                _json(args.candidate),
                _json(args.thresholds) if args.thresholds else None,
            )
        elif args.command == "assurance-collect":
            workspace = DeveloperWorkspace(
                args.root, [args.repo] if args.repo else None
            )
            result = collect_assurance(
                workspace, args.repo or workspace.repository, args.revision
            )
        elif args.command == "assurance-verify":
            result = verify_assurance(_json(args.input), DeveloperWorkspace(args.root))
        else:
            path = Path(args.input)
            result = inspect_artifact(
                path.name,
                _read(path, 20 * 1024 * 1024),
                _json(args.policy) if args.policy else None,
            )
        # Ensure redirected output is portable across Windows and Linux.
        output = json.dumps(result, indent=2, ensure_ascii=True, allow_nan=False)
        if (
            args.command
            in (
                "source-audit",
                "source-verify",
                "github-inspect",
                "assurance-collect",
                "assurance-verify",
                "quality",
                "quality-verify",
                "quality-compare",
                "github-review",
                "github-review-verify",
                "github-check",
            )
            and args.out
        ):
            with Path(args.out).open("x", encoding="utf-8", newline="\n") as file:
                json.dump(result, file, ensure_ascii=False, indent=2, allow_nan=False)
        print(output)
        if args.command == "gate" and not result["passed"]:
            return 3
        if (
            args.command in ("source-verify", "assurance-verify")
            and result["status"] != "observed"
        ):
            scope = (
                result
                if args.command == "source-verify"
                else (result.get("source") or {})
            )
            allowed = (
                args.allow_incomplete
                and result["status"] == "unknown"
                and scope.get("matches") is True
            )
            if args.command == "assurance-verify":
                allowed = (
                    allowed
                    and result.get("integrity") == "pass"
                    and (result.get("binding") or {}).get("status") == "matched"
                )
            if not allowed:
                return 3
        if args.command == "source-audit":
            rules = {row["id"]: row for row in result["rules"]}
            missing = []
            for name in args.require_rule:
                if rules.get(name, {}).get("status") != "observed":
                    missing.append(name)
            for name in args.require_application_rule:
                if rules.get(name, {}).get("application_status") != "observed":
                    missing.append(name)
            if missing:
                print(
                    "Required source evidence missing: " + ", ".join(missing),
                    file=sys.stderr,
                )
                return 3
        if (
            args.command == "assurance-collect"
            and result["binding"]["status"] != "matched"
        ):
            return 3
        if args.command == "quality-verify" and not result["matches"]:
            return 3
        if args.command == "quality-compare" and result["status"] != "pass":
            return 3
        if args.command == "github-review-verify" and not result.get("matches"):
            return 3
        if (
            args.command == "github-review"
            and result["report"].get("status") != "observed"
        ):
            return 3
        if args.command == "quality":
            stats = result["overall"]
            limits = (
                ("strict_recall", args.min_recall),
                ("precision", args.min_precision),
                ("coverage", args.min_coverage),
            )
            if any(
                limit is not None and (stats[key] is None or stats[key] < limit)
                for key, limit in limits
            ) or (
                args.max_literal_leaks is not None
                and stats["released_literal_leaks"] > args.max_literal_leaks
            ):
                print(
                    "Quality thresholds not met. Review the exported report.",
                    file=sys.stderr,
                )
                return 3
        return 0
    except (ValueError, OSError, RecursionError) as exc:
        print(f"FORGEDAN: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
