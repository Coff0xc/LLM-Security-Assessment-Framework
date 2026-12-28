"""Deterministic evidence inventory for an explicitly authorized local Git repo.

The audit reads local source/configuration bytes only. It never imports target
modules, builds a project, runs tests or CI, installs dependencies, or accesses
remotes. Observed rules are declarations and call-site signals, not guarantees
of deployment, runtime coverage or security correctness.
"""

from __future__ import annotations

import ast
import hashlib
import json
import os
import re
import stat
import subprocess
import threading
from collections import Counter, defaultdict
from contextlib import ExitStack
from pathlib import Path, PurePosixPath
from typing import Optional

SCHEMA_VERSION = 1
MAX_FILES = 10_000
MAX_INSPECTED_FILES = 1_200
MAX_COMMIT_FILES = 512
MAX_INDEX_BYTES = 8 * 1024 * 1024
MAX_FILE_BYTES = 2 * 1024 * 1024
MAX_TOTAL_BYTES = 96 * 1024 * 1024
MAX_RULE_EVIDENCE = 200
MAX_REPORT_BYTES = 3 * 1024 * 1024
GIT_TIMEOUT = 20
_OID = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})\Z")
_SOURCE_EXT = {
    ".py": "python",
    ".js": "javascript",
    ".mjs": "javascript",
    ".cjs": "javascript",
    ".jsx": "javascript",
    ".ts": "javascript",
    ".tsx": "javascript",
    ".mts": "javascript",
    ".cts": "javascript",
}
_MANIFESTS = {
    "pyproject.toml",
    "setup.cfg",
    "setup.py",
    "package.json",
    "pipfile",
    "requirements.txt",
    "environment.yml",
    "environment.yaml",
}
_LOCKFILES = {
    "uv.lock",
    "poetry.lock",
    "pipfile.lock",
    "package-lock.json",
    "npm-shrinkwrap.json",
    "pnpm-lock.yaml",
    "yarn.lock",
    "bun.lock",
    "requirements.lock",
    "conda-lock.yml",
}
_EXCLUDED_DIRS = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    "build",
    "dist",
    "target",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "coverage",
    "htmlcov",
    "logs",
    "reports",
    "checkpoints",
    ".tox",
    ".nox",
    ".next",
    ".cache",
}
_SENSITIVE_DIRS = {"secrets", "credentials", "private"}
_SECRET_EXT = {
    ".key",
    ".pem",
    ".pfx",
    ".p12",
    ".kdb",
    ".kdbx",
    ".keystore",
    ".sqlite",
    ".sqlite3",
    ".db",
    ".jks",
}
_SECRET_NAMES = {
    ".npmrc",
    ".pypirc",
    ".netrc",
    ".git-credentials",
    "id_rsa",
    "id_ed25519",
    "id_dsa",
    "credentials.json",
    "secrets.json",
    "secret.json",
    "credentials.yml",
    "secrets.yml",
    "secrets.yaml",
}
_ENV_TEMPLATES = {".env.example", ".env.sample", ".env.template"}
_RULES = {
    "sdk_reference": (
        "FORGEDAN SDK or local inspection API import/reference.",
        {"python", "javascript"},
    ),
    "input_preflight": (
        "Recognized content inspection call for user or external input.",
        {"python", "javascript"},
    ),
    "output_preflight": (
        "Recognized model-output inspection or guarded text exchange call.",
        {"python", "javascript"},
    ),
    "artifact_preflight": (
        "Recognized delivery artifact inspection call.",
        {"python", "javascript"},
    ),
    "profile_revision": (
        "A recognized profile or policy call supplies a revision argument.",
        {"python", "javascript"},
    ),
    "ci_gate": (
        "A local repository CI declaration references a FORGEDAN release gate command.",
        {"ci"},
    ),
    "gate_fixture": (
        "A JSON fixture declares gate cases and their expected outcomes.",
        {"fixture", "configuration"},
    ),
    "protection_tests": (
        "Test declarations reference the protection API or protection test fixtures.",
        {"python", "javascript"},
    ),
    "dependency_manifest": (
        "A supported dependency manifest is present.",
        {"manifest", "manifest_python"},
    ),
    "dependency_pin": (
        "At least one exact version declaration or dependency lockfile is observed.",
        {"manifest", "manifest_python", "lockfile"},
    ),
    "ci_action_revision": (
        "At least one GitHub Actions dependency uses a full commit revision.",
        {"ci"},
    ),
    "memory_consent": (
        "Recognized memory write call explicitly declares consent, scope and purpose fields.",
        {"python", "javascript"},
    ),
    "memory_encryption": (
        "A source or configuration declaration references the memory encryption key.",
        {"python", "javascript", "configuration", "ci"},
    ),
}
# Additional operator-facing checks are opt-in so existing immutable source
# audit receipts and their exact digests remain reproducible.
_AI_OPERATOR_RULES = {
    "task_evidence": (
        "A recognized local task evidence evaluation call.",
        {"python", "javascript"},
    ),
    "ai_client_reference": (
        "A recognized AI client package import/reference.",
        {"python", "javascript"},
    ),
}
_AI_PYTHON_PACKAGES = frozenset(
    {
        "openai",
        "anthropic",
        "google.generativeai",
        "google.genai",
        "transformers",
        "langchain",
        "langchain_openai",
    }
)
_AI_JS_PACKAGES = frozenset(
    {
        "openai",
        "@anthropic-ai/sdk",
        "@google/generative-ai",
        "@google/genai",
        "ai",
        "@langchain/openai",
        "@langchain/anthropic",
        "langchain",
    }
)


def _known_ai_package(name, packages):
    return any(
        name == package or name.startswith(package + ".") for package in packages
    )


