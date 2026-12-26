"""Thin, fail-loud wrappers around the git commands the factory needs."""

import subprocess
from pathlib import Path


class GitError(Exception):
    """A git command failed."""


def run(root: Path, *args: str) -> str:
    """Run git in root and return stdout; raise GitError on failure."""
    result = subprocess.run(
        ["git", *args],
        cwd=root,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if result.returncode != 0:
        raise GitError(f"git {' '.join(args)}: {result.stderr.strip()}")
    return result.stdout


def head(root: Path) -> str:
    """The current commit."""
    return run(root, "rev-parse", "HEAD").strip()


def branch(root: Path) -> str:
    """The branch checked out now, or '' when there is none."""
    return run(root, "branch", "--show-current").strip()


def is_clean(root: Path) -> bool:
    """True when there are no uncommitted or untracked changes."""
    return run(root, "status", "--porcelain").strip() == ""


def changed_files(root: Path, base: str, statuses: str = "ACDMR") -> list[str]:
    """Files changed between base and HEAD, filtered by git status letters."""
    out = run(root, "diff", "--name-only", f"--diff-filter={statuses}", base, "HEAD")
    return [line for line in out.splitlines() if line]


def diff(root: Path, base: str) -> str:
    """Unified diff from base to HEAD without context lines."""
    return run(root, "diff", "--unified=0", base, "HEAD")


def exclude(root: Path, pattern: str) -> None:
    """Add a pattern to .git/info/exclude once, so local job files never get committed."""
    path = Path(run(root, "rev-parse", "--git-path", "info/exclude").strip())
    path = path if path.is_absolute() else root / path
    path.parent.mkdir(parents=True, exist_ok=True)
    existing = path.read_text().splitlines() if path.exists() else []
    if pattern not in existing:
        path.write_text("\n".join([*existing, pattern]) + "\n")
