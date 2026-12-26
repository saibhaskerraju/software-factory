"""Formats new tests the way the app's own checks will, before a builder sees them.

The app's `task check` rewrites files that are not formatted. A builder may not change
tests, so a test left unformatted would leave it unable to commit or to go on.
"""

import shutil
import subprocess
from pathlib import Path

from factory import git

CONFIG = ".pre-commit-config.yaml"
HOOKS = ("ruff", "ruff-format", "prettier")  # the template's hooks that rewrite code
TIMEOUT = 600


def commit_formatted(root: Path, files: list[str]) -> bool:
    """Run the app's formatters on these files and commit what they change; True if any.

    A formatter that is missing or fails changes nothing: the gate reports it later.
    """
    present = [path for path in files if (root / path).is_file()]
    if not present or not (root / CONFIG).is_file() or shutil.which("pre-commit") is None:
        return False
    for hook in HOOKS:
        _run(root, hook, present)
    git.run(root, "add", "--", *present)
    if git.is_clean(root):  # after "add": on Windows a formatter may change only line endings
        return False
    git.run(root, "commit", "-m", "style: format the new tests")
    return True


def _run(root: Path, hook: str, files: list[str]) -> None:
    command = ["pre-commit", "run", hook, "--files", *files]
    try:
        subprocess.run(command, cwd=root, capture_output=True, check=False, timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        return