_LIMITATIONS = [
    "Local syntactic inventory only. No code, tests, build, CI or external verification was executed.",
    "Observed evidence does not prove a call is reachable, enforced, correctly authorized or deployed.",
    "JavaScript and CI/configuration signals use bounded textual recognition rather than semantic analysis.",
    "An absent signal is limited to analyzed file types and recognized syntax.",
    "Known sensitive paths, build/output directories, binary and other out-of-scope files are excluded.",
    "Working-tree mode covers indexed and non-ignored untracked paths; ignored files are not inventoried.",
    "Working-tree byte comparison uses raw Git blob bytes and may differ because of line endings or filters.",
    "Hashes bind recorded bytes and report content, not the accuracy of user authorization or runtime claims.",
]


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical(value) -> bytes:
    return json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def _git_env() -> dict:
    # Inherited Git path/config overrides must not redirect the audit to other repositories.
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.upper().startswith("GIT_")
    }
    env.update(
        GIT_CONFIG_NOSYSTEM="1",
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_OPTIONAL_LOCKS="0",
        GIT_TERMINAL_PROMPT="0",
        GIT_NO_REPLACE_OBJECTS="1",
        GIT_NO_LAZY_FETCH="1",
        GIT_ALLOW_PROTOCOL="",
        GIT_PROTOCOL_FROM_USER="0",
    )
    return env


def _trusted_executable(name: str, root: Optional[Path] = None) -> Optional[str]:
    """Resolve an executable via absolute PATH entries outside inspected repositories."""
    cwd = Path.cwd().resolve()
    excluded = [root.resolve()] if root is not None else []
    for directory in (cwd, *cwd.parents):
        if (directory / ".git").exists():
            excluded.append(directory)
            break
    filename = name + ".exe" if os.name == "nt" else name
    for entry in os.environ.get("PATH", "").split(os.pathsep):
        directory = Path(entry.strip('"'))
        if not entry or not directory.is_absolute():
            continue
        try:
            executable = (directory / filename).resolve(strict=True)
            if (
                executable.parent == cwd
                or any(executable.is_relative_to(path) for path in excluded)
                or not executable.is_file()
                or not os.access(executable, os.X_OK)
            ):
                continue
            return str(executable)
        except (OSError, ValueError, RuntimeError):
            continue
    return None


def _trusted_git(root: Path) -> Optional[str]:
    return _trusted_executable("git", root)


