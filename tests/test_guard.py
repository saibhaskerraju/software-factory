"""The PreToolUse guard."""

import json
from pathlib import Path

import pytest

from factory import guard


def event(root: Path, tool: str, path: str, agent: str | None = None) -> dict:
    found = {"tool_name": tool, "tool_input": {"file_path": path}, "cwd": str(root)}
    if agent:
        found["agent_type"] = agent
    return found


@pytest.mark.parametrize(
    ("tool", "path", "agent", "denied"),
    [
        ("Write", "docs/specs/0001-x/spec.md", None, True),
        ("Edit", "factory.json", "factory:builder", True),
        ("Write", ".factory/jobs/0001-x/job.json", None, True),
        ("Edit", "backend/app/telemetry.py", "factory:builder", True),
        ("Read", "frontend/.env.local", None, True),
        ("Read", "docs/specs/0001-x/spec.md", "factory:builder", False),
        ("Edit", "backend/tests/test_x.py", "factory:builder", True),
        ("Edit", "backend/app/x.py", "factory:builder", False),
        ("Write", "backend/app/x.py", "factory:test-writer", True),
        ("Write", "frontend/app/x.test.tsx", "factory:test-writer", False),
        ("Write", "docs/plans/0001-x.md", "factory:planner", False),
        ("Write", "backend/app/x.py", "factory:planner", True),
        (
            "Write",
            ".factory/jobs/0001-x/reviews/code-reviewer-r1.md",
            "factory:code-reviewer",
            False,
        ),
        ("Edit", "backend/app/x.py", "factory:security-reviewer", True),
        ("Edit", "backend/app/x.py", None, False),
    ],
)
def test_decisions(app_repo: Path, tool: str, path: str, agent: str | None, denied: bool) -> None:
    assert (guard.decide(event(app_repo, tool, path, agent)) is not None) is denied


def test_absolute_paths_inside_the_app(app_repo: Path) -> None:
    assert guard.decide(event(app_repo, "Write", str(app_repo / "factory.json")))


def test_inactive_outside_an_app(tmp_path: Path) -> None:
    assert guard.decide(event(tmp_path, "Write", "factory.json", "factory:builder")) is None


def test_inactive_for_files_outside_the_app(app_repo: Path, tmp_path: Path) -> None:
    assert guard.decide(event(app_repo, "Write", str(tmp_path / "factory.json"))) is None


def test_main_exits_2_with_the_reason(app_repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code = guard.main(json.dumps(event(app_repo, "Edit", "factory.json")))
    assert code == 2 and "locked" in capsys.readouterr().err
