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


def draft_spec(root: Path, status: str = "draft") -> str:
    path = root / "docs/specs/0002-x/spec.md"
    path.parent.mkdir(parents=True)
    path.write_text(f"---\nid: 0002-x\nstatus: {status}\n---\n")
    return "docs/specs/0002-x/spec.md"


def test_main_session_may_refine_a_draft_spec(app_repo: Path) -> None:
    path = draft_spec(app_repo)
    edit = {**event(app_repo, "Edit", path), "tool_input": {"file_path": path, "new_string": "AC3"}}
    assert guard.decide(edit) is None


def test_agents_may_not_touch_even_a_draft_spec(app_repo: Path) -> None:
    path = draft_spec(app_repo)
    assert guard.decide(event(app_repo, "Edit", path, "factory:builder"))


def test_approved_specs_stay_locked(app_repo: Path) -> None:
    path = draft_spec(app_repo, "approved")
    assert guard.decide(event(app_repo, "Edit", path))


@pytest.mark.parametrize("folder", ["inbox/todo/0001-x", "docs/specs/0001-x"])
def test_claude_never_approves_a_spec(tmp_path: Path, folder: str) -> None:
    path = str(tmp_path / folder / "spec.md")
    for tool_input in (
        {"file_path": path, "old_string": "status: draft", "new_string": "status: approved"},
        {"file_path": path, "content": "---\nstatus: Approved\n---\n"},
        {"file_path": path, "edits": [{"new_string": "status: approved"}]},
    ):
        found = {"tool_name": "Write", "tool_input": tool_input, "cwd": str(tmp_path)}
        assert "person's edit" in (guard.decide(found) or "")