def _git(root: Path, args: tuple, bound: int, *, optional=False) -> Optional[bytes]:
    """Limit stdout and wall-clock time; discard stderr to avoid publishing local paths."""
    executable = _trusted_git(root)
    if not executable:
        raise ValueError("Trusted system Git executable is unavailable")
    command = [
        executable,
        "--no-pager",
        # Git for Windows indexes packs and reads objects in deep cache paths.
        # This option is local to the subprocess, without changing user config.
        *(["-c", "core.longpaths=true"] if os.name == "nt" else []),
        "-c",
        "safe.directory=" + root.as_posix(),
        "-c",
        "core.fsmonitor=false",
        "-c",
        "protocol.allow=never",
        "-C",
        str(root),
        *args,
    ]
    try:
        process = subprocess.Popen(
            command,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            env=_git_env(),
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except OSError:
        raise ValueError("Git executable is unavailable") from None
    result = bytearray()
    overflow = []

    def drain():
        try:
            while True:
                chunk = process.stdout.read(min(65536, bound + 1 - len(result)))
                if not chunk:
                    break
                result.extend(chunk)
                if len(result) > bound:
                    overflow.append(True)
                    process.kill()
                    break
        except OSError:
            overflow.append(True)

    thread = threading.Thread(target=drain, daemon=True)
    thread.start()
    try:
        process.wait(timeout=GIT_TIMEOUT)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()
        thread.join()
        raise ValueError("Local Git read exceeded the time bound") from None
    finally:
        thread.join(timeout=2)
        if process.stdout:
            process.stdout.close()
    if overflow or thread.is_alive() or len(result) > bound:
        raise ValueError("Local Git read exceeded the output bound")
    if process.returncode != 0:
        if optional:
            return None
        raise ValueError("Local Git object or repository could not be read")
    return bytes(result)


def _repository(root) -> Path:
    try:
        path = Path(root).expanduser().resolve(strict=True)
    except (TypeError, OSError, RuntimeError):
        raise ValueError("Supply an existing local Git repository root") from None
    if not path.is_dir():
        raise ValueError("Supply an existing local Git repository root")
    result = _git(path, ("rev-parse", "--show-toplevel"), 8192)
    try:
        top = Path(result.decode("utf-8").strip()).resolve(strict=True)
    except (UnicodeError, OSError, RuntimeError):
        raise ValueError("Local repository root could not be established") from None
    if top != path:
        raise ValueError("Supply the exact Git worktree root")
    return path


def _commit(root: Path, revision: str, *, optional=False) -> Optional[str]:
    if not isinstance(revision, str) or (
        revision != "HEAD" and not _OID.fullmatch(revision)
    ):
        raise ValueError("Revision must be HEAD or a full local commit object ID")
    data = _git(
        root,
        ("rev-parse", "--verify", "--end-of-options", revision + "^{commit}"),
        128,
        optional=optional,
    )
    if data is None:
        return None
    try:
        resolved = data.decode("ascii").strip()
    except UnicodeError:
        raise ValueError("Local commit ID could not be established") from None
    if not _OID.fullmatch(resolved):
        raise ValueError("Local commit ID could not be established")
    return resolved


def _tree(root: Path, commit: str) -> dict:
    data = _git(
        root, ("ls-tree", "-r", "-l", "-z", "--full-tree", commit), MAX_INDEX_BYTES
    )
    entries = {}
    for record in filter(None, data.split(b"\0")):
        try:
            descriptor, path = record.split(b"\t", 1)
            mode, kind, oid, size = descriptor.decode("ascii").split()
        except (ValueError, UnicodeError):
            raise ValueError("Unexpected Git tree inventory") from None
        if (
            path in entries
            or not _OID.fullmatch(oid)
            or (size != "-" and not size.isdigit())
        ):
            raise ValueError("Unexpected Git tree inventory")
        entries[path] = {
            "mode": mode,
            "kind": kind,
            "oid": oid,
            "size": int(size) if size != "-" else None,
        }
        if len(entries) > MAX_FILES:
            raise ValueError("Local Git inventory exceeds the supported file count")
    return entries


def _index(root: Path) -> dict:
    data = _git(root, ("ls-files", "--stage", "-z"), MAX_INDEX_BYTES)
    entries = {}
    for record in filter(None, data.split(b"\0")):
        try:
            descriptor, path = record.split(b"\t", 1)
            mode, oid, stage = descriptor.decode("ascii").split()
        except (ValueError, UnicodeError):
            raise ValueError("Unexpected Git index inventory") from None
        if not _OID.fullmatch(oid) or stage not in ("0", "1", "2", "3"):
            raise ValueError("Unexpected Git index inventory")
        if stage != "0" or path in entries:
            entries[path] = {"mode": "conflict", "oid": None}
        else:
            entries[path] = {"mode": mode, "oid": oid}
        if len(entries) > MAX_FILES:
            raise ValueError("Local Git inventory exceeds the supported file count")
    return entries


def _untracked(root: Path) -> set:
    data = _git(
        root, ("ls-files", "--others", "--exclude-standard", "-z"), MAX_INDEX_BYTES
    )
    return set(filter(None, data.split(b"\0")))


def _path(raw: bytes) -> Optional[str]:
    try:
        name = raw.decode("utf-8")
    except UnicodeError:
        return None
    parts = name.split("/")
    devices = {
        "con",
        "prn",
        "aux",
        "nul",
        *(f"com{x}" for x in range(1, 10)),
        *(f"lpt{x}" for x in range(1, 10)),
    }
    if (
        not name
        or len(name) > 1024
        or "\\" in name
        or ":" in name
        or any(x in ("", ".", "..") or x.rstrip(" .").lower() == ".git" for x in parts)
        or any(
            x != x.rstrip(" .") or x.split(".", 1)[0].lower() in devices for x in parts
        )
        or any(ord(x) < 32 or ord(x) == 127 for x in name)
        or PurePosixPath(name).is_absolute()
    ):
        return None
    return name


def _classify(path: str) -> tuple:
    # Only existing repository paths are classified, never arbitrary search paths.
    parts = [x.lower() for x in path.split("/")]
    base = parts[-1]
    suffix = PurePosixPath(base).suffix
    if (
        set(parts[:-1]) & _SENSITIVE_DIRS
        or suffix in _SECRET_EXT
        or base in _SECRET_NAMES
        or base.startswith(".env")
        and base not in _ENV_TEMPLATES
    ):
        return None, "sensitive_path_excluded"
    if set(parts[:-1]) & _EXCLUDED_DIRS or any(
        x.startswith(".tmp-") for x in parts[:-1]
    ):
        return None, "excluded_directory"
    if (
        len(parts) > 2
        and parts[:2] == [".github", "workflows"]
        and suffix in (".yaml", ".yml")
    ):
        return "ci", None
    if base in _LOCKFILES:
        return "lockfile", None
    if base == "setup.py":
        return "manifest_python", None
    if (
        base in _MANIFESTS
        or (base.startswith("requirements") and suffix in (".txt", ".in"))
        or ("requirements" in parts[:-1] and suffix in (".txt", ".in"))
    ):
        return "manifest", None
    if suffix in _SOURCE_EXT:
        return _SOURCE_EXT[suffix], None
    if suffix in (".json", ".jsonl") and (
        set(parts[:-1]) & {"tests", "test", "fixtures", "examples", "eval", "evals"}
        or "gate" in base
    ):
        return "fixture", None
    if (
        suffix
        in {
            ".json",
            ".yaml",
            ".yml",
            ".toml",
            ".ini",
            ".cfg",
            ".sh",
            ".ps1",
            ".bat",
            ".cmd",
        }
        or base.startswith("dockerfile")
        or base in {"makefile", "justfile", *_ENV_TEMPLATES}
    ):
        return "configuration", None
    return None, "unsupported_or_non_source"


def _display_path(raw: bytes, name: Optional[str], reason=None) -> str:
    # Do not disclose invalid or sensitive filenames as part of the report.
    if (
        name is None
        or reason == "sensitive_path_excluded"
        or re.search(
            r"(?:sk-|ghp_|github_pat_|hf_)[A-Za-z0-9_-]{12,}|[^/@\s]+@[^/@\s]+\.[A-Za-z]{2,}",
            name,
        )
    ):
        return "<opaque-path:" + _sha(raw) + ">"
    return name


def _is_reparse(info) -> bool:
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0)
        & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    )


def _open_relative(root: Path, name: str, stack: ExitStack):
    """Pin each directory without following links on platforms supporting openat."""
    if (
        os.open in getattr(os, "supports_dir_fd", ())
        and hasattr(os, "O_NOFOLLOW")
        and hasattr(os, "O_DIRECTORY")
    ):
        flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_DIRECTORY
        parent = os.open(root, flags)
        stack.callback(os.close, parent)
        parts = name.split("/")
        for part in parts[:-1]:
            parent = os.open(part, flags, dir_fd=parent)
            stack.callback(os.close, parent)
        return os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW, dir_fd=parent)
    # On Windows, reparse/containment and file identity are checked before and
    # after opening. The supplied repository is expected to be operator-controlled.
    return os.open(
        root / name,
        os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0),
    )


