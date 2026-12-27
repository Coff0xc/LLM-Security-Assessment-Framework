"""Explicit developer workspace and GitHub repository registration."""

from pathlib import Path
import re
import subprocess
from urllib.parse import urlsplit

from .source_audit import _git_env, _trusted_executable, _trusted_git

_REPO = re.compile(r"([A-Za-z0-9][A-Za-z0-9-]{0,38})/([A-Za-z0-9_.-]{1,100})\Z")
_SHA = re.compile(r"[0-9a-f]{40}\Z")


def normalize_repository(value):
    if not isinstance(value, str) or not _REPO.fullmatch(value):
        raise ValueError("Repository must be an explicit owner/name on github.com")
    if value.split("/", 1)[1] in (".", ".."):
        raise ValueError("Invalid GitHub repository name")
    return value


def _github_origin(value):
    if value.startswith("git@github.com:"):
        path = value[len("git@github.com:") :]
    else:
        try:
            parsed = urlsplit(value)
        except ValueError:
            return None
        if parsed.hostname != "github.com" or parsed.scheme not in ("https", "ssh"):
            return None
        if parsed.query or parsed.fragment:
            return None
        path = parsed.path.lstrip("/")
    if path.endswith(".git"):
        path = path[:-4]
    try:
        return normalize_repository(path)
    except ValueError:
        return None


class DeveloperWorkspace:
    """One operator-configured local checkout and a bounded GitHub allowlist."""

    def __init__(self, source_root=None, repositories=None, registry=None):
        self.git = None
        self.root = None
        self.repository = None
        self.registry = registry
        if source_root is not None:
            root = Path(source_root).expanduser().resolve(strict=True)
            self.git = _trusted_git(root)
            if not root.is_dir() or not self.git:
                raise ValueError(
                    "Source workspace must be an existing local Git checkout"
                )
            self.root = root
            top = self._git("rev-parse", "--show-toplevel")
            if top is None or Path(top).resolve() != root:
                raise ValueError(
                    "Configure the root of an authorized local Git checkout"
                )
            origin = self._git("remote", "get-url", "origin")
            if origin:
                self.repository = _github_origin(origin)
        values = list(repositories or [])
        if self.repository:
            values.append(self.repository)
        if len(values) > 50:
            raise ValueError("At most 50 configured GitHub repositories")
        self.repositories = {}
        for value in values:
            normalized = normalize_repository(value)
            self.repositories[normalized.casefold()] = normalized

    def _git(self, *args):
        if self.root is None or self.git is None:
            return None
        env = _git_env()
        try:
            result = subprocess.run(
                [
                    self.git,
                    "-c",
                    "core.fsmonitor=false",
                    "-c",
                    "core.hooksPath=",
                    "-c",
                    "safe.directory=" + str(self.root),
                    "-C",
                    str(self.root),
                    *args,
                ],
                cwd=str(self.root.parent),
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                check=False,
                timeout=12,
            )
        except (OSError, subprocess.TimeoutExpired):
            return None
        if result.returncode != 0 or len(result.stdout) > 2 * 1024 * 1024:
            return None
        try:
            return result.stdout.decode("utf-8").strip()
        except UnicodeError:
            return None

    def source_status(self):
        if self.root is None:
            return {
                "configured": False,
                "available": False,
                "workspace": None,
                "head": None,
                "dirty": None,
                "repository": None,
                "scope": "Configure one authorized local checkout at service startup.",
            }
        head = self._git("rev-parse", "--verify", "HEAD")
        if not head or not _SHA.fullmatch(head):
            head = None
        # Do not invoke worktree filters. The full source audit compares raw bytes
        # to the index; status can determine staged additions and new files only.
        staged = self._git(
            "diff", "--cached", "--name-only", "--no-ext-diff", "HEAD", "--"
        )
        new = self._git("ls-files", "--others", "--exclude-standard")
        dirty = True if staged or new else None
        return {
            "configured": True,
            "available": head is not None,
            "workspace": self.root.name,
            "head": head,
            "dirty": dirty,
            "repository": self.repository,
            "scope": "One configured local checkout. Source assurance inspects code evidence without executing it.",
        }

    def github_status(self):
        values = list(self.registered_repositories().values())
        return {
            "configured": bool(values),
            "available": _trusted_executable("gh", self.root) is not None,
            "mode": "gh-cli",
            "repository": self.repository or (values[0] if values else None),
            "repositories": values,
            "scope": "Read-only GitHub metadata from configured repositories. Login is established by the operator.",
        }

    def require_repo(self, value):
        canonical = normalize_repository(value)
        allowed = self.registered_repositories()
        if canonical.casefold() not in allowed:
            raise ValueError("Repository is outside the configured workspace allowlist")
        return allowed[canonical.casefold()]

    def registered_repositories(self):
        values = dict(self.repositories)
        if self.registry:
            for record in self.registry.list():
                values[record["repo"].casefold()] = record["repo"]
        return values

    def source_sync_allowed(self, repo):
        canonical = self.require_repo(repo)
        if canonical.casefold() in self.repositories:
            return True
        record = self.registry.get(canonical) if self.registry else None
        return bool(record and record["source_sync_allowed"])

    def require_source(self):
        if self.root is None:
            raise ValueError("No source workspace is configured")
        return self.root
