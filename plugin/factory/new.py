"""Create a new app repository from the template for an approved inbox spec."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

from factory import git, screens
from factory import spec as spec_mod

DEFAULT_TEMPLATE = "saibhaskerraju/fullstack"
# Around the app's purpose in its README. The app updates the rest of it after each merge.
GOAL = ("<!-- readme:goal -->", "<!-- /readme:goal -->")


class NewAppError(Exception):
    """The app could not be created; the message says why."""


def _run(cwd: Path, *args: str) -> str:
    result = subprocess.run(
        list(args),
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if result.returncode != 0:
        raise NewAppError(f"{' '.join(args)}: {result.stderr.strip() or result.stdout.strip()}")
    return result.stdout


def create(
    inbox_spec: Path,
    owner: str,
    workdir: Path,
    template: str = DEFAULT_TEMPLATE,
    private: bool = False,
) -> Path:
    """Validate the spec, create <owner>/<app> from the template, init it, add the spec.

    Public unless asked otherwise: CodeQL may only scan public code.
    """
    spec = spec_mod.load(inbox_spec)
    screens.check(inbox_spec)
    if spec.type == "fix":
        raise NewAppError("a new app starts with a feature: set 'type: feature' in the spec")
    spec_mod.check_new_app(spec)
    if private and spec.azure == "yes":
        raise NewAppError(
            "a private app cannot go on Azure: Azure pulls its images without signing in. Leave "
            "out --private, or set 'azure: later' in the spec and approve it again"
        )
    target = workdir / spec.app
    if target.exists():
        raise NewAppError(f"{target} exists; pick another folder or app name")
    _run(
        workdir,
        "gh",
        "repo",
        "create",
        f"{owner}/{spec.app}",
        "--private" if private else "--public",
        "--template",
        template,
        "--clone",
    )
    _initialise(target, spec)
    _add_spec(target, inbox_spec.parent, spec)
    git.run(target, "push", "-u", "origin", "HEAD")
    return target


def _initialise(target: Path, spec: spec_mod.Spec) -> None:
    """Keep the spec's layers, refresh the API contract, and commit the result."""
    commit = git.head(target)
    layers = ",".join(spec.layers)
    init = ["scripts/init.py", spec.app, "--abbr", spec.abbr, "--layers", layers]
    _run(target, sys.executable, *init, "--template-commit", commit)
    _record_azure(target, spec.azure)
    _describe(target, spec_mod.goal(spec.path))
    if "api" in spec.layers:
        _run(target, "task", "contract:update")
    git.run(target, "add", "-A")
    git.run(target, "commit", "-m", f"chore: initialise {spec.app} ({', '.join(spec.layers)})")


def _record_azure(target: Path, answer: str) -> None:
    """Keep the answer given at creation; `factoryctl azure` tells what is true today."""
    path = target / "factory.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    text = json.dumps({**manifest, "azure": answer}, indent=2) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")


def _describe(target: Path, goal: str) -> None:
    """Say in the README what the app is for. An older template's README has no place for it."""
    path = target / "README.md"
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    before, opened, rest = text.partition(GOAL[0])
    _, closed, after = rest.partition(GOAL[1])
    if opened and closed:
        text = f"{before}{GOAL[0]}\n\n{goal}\n\n{GOAL[1]}{after}"
        path.write_text(text, encoding="utf-8", newline="\n")


def _add_spec(target: Path, source: Path, spec: spec_mod.Spec) -> None:
    destination = target / "docs" / "specs" / spec.id
    shutil.copytree(source, destination)
    git.run(target, "add", "docs/specs")
    git.run(target, "commit", "-m", f"docs(spec): add approved spec {spec.id}")