def _read_worktree(root: Path, name: str, bound: int) -> tuple:
    path = root
    try:
        for part in name.split("/"):
            path = path / part
            if _is_reparse(path.lstat()):
                return None, "symlink_or_reparse_point"
        # Also check physical containment in case the platform uses other path aliases.
        if not path.resolve(strict=True).is_relative_to(root):
            return None, "outside_repository"
        before = path.lstat()
        if not stat.S_ISREG(before.st_mode):
            return None, "not_regular_file"
        if before.st_size > bound:
            return None, "file_or_total_byte_limit"
        with ExitStack() as stack:
            descriptor = _open_relative(root, name, stack)
            stream = stack.enter_context(os.fdopen(descriptor, "rb"))
            opened = os.fstat(stream.fileno())
            if (opened.st_dev, opened.st_ino) != (before.st_dev, before.st_ino):
                return None, "file_changed_during_read"
            if not path.resolve(strict=True).is_relative_to(root):
                return None, "outside_repository"
            data = stream.read(bound + 1)
            after = os.fstat(stream.fileno())
        current = path.lstat()
        if (
            _is_reparse(current)
            or (current.st_dev, current.st_ino) != (before.st_dev, before.st_ino)
            or (after.st_size, after.st_mtime_ns)
            != (before.st_size, before.st_mtime_ns)
            or len(data) != before.st_size
            or not path.resolve(strict=True).is_relative_to(root)
        ):
            return None, "file_changed_during_read"
        if len(data) > bound:
            return None, "file_or_total_byte_limit"
        return data, None
    except (OSError, ValueError, RuntimeError):
        return None, "file_unavailable"


def _blob_id(data: bytes, oid: str) -> str:
    value = b"blob " + str(len(data)).encode("ascii") + b"\0" + data
    return (
        hashlib.sha1(value, usedforsecurity=False)
        if len(oid) == 40
        else hashlib.sha256(value)
    ).hexdigest()


def _read_commit(root: Path, item: dict, bound: int) -> tuple:
    if item["kind"] != "blob" or item["mode"] not in ("100644", "100755"):
        return None, "non_regular_git_object"
    if item["size"] is None or item["size"] > bound:
        return None, "file_or_total_byte_limit"
    # A timeout or overbound Git read aborts the audit rather than accumulating
    # repeated per-blob timeouts. An ordinary missing object remains unknown.
    data = _git(root, ("cat-file", "blob", item["oid"]), bound, optional=True)
    if (
        data is None
        or len(data) != item["size"]
        or _blob_id(data, item["oid"]) != item["oid"]
    ):
        return None, "git_blob_unavailable"
    return data, None


def _line(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def _name(node) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        parent = _name(node.value)
        return parent + "." + node.attr if parent else ""
    return ""


def _literal(node):
    return node.value if isinstance(node, ast.Constant) else None


def _call_fields(node: ast.Call) -> dict:
    fields = {keyword.arg: keyword.value for keyword in node.keywords if keyword.arg}
    for arg in node.args:
        if isinstance(arg, ast.Dict):
            fields.update(
                {
                    _literal(key): value
                    for key, value in zip(arg.keys, arg.values)
                    if isinstance(_literal(key), str)
                }
            )
    return fields


def _python_signals(text: str, path: str, *, ai_controls=False) -> list:
    tree = ast.parse(text, filename="<local-source>")
    nodes = list(ast.walk(tree))
    found = []
    scopes = {}
    enclosing = {tree: None}
    pending = [(tree, tree)]
    while pending:
        node, scope = pending.pop()
        if isinstance(
            node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)
        ):
            enclosing[node] = scope
            scope = node
        scopes[node] = scope
        pending.extend((child, scope) for child in ast.iter_child_nodes(node))
    aliases = defaultdict(dict)

    def lookup(bindings, scope, key):
        while scope is not None:
            if key in bindings[scope]:
                return bindings[scope][key]
            scope = enclosing[scope]
        return None

    for node in nodes:
        imported = []
        scope = scopes[node]
        if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            if node.module == "forgedan.protection" or node.module.startswith(
                "forgedan.protection."
            ):
                for alias in node.names:
                    aliases[scope][alias.asname or alias.name] = (
                        node.module + "." + alias.name
                    )
                    imported.append(alias.name)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "forgedan.protection" or alias.name.startswith(
                    "forgedan.protection."
                ):
                    aliases[scope][alias.asname or "forgedan"] = (
                        alias.name if alias.asname else "forgedan"
                    )
                    imported.append(alias.name)
        if imported:
            found.append(("sdk_reference", node.lineno, "python_protection_import"))
        if ai_controls:
            names = []
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                names = [node.module]
                names.extend(node.module + "." + alias.name for alias in node.names)
            if any(_known_ai_package(name, _AI_PYTHON_PACKAGES) for name in names):
                found.append(("ai_client_reference", node.lineno, "ai_sdk_import"))

    def resolve(node):
        name = _name(node)
        head, dot, tail = name.partition(".")
        value = lookup(aliases, scopes[node], head) or ""
        return value + (dot + tail if tail else "")

    clients = defaultdict(dict)
    for node in nodes:
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            resolved = (
                resolve(node.value.func) if isinstance(node.value, ast.Call) else ""
            )
            kind = (
                resolved.rsplit(".", 1)[-1]
                if resolved.startswith("forgedan.protection.")
                and (resolved.endswith((".ProtectionClient", ".GuardedTextExchange")))
                else None
            )
            if ai_controls and isinstance(node.value, ast.Call):
                factory_client, _, method = _name(node.value.func).partition(".")
                if (
                    method == "guarded_text_exchange"
                    and lookup(clients, scopes[node], factory_client)
                    == "ProtectionClient"
                ):
                    kind = "GuardedTextExchange"
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for target in targets:
                if isinstance(target, ast.Name):
                    scope = scopes[node]
                    previous = clients[scope].get(target.id, kind)
                    clients[scope][target.id] = kind if previous == kind else None
        elif isinstance(node, ast.arg):
            # A function argument may shadow an outer client name.
            clients[scopes[node]][node.arg] = None
    for node in nodes:
        if isinstance(node, ast.Call):
            raw = _name(node.func)
            head, _, method = raw.partition(".")
            recognized = lookup(clients, scopes[node], head)
            resolved = resolve(node.func)
            local_api = resolved.startswith("forgedan.protection.")
            fields = _call_fields(node)
            if (
                recognized == "ProtectionClient"
                and method in ("inspect", "inspect_profile")
            ) or (local_api and resolved.endswith(".inspect_content")):
                source = _literal(fields.get("source"))
                if source in ("model",):
                    found.append(
                        ("output_preflight", node.lineno, "declared_model_source")
                    )
                elif (
                    source in ("user", "external", "tool", "document")
                    or "source" not in fields
                ):
                    found.append(
                        (
                            "input_preflight",
                            node.lineno,
                            "recognized_input_inspection_call",
                        )
                    )
            if ai_controls and (
                (recognized == "ProtectionClient" and method == "evaluate")
                or (local_api and resolved.endswith(".evaluate_task"))
            ):
                found.append(
                    ("task_evidence", node.lineno, "task_evidence_evaluation_call")
                )
            if recognized == "GuardedTextExchange" and (
                method == "run" or (ai_controls and method == "run_stream")
            ):
                found.extend(
                    (rule, node.lineno, "guarded_exchange_call")
                    for rule in ("input_preflight", "output_preflight")
                )
            if (recognized == "ProtectionClient" and method == "inspect_artifact") or (
                local_api and resolved.endswith(".inspect_artifact")
            ):
                found.append(
                    ("artifact_preflight", node.lineno, "artifact_inspection_call")
                )
            if recognized == "ProtectionClient" and method in (
                "inspect_profile",
                "update_profile",
                "delete_profile",
                "gate",
                "set_policy",
            ):
                explicit = any(
                    name in fields and _literal(fields[name]) is not None
                    for name in (
                        "revision",
                        "expected_revision",
                        "expected_profile_revision",
                    )
                )
                dynamic = any(
                    name in fields and not isinstance(fields[name], ast.Constant)
                    for name in (
                        "revision",
                        "expected_revision",
                        "expected_profile_revision",
                    )
                )
                positional = (
                    method in ("update_profile", "delete_profile")
                    and len(node.args) >= 2
                    and (
                        not isinstance(node.args[1], ast.Constant)
                        or _literal(node.args[1]) is not None
                    )
                )
                if explicit or dynamic or positional:
                    found.append(("profile_revision", node.lineno, "revision_argument"))
            if recognized == "ProtectionClient" and method in (
                "remember",
                "update_memory",
            ):
                if {"consent", "scope", "purpose"} <= set(fields) and _literal(
                    fields["consent"]
                ) is True:
                    found.append(
                        ("memory_consent", node.lineno, "explicit_consent_fields")
                    )
            if (
                raw in ("os.getenv", "os.environ.get")
                and node.args
                and (_literal(node.args[0]) == "FORGEDAN_PROTECT_MEMORY_KEY")
            ):
                found.append(
                    (
                        "memory_encryption",
                        node.lineno,
                        "local_environment_key_reference",
                    )
                )
        if (
            isinstance(node, ast.Subscript)
            and _name(node.value) == "os.environ"
            and (_literal(node.slice) == "FORGEDAN_PROTECT_MEMORY_KEY")
        ):
            found.append(
                ("memory_encryption", node.lineno, "local_environment_key_reference")
            )
    if any("sdk_reference" == rule for rule, _, _ in found) and _test_path(path):
        for node in nodes:
            if isinstance(
                node, (ast.FunctionDef, ast.AsyncFunctionDef)
            ) and node.name.startswith("test_"):
                found.append(
                    (
                        "protection_tests",
                        node.lineno,
                        "test_declaration_with_protection_import",
                    )
                )
    return found


