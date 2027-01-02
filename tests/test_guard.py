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
        ("Write", ".factory/jobs/0001-x/usage.jsonl", "factory:builder", True),
        ("Write", "docs/factory/runs/0001-x.json", "factory:builder", True),
        ("Edit", "backend/app/telemetry.py", "factory:builder", True),
        ("Read", "frontend/.env.local", None, True),
        ("Read", "docs/specs/0001-x/spec.md", "factory:builder", False),
        ("Edit", "backend/tests/test_x.py", "factory:builder", True),
        ("Edit", "backend/app/x.py", "factory:builder", False),
        ("Write", "backend/app/x.py", "factory:test-writer", True),
        ("Write", "frontend/app/x.test.tsx", "factory:test-writer", False),
        ("Write", "docs/plans/0001-x.md", "factory:planner", False),
        ("Write", "backend/app/x.py", "factory:planner", True),
        ("Write", "decision/007-queue.md", "factory:planner", False),
        ("Edit", "decision/001-tracing.md", "factory:planner", True),
        ("Edit", "backend/tests/test_architecture.py", "factory:test-writer", True),
        ("Edit", "frontend/vitest.config.mts", "factory:builder", True),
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
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"---\nid: 0002-x\nstatus: {status}\n---\n")
    return "docs/specs/0002-x/spec.md"


def test_main_session_may_refine_a_draft_spec(app_repo: Path) -> None:
    path = draft_spec(app_repo)
    edit = {**event(app_repo, "Edit", path), "tool_input": {"file_path": path, "new_string": "AC3"}}
    assert guard.decide(edit) is None


@pytest.mark.parametrize("target", ["screens/list.png", "screens/", "egm/"])
def test_files_go_beside_a_draft_spec_but_not_an_approved_one(app_repo: Path, target: str) -> None:
    command = f"cp list.png {Path(draft_spec(app_repo)).parent.as_posix()}/{target}"
    assert guard.decide(shell(app_repo, command)) is None
    assert guard.decide({**shell(app_repo, command), "agent_type": "factory:builder"})
    draft_spec(app_repo, "approved")
    assert guard.decide(shell(app_repo, command))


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


def shell(root: Path, command: str, agent: str | None = None) -> dict:
    found = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(root)}
    if agent:
        found["agent_type"] = agent
    return found


@pytest.mark.parametrize(
    ("command", "agent", "denied"),
    [
        ("echo x > factory.json", "factory:builder", True),
        ("sed -i 's/a/b/' backend/app/telemetry.py", "factory:builder", True),
        ("cat backend/tests/test_x.py", "factory:builder", False),
        ("printf 'x' >> backend/tests/test_x.py", "factory:builder", True),
        ("tee docs/specs/0001-x/spec.md", "factory:builder", True),
        ("rm -rf docs/specs/0001-x", "factory:builder", True),
        ("cat frontend/.env.local", "factory:builder", True),
        ("python - <<'EOF'\nopen('backend/tests/test_x.py', 'w')\nEOF", "factory:builder", True),
        ("npm test -- frontend/app/x.test.tsx", "factory:builder", False),
        ("mv backend/app/a.py backend/app/b.py", "factory:builder", False),
        ("echo x > backend/app/a.py", "factory:planner", True),
        ("echo x > docs/plans/0001-x.md", "factory:planner", False),
        # Seen in a real run: none of these writes a file the agent may not write.
        (
            ".venv/bin/python -m pytest -q backend/tests 2>&1 | tail -15",
            "factory:test-writer",
            False,
        ),
        ("find . -name CLAUDE.md 2>/dev/null && ls decision", "factory:planner", False),
        (
            'git add docs/plans && git commit -q -m "docs(plan): x\n\n'
            'Co-Authored-By: A B 5.5 <noreply@example.com>"',
            "factory:planner",
            False,
        ),
        (
            "cat > backend/tests/test_x.py <<'EOF'\nfrom app import main\nprint(1 > 0)\nEOF",
            "factory:test-writer",
            False,
        ),
        (
            "cat > .factory/jobs/0001-x/reviews/code-reviewer-r1.md <<'EOF'\n"
            "- backend/CLAUDE.md is followed\nVerdict: pass\nEOF",
            "factory:code-reviewer",
            False,
        ),
        (
            'cd backend && ../.venv/bin/python -c "\nfrom app.main import app\n"',
            "factory:security-reviewer",
            False,
        ),
        # Still refused: each of these writes a file the agent may not write.
        ("cat > backend/tests/test_x.py <<'EOF'\nx = 1\nEOF", "factory:builder", True),
        ("bash <<'EOF'\necho x > backend/tests/test_x.py\nEOF", "factory:builder", True),
        ("echo x 2>&1 > backend/app/a.py", "factory:planner", True),
        ("echo x | tee -a backend/tests/test_x.py", "factory:builder", True),
        ("sed -i -e 's/a/b/' backend/tests/test_x.py", "factory:builder", True),
        ("cp /tmp/x backend/tests/test_x.py", "factory:builder", True),
        ("git checkout -- backend/tests/test_x.py", "factory:builder", True),
        ("python3 -c \"open('backend/tests/test_x.py', 'w')\"", "factory:builder", True),
        ("dd if=/dev/zero of=factory.json", "factory:builder", True),
        ("echo 'unbalanced > backend/tests/test_x.py", "factory:builder", True),
        ("echo ok;\necho x > backend/tests/test_x.py", "factory:builder", True),
        ("(cd backend && echo x > tests/test_x.py)", "factory:builder", True),
        ('printf x > "backend/tests/test x.py"', "factory:builder", True),
    ],
)
def test_shell_writes_obey_the_same_rules(
    app_repo: Path, command: str, agent: str, denied: bool
) -> None:
    assert (guard.decide(shell(app_repo, command, agent)) is not None) is denied


