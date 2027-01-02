"""Shared fixtures: put the plugin on the path and build throwaway app repos."""

import json
import subprocess
from pathlib import Path

import pytest

SPEC = """---
id: 0001-todo-list
title: Todo list
app: todo
abbr: todo
azure: yes
status: approved
layers: [{layers}]
---

## Goal
Keep a list of todos.

## User stories
- As a user, I want to add todos.

## Acceptance criteria
- AC1: Given no todos, when I add one, then it is listed.
- AC2: Given a todo, when I delete it, then it is gone.

## Data model
Table todo(id, title).

## API
POST /api/v1/todos.

## Screens
A list page.

## Quality needs
- Performance: none
- Security: none
- Privacy: none
- Logging: none

## Out of scope
Sharing.
"""


def git(root: Path, *args: str) -> str:
    """Run git in root, failing the test on error."""
    return subprocess.run(
        ["git", *args], cwd=root, check=True, capture_output=True, text=True
    ).stdout


def spec_text(layers: str = "db, api, web", **changes: str) -> str:
    """The sample spec, with front matter values replaced."""
    text = SPEC.format(layers=layers)
    for key, value in changes.items():
        text = (
            "\n".join(
                f"{key}: {value}" if line.startswith(f"{key}:") else line
                for line in text.splitlines()
            )
            + "\n"
        )
    return text


@pytest.fixture
def app_repo(tmp_path: Path) -> Path:
    """A committed app repo with factory.json and an approved spec."""
    root = tmp_path / "todo"
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    git(root, "config", "user.email", "factory@example.com")
    git(root, "config", "user.name", "Factory Test")
    manifest = {
        "name": "todo",
        "layers": ["db", "api", "web"],
        "specs": [],
        "factory": {
            "checks": ["true"],
            "max_gate_failures": 3,
            "max_review_rounds": 2,
            "approve_plan": False,
        },
    }
    (root / "factory.json").write_text(json.dumps(manifest))
    spec_dir = root / "docs/specs/0001-todo-list"
    spec_dir.mkdir(parents=True)
    (spec_dir / "spec.md").write_text(spec_text())
    git(root, "add", "-A")
    git(root, "commit", "-qm", "init")
    return root


def commit_file(root: Path, relative: str, text: str, message: str = "work") -> None:
    """Write a file and commit it."""
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    git(root, "add", "-A")
    git(root, "commit", "-qm", message)