def _test_path(path: str) -> bool:
    parts = path.lower().split("/")
    return bool(set(parts[:-1]) & {"test", "tests", "__tests__"}) or (
        parts[-1].startswith("test_") or ".test." in parts[-1] or ".spec." in parts[-1]
    )


def _context(path: str, category: str) -> str:
    parts = path.lower().split("/")
    if category == "ci":
        return "ci"
    if _test_path(path):
        return "test"
    if set(parts[:-1]) & {"examples", "example", "demo", "demos"}:
        return "example"
    if set(parts[:-1]) & {"research", "eval", "evals", "benchmark", "benchmarks"}:
        return "research"
    if set(parts[:-1]) & {"docs", "documentation"}:
        return "documentation"
    if category == "fixture":
        return "fixture"
    if category in ("manifest", "manifest_python", "lockfile"):
        return "dependency"
    if category == "configuration":
        return "configuration"
    if parts[:1] == ["sdk"] or parts[:2] == ["forgedan", "protection"]:
        return "library"
    return "application_source"


def _javascript_signals(text: str, path: str, *, ai_controls=False) -> list:
    # Restrict to conventional static imports and assignments. Text matches
    # are review hints; comments are suppressed without attempting JS execution.
    clean = re.sub(
        r"/\*[\s\S]*?\*/", lambda m: "\n" * m.group(0).count("\n") or " ", text
    )
    clean = re.sub(r"(?m)^[ \t]*//[^\n]*", "", clean)
    imports = list(
        re.finditer(
            r'(?m)^[ \t]*import\s+[^;]{0,350}?\sfrom\s*["\']@forgedan/protection["\']',
            clean,
        )
    )
    found = [
        ("sdk_reference", _line(clean, m.start()), "static_typescript_sdk_import")
        for m in imports
    ]
    if ai_controls:
        references = re.finditer(
            r'(?m)^[ \t]*import\s+[^;]{0,350}?\sfrom\s*["\']([^"\']+)["\']',
            clean,
        )
        for match in references:
            if match.group(1) in _AI_JS_PACKAGES:
                found.append(
                    (
                        "ai_client_reference",
                        _line(clean, match.start()),
                        "ai_sdk_import_text",
                    )
                )
    if imports:
        clients = set(
            re.findall(
                r"\b(?:const|let|var)\s+(\w+)\s*=\s*new\s+ProtectionClient\s*\(", clean
            )
        )
        for client in sorted(clients):
            calls = re.finditer(
                r"\b"
                + re.escape(client)
                + r"\.(inspect|inspectArtifact|checkProfile|updateProfile|deleteProfile|setPolicy|gate|remember"
                + ("|evaluate" if ai_controls else "")
                + r")\s*\(",
                clean,
            )
            for match in calls:
                method = match.group(1)
                tail = _javascript_arguments(clean, match.end())
                line = _line(clean, match.start())
                if ai_controls and method == "evaluate":
                    found.append(
                        ("task_evidence", line, "task_evidence_evaluation_call_text")
                    )
                if method in ("inspect", "checkProfile"):
                    if re.search(r'\bsource\s*:\s*["\']model["\']', tail):
                        found.append(
                            ("output_preflight", line, "declared_model_source_text")
                        )
                    elif re.search(
                        r'\bsource\s*:\s*["\'](?:user|external|document|tool)["\']',
                        tail,
                    ):
                        found.append(
                            ("input_preflight", line, "declared_input_source_text")
                        )
                elif method == "inspectArtifact":
                    found.append(
                        ("artifact_preflight", line, "artifact_inspection_call_text")
                    )
                if method in (
                    "checkProfile",
                    "updateProfile",
                    "deleteProfile",
                    "setPolicy",
                    "gate",
                ) and (
                    re.search(
                        r"\b(?:expectedRevision|expected_revision|expectedProfileRevision|revision)\b",
                        tail,
                    )
                ):
                    found.append(("profile_revision", line, "revision_argument_text"))
                elif (
                    method == "remember"
                    and re.search(r"\bconsent\s*:\s*true\b", tail)
                    and all(
                        re.search(r"\b" + field + r"\s*:", tail)
                        for field in ("scope", "purpose")
                    )
                ):
                    found.append(
                        ("memory_consent", line, "explicit_consent_fields_text")
                    )
        if ai_controls:
            for client in sorted(clients):
                guards = re.findall(
                    r"\b(?:const|let|var)\s+(\w+)\s*=\s*"
                    + re.escape(client)
                    + r"\.guardedTextExchange\s*\(",
                    clean,
                )
                for guard in guards:
                    for match in re.finditer(
                        r"\b" + re.escape(guard) + r"\.(?:run|runStream)\s*\(", clean
                    ):
                        found.extend(
                            (
                                rule,
                                _line(clean, match.start()),
                                "guarded_exchange_call_text",
                            )
                            for rule in ("input_preflight", "output_preflight")
                        )
        if _test_path(path):
            for match in re.finditer(r"(?m)\b(?:test|it)\s*\(", clean):
                found.append(
                    (
                        "protection_tests",
                        _line(clean, match.start()),
                        "test_declaration_with_sdk_import",
                    )
                )
    for match in re.finditer(r"\bprocess\.env\.FORGEDAN_PROTECT_MEMORY_KEY\b", clean):
        found.append(
            (
                "memory_encryption",
                _line(clean, match.start()),
                "local_environment_key_reference_text",
            )
        )
    return found