@pytest.mark.parametrize("agent", [None, "factory:builder"])
@pytest.mark.parametrize(
    "command",
    [
        "task azure:setup",
        "task azure:setup LOCATION=northeurope",
        "task azure:logout",
        "cd infra && SUBSCRIPTION=x task --yes azure:setup",
        "yes | timeout 60 task azure:setup",
        "echo ok\n/usr/local/bin/task azure:setup",
        "bash -c 'task azure:setup'",
        "bash <<'EOF'\ntask azure:setup\nEOF",
        "python3 -c \"import subprocess; subprocess.run(['task', 'azure:setup'])\"",
        "echo 'unbalanced; task azure:setup",
    ],
)
def test_nobody_but_a_person_runs_the_azure_tasks(
    app_repo: Path, command: str, agent: str | None
) -> None:
    assert "manual" in (guard.decide(shell(app_repo, command, agent)) or "")


@pytest.mark.parametrize(
    "command",
    [
        "task verify",
        "task infra:lint",
        "task --list",
        "grep -rn 'azure:setup' Taskfile.yml",
        "git commit -m 'docs: when to run task azure:setup'",
        "cat > docs/notes.md <<'EOF'\nrun task azure:setup\nEOF",
    ],
)
def test_other_tasks_and_mentions_of_the_azure_tasks_are_allowed(
    app_repo: Path, command: str
) -> None:
    assert guard.decide(shell(app_repo, command, "factory:builder")) is None


def test_an_agent_may_not_approve_a_spec_through_the_shell(app_repo: Path) -> None:
    command = "sed -i 's/status: draft/status: approved/' docs/specs/0001-x/spec.md"
    assert "person's edit" in (guard.decide(shell(app_repo, command, "factory:builder")) or "")


def test_a_person_may_approve_a_draft_spec_through_the_shell(app_repo: Path) -> None:
    path = draft_spec(app_repo)
    assert guard.decide(shell(app_repo, f"sed -i 's/draft/approved/' {path}")) is None


def running_job(root: Path, stage: str) -> None:
    state = root / ".factory/jobs/0001-x/job.json"
    state.parent.mkdir(parents=True, exist_ok=True)
    state.write_text(json.dumps({"id": "0001-x", "stage": stage, "status": "running"}))


@pytest.mark.parametrize(
    ("stage", "asked"),
    [("build:api", True), ("fix", True), ("tests", False), ("fix-tests", False)],
)
def test_an_unidentified_test_edit_is_put_to_a_person(
    app_repo: Path, stage: str, asked: bool
) -> None:
    running_job(app_repo, stage)
    found = event(app_repo, "Edit", "backend/tests/test_x.py")
    assert (guard.question_for(found) is not None) is asked


def test_no_question_without_a_running_job(app_repo: Path) -> None:
    assert guard.question_for(event(app_repo, "Edit", "backend/tests/test_x.py")) is None


def test_an_identified_agent_is_denied_not_asked(app_repo: Path) -> None:
    running_job(app_repo, "build:api")
    found = event(app_repo, "Edit", "backend/tests/test_x.py", "factory:builder")
    assert guard.question_for(found) is None and guard.decide(found) is not None


def test_main_asks_with_json_on_stdout(app_repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    running_job(app_repo, "build:api")
    code = guard.main(json.dumps(event(app_repo, "Edit", "backend/tests/test_x.py")))
    reply = json.loads(capsys.readouterr().out)
    assert code == 0
    assert reply["hookSpecificOutput"]["permissionDecision"] == "ask"


def activity(root: Path) -> list[dict]:
    log = root / ".factory/jobs/0001-x/activity.jsonl"
    return [json.loads(line) for line in log.read_text().splitlines()]


def test_tool_calls_of_a_running_job_reach_its_activity_log(app_repo: Path) -> None:
    running_job(app_repo, "build:api")
    guard.main(json.dumps(event(app_repo, "Edit", "backend/app/x.py", "factory:builder")))
    guard.main(json.dumps(event(app_repo, "Edit", "backend/tests/test_x.py", "factory:builder")))
    allowed, denied = activity(app_repo)
    assert (allowed["agent"], allowed["target"], allowed["denied"]) == (
        "builder",
        "backend/app/x.py",
        None,
    )
    assert allowed["stage"] == "build:api" and "builders never change tests" in denied["denied"]


def test_no_activity_log_without_a_running_job(app_repo: Path) -> None:
    guard.main(json.dumps(event(app_repo, "Edit", "backend/app/x.py", "factory:builder")))
    assert not (app_repo / ".factory/jobs").exists()


@pytest.mark.parametrize("raw", ["not json", "[]", ""])
def test_a_guard_that_fails_blocks_the_call(raw: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert guard.main(raw) == 2
    assert "could not check this call, so it is blocked" in capsys.readouterr().err


def test_an_unreadable_spec_blocks_the_edit(app_repo: Path) -> None:
    path = draft_spec(app_repo)
    (app_repo / path).write_bytes(b"\xff\xfe")
    assert guard.main(json.dumps(event(app_repo, "Edit", path))) == 2


def test_a_guard_that_cannot_start_blocks_the_call() -> None:
    manifest = Path(guard.__file__).resolve().parent.parent / "hooks" / "hooks.json"
    entries = json.loads(manifest.read_text())["hooks"]["PreToolUse"]
    assert all(hook["onFailure"] == "block" for entry in entries for hook in entry["hooks"])