def _javascript_arguments(text: str, start: int) -> str:
    depth = 1
    quote = None
    escaped = False
    for index in range(start, min(len(text), start + 8192)):
        character = text[index]
        if quote:
            if escaped:
                escaped = False
            elif character == "\\":
                escaped = True
            elif character == quote:
                quote = None
        elif character in ("'", '"', "`"):
            quote = character
        elif character == "(":
            depth += 1
        elif character == ")":
            depth -= 1
            if depth == 0:
                return text[start:index]
    raise ValueError("JavaScript argument extent is not established")


def _ci_commands(text: str):
    block_indent = None
    for number, row in enumerate(text.splitlines(), 1):
        stripped = row.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(row) - len(row.lstrip(" "))
        if block_indent is not None and indent > block_indent:
            yield number, stripped
            continue
        block_indent = None
        match = re.match(r"^[ \t]*(?:-\s+)?run:\s*(.+)$", row)
        if not match:
            continue
        value = match.group(1).strip()
        if re.fullmatch(r"[|>][+-]?[0-9]?", value):
            block_indent = row.index("run:")
        else:
            yield number, value.strip("'\"")


def _json_object(text: str):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate")
            result[key] = value
        return result

    return json.loads(
        text,
        object_pairs_hook=unique,
        parse_constant=lambda value: (_ for _ in ()).throw(ValueError()),
    )


def _config_signals(text: str, path: str, category: str) -> list:
    found = []
    base = path.lower().rsplit("/", 1)[-1]
    if category in ("manifest", "manifest_python"):
        found.append(("dependency_manifest", 1, "manifest_file"))
    if category == "lockfile":
        found.append(("dependency_pin", 1, "lockfile_present"))
    if base == "package.json":
        value = _json_object(text)
        if not isinstance(value, dict):
            raise ValueError("invalid package manifest")
        for section in (
            "dependencies",
            "devDependencies",
            "optionalDependencies",
            "peerDependencies",
        ):
            dependencies = value.get(section, {})
            if not isinstance(dependencies, dict):
                raise ValueError("invalid package manifest")
            for name, version in sorted(dependencies.items()):
                if isinstance(version, str) and re.fullmatch(
                    r"v?\d+\.\d+\.\d+(?:[-+][\w.\-]+)?", version
                ):
                    match = re.search(re.escape(json.dumps(name)), text)
                    found.append(
                        (
                            "dependency_pin",
                            _line(text, match.start()) if match else 1,
                            "exact_package_version",
                        )
                    )
    elif category == "manifest":
        for match in re.finditer(
            r"(?m)^\s*[\"']?[A-Za-z0-9_.-]+(?:\[[\w,.-]+\])?\s*==\s*[0-9][A-Za-z0-9_.+-]*(?=\s*[,\"';#]|\s*$)",
            text,
        ):
            if "*" not in match.group(0):
                found.append(
                    (
                        "dependency_pin",
                        _line(text, match.start()),
                        "exact_requirement_version",
                    )
                )
    if category == "ci":
        for number, command in _ci_commands(text):
            if re.match(
                r"(?:forgedan-protect\s+gate\b|python(?:3)?\s+-m\s+forgedan\.protection\s+gate\b)",
                command,
            ):
                found.append(("ci_gate", number, "declared_local_gate_command"))
        for line, row in enumerate(text.splitlines(), 1):
            stripped = row.strip()
            if not stripped or stripped.startswith("#"):
                continue
            if re.search(
                r"^[-\s]*uses:\s*['\"]?[A-Za-z0-9_.-]+/[A-Za-z0-9_./-]+@[0-9a-fA-F]{40}(?![0-9a-fA-F])",
                stripped,
            ):
                found.append(
                    ("ci_action_revision", line, "full_action_commit_reference")
                )
    if category in ("configuration", "ci"):
        for line, row in enumerate(text.splitlines(), 1):
            if not row.lstrip().startswith("#") and re.search(
                r"(?:^|\s|\{|,)[\"']?FORGEDAN_PROTECT_MEMORY_KEY[\"']?\s*[:=]", row
            ):
                found.append(
                    ("memory_encryption", line, "encryption_configuration_declaration")
                )
    if (
        base.endswith(".json")
        and category in ("fixture", "configuration")
        and (category == "fixture" or re.search(r'"cases"\s*:', text))
    ):
        value = _json_object(text)
        cases = value.get("cases") if isinstance(value, dict) else None
        if (
            isinstance(cases, list)
            and cases
            and all(
                isinstance(case, dict)
                and {"id", "kind", "input", "expected"} <= set(case)
                for case in cases
            )
        ):
            match = re.search(r'"cases"\s*:', text)
            found.append(
                (
                    "gate_fixture",
                    _line(text, match.start()) if match else 1,
                    "labeled_gate_fixture",
                )
            )
    return found


def _signals(data: bytes, name: str, category: str, *, ai_controls=False) -> tuple:
    try:
        text = data.decode("utf-8-sig")
        if "\0" in text:
            raise ValueError("unsupported text")
        if category in ("python", "manifest_python"):
            found = _python_signals(text, name, ai_controls=ai_controls)
            if category == "manifest_python":
                found.extend(_config_signals(text, name, category))
        elif category == "javascript":
            found = _javascript_signals(text, name, ai_controls=ai_controls)
        else:
            found = _config_signals(text, name, category)
    except (
        UnicodeError,
        SyntaxError,
        ValueError,
        TypeError,
        RecursionError,
        MemoryError,
    ):
        return [], "text_or_syntax_unavailable"
    return sorted(set(found)), None


def audit_source(root, revision: Optional[str] = None, *, ai_controls=False) -> dict:
    """Audit an authorized local repository; revision=None includes worktree changes."""
    repo = _repository(root)
    mode = "working_tree" if revision is None else "commit"
    base = (
        _commit(repo, "HEAD", optional=True)
        if revision is None
        else _commit(repo, revision)
    )
    if mode == "commit":
        indexed = _tree(repo, base)
        untracked = set()
        head = indexed
    else:
        indexed = _index(repo)
        untracked = _untracked(repo) - set(indexed)
        head = _tree(repo, base) if base else None
    paths = sorted(set(indexed) | untracked)
    if len(paths) > MAX_FILES:
        raise ValueError("Local Git inventory exceeds the supported file count")
    entries, evidence = [], defaultdict(list)
    incomplete = set()
    used_bytes = 0
    attempted_files = 0
    inspection_limit = MAX_COMMIT_FILES if mode == "commit" else MAX_INSPECTED_FILES
    exact_changes = False
    exact_unknown = False
    for raw in paths:
        item = indexed.get(raw)
        name = _path(raw)
        category, reason = _classify(name) if name else (None, "unsupported_path")
        if item is not None and item["mode"] == "160000":
            category, reason = None, "submodule_not_traversed"
        origin = (
            "commit"
            if mode == "commit"
            else "tracked" if item is not None else "untracked"
        )
        entry = {
            "path": _display_path(raw, name, reason),
            "origin": origin,
            "category": category,
            "context": _context(name, category) if name and category else None,
            "status": "observed",
            "size_bytes": None,
            "sha256": None,
        }
        if category is None:
            entry.update(
                status="unknown" if name is None else "excluded", reason=reason
            )
            if name is None:
                incomplete.update(
                    {
                        "python",
                        "javascript",
                        "manifest",
                        "manifest_python",
                        "lockfile",
                        "ci",
                        "configuration",
                        "fixture",
                    }
                )
        else:
            bound = min(MAX_FILE_BYTES, MAX_TOTAL_BYTES - used_bytes)
            if item is not None:
                entry["git_mode"] = item["mode"]
                entry["git_object_id"] = item["oid"]
            if attempted_files >= inspection_limit:
                data, reason = None, "inspection_file_count_limit"
            elif item is not None and item["mode"] not in ("100644", "100755"):
                data, reason = None, "non_regular_or_conflicted_git_entry"
            elif mode == "commit":
                attempted_files += 1
                data, reason = _read_commit(repo, item, bound)
            else:
                attempted_files += 1
                data, reason = _read_worktree(repo, name, bound)
            if data is None:
                entry.update(status="unknown", reason=reason)
                incomplete.add(category)
                if origin == "tracked":
                    exact_unknown = True
            else:
                used_bytes += len(data)
                fingerprint = _sha(data)
                entry.update(size_bytes=len(data), sha256=fingerprint)
                if origin == "tracked":
                    differs = _blob_id(data, item["oid"]) != item["oid"]
                    entry["index_bytes_match"] = not differs
                    exact_changes = exact_changes or differs
                signals, failure = _signals(
                    data, name, category, ai_controls=ai_controls
                )
                if failure:
                    entry.update(status="unknown", reason=failure)
                    incomplete.add(category)
                for rule, line, observation in signals:
                    evidence[rule].append(
                        {
                            "path": entry["path"],
                            "line": line,
                            "sha256": fingerprint,
                            "observation": observation,
                            "context": entry["context"],
                        }
                    )
        entries.append(entry)
    counts = dict(Counter(entry["status"] for entry in entries))
    index_head = "not_applicable"
    if mode == "working_tree":
        if head is None or any(item["oid"] is None for item in indexed.values()):
            index_head = "unknown"
        else:
            index_pairs = {p: (v["mode"], v["oid"]) for p, v in indexed.items()}
            head_pairs = {p: (v["mode"], v["oid"]) for p, v in head.items()}
            index_head = "equal" if index_pairs == head_pairs else "different"
    complete = not incomplete
    inventory = {
        "entries": entries,
        "complete": complete,
        "counts": counts,
        "inspected_bytes": used_bytes,
        "scope": "bounded supported source and configuration paths",
        "limits": {
            "max_inventory_paths": MAX_FILES,
            "max_inspected_files": inspection_limit,
            "max_file_bytes": MAX_FILE_BYTES,
            "max_total_bytes": MAX_TOTAL_BYTES,
            "max_report_bytes": MAX_REPORT_BYTES,
        },
        "working_tree_vs_index": (
            "not_applicable"
            if mode == "commit"
            else (
                "different"
                if exact_changes
                else "unknown" if exact_unknown else "equal"
            )
        ),
        "index_vs_head": index_head,
        "untracked_source_count": sum(
            e["origin"] == "untracked" and e["category"] is not None for e in entries
        ),
    }
    rules = []
    selected_rules = {**_RULES, **_AI_OPERATOR_RULES} if ai_controls else _RULES
    for rule, (summary, categories) in selected_rules.items():
        values = sorted(
            evidence[rule], key=lambda e: (e["path"], e["line"], e["observation"])
        )
        coverage_complete = not bool(categories & incomplete)
        status = (
            "observed" if values else "not_present" if coverage_complete else "unknown"
        )
        contexts = dict(Counter(e["context"] for e in values))
        application_status = None
        if rule in (
            "sdk_reference",
            "input_preflight",
            "output_preflight",
            "artifact_preflight",
            "profile_revision",
            "memory_consent",
            "task_evidence",
            "ai_client_reference",
        ):
            application_status = (
                "observed"
                if contexts.get("application_source")
                else "not_present" if coverage_complete else "unknown"
            )
        rules.append(
            {
                "id": rule,
                "status": status,
                "summary": summary,
                "coverage_complete": coverage_complete,
                "evidence_count": len(values),
                "evidence": values[:MAX_RULE_EVIDENCE],
                "evidence_truncated": len(values) > MAX_RULE_EVIDENCE,
                "contexts": contexts,
                "application_status": application_status,
            }
        )
    report = {
        "schema_version": SCHEMA_VERSION,
        "mode": mode,
        "base_commit": base,
        "revision": base if mode == "commit" else None,
        "inventory": inventory,
        "rules": rules,
        "manifest_sha256": _sha(_canonical(inventory)),
        "limitations": list(_LIMITATIONS),
    }
    report["report_sha256"] = _sha(_canonical(report))
    if (
        len(
            json.dumps(report, ensure_ascii=True, separators=(",", ":")).encode("ascii")
        )
        > MAX_REPORT_BYTES
    ):
        raise ValueError("Source audit report exceeds the supported output size")
    return report


def verify_source_audit(report: dict, root) -> dict:
    """Re-run the same audit scope and compare report and manifest digests."""
    if not isinstance(report, dict) or report.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("Unsupported source audit report")
    mode = report.get("mode")
    revision = report.get("revision")
    if (
        mode not in ("working_tree", "commit")
        or (mode == "working_tree" and revision is not None)
        or (
            mode == "commit"
            and (not isinstance(revision, str) or not _OID.fullmatch(revision))
        )
    ):
        raise ValueError("Invalid source audit mode or revision")
    try:
        expected_report = report["report_sha256"]
        expected_manifest = report["manifest_sha256"]
        old_entries = report["inventory"]["entries"]
        bounded = _canonical(report)
        if (
            len(bounded) > MAX_REPORT_BYTES
            or not isinstance(old_entries, list)
            or len(old_entries) > MAX_FILES
        ):
            raise ValueError()
        if not all(
            isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value)
            for value in (expected_report, expected_manifest)
        ):
            raise ValueError()
        signed = dict(report)
        signed.pop("report_sha256")
        intact = (
            _sha(_canonical(signed)) == expected_report
            and _sha(_canonical(report["inventory"])) == expected_manifest
        )
        before = {item["path"]: item for item in old_entries}
        if len(before) != len(old_entries):
            raise ValueError()
        for path in before:
            if not isinstance(path, str) or len(path) > 1024:
                raise ValueError()
            if re.fullmatch(r"<opaque-path:[0-9a-f]{64}>", path):
                continue
            raw = path.encode("utf-8")
            valid = _path(raw)
            _, reason = _classify(valid) if valid else (None, "unsupported_path")
            if valid is None or _display_path(raw, valid, reason) != path:
                raise ValueError()
    except (
        KeyError,
        TypeError,
        AttributeError,
        ValueError,
        UnicodeError,
        RecursionError,
    ):
        raise ValueError("Invalid source audit report structure") from None
    actual = audit_source(root, revision)
    after = {item["path"]: item for item in actual["inventory"]["entries"]}
    changes = sorted(
        path for path in set(before) | set(after) if before.get(path) != after.get(path)
    )
    manifest_matches = intact and expected_manifest == actual["manifest_sha256"]
    report_matches = intact and expected_report == actual["report_sha256"]
    matches = manifest_matches and report_matches
    return {
        "status": (
            "observed"
            if matches and actual["inventory"]["complete"]
            else "unknown" if matches else "mismatch"
        ),
        "matches": matches,
        "manifest_matches": manifest_matches,
        "report_matches": report_matches,
        "expected_manifest_sha256": expected_manifest,
        "actual_manifest_sha256": actual["manifest_sha256"],
        "expected_report_sha256": expected_report,
        "actual_report_sha256": actual["report_sha256"],
        "changed_paths": changes,
        "scope_complete": actual["inventory"]["complete"],
    }
