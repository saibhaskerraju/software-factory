"""The gate runs the app's checks and the scan, then moves the job."""

import json
import time
from pathlib import Path

import pytest

from conftest import commit_file
from factory import gate, job, record
from test_job import run_to_gate

JOB = "0001-todo-list"


def test_failing_check_sends_the_job_to_fix_with_the_report(app_repo: Path) -> None:
    run_to_gate(app_repo)
    commit_file(app_repo, "backend/app/flaky.py", "x = 1\n")
    path = app_repo / "factory.json"
    manifest = json.loads(path.read_text())
    manifest["factory"]["checks"] = ["echo boom && false"]
    commit_file(app_repo, "factory.json", json.dumps(manifest))
    result = gate.run(app_repo, JOB)
    assert not result["passed"]
    assert (result["job"]["stage"], result["job"]["queue"]) == ("fix", ["gate", "review", "finish"])
    report = (app_repo / result["report"]).read_text()
    assert "FAIL: `echo boom && false`" in report and "boom" in report


def test_same_failure_twice_blocks(app_repo: Path) -> None:
    run_to_gate(app_repo)
    commit_file(app_repo, "backend/app/x.py", "import os  # noqa\n")
    first = gate.run(app_repo, JOB)
    assert first["job"]["stage"] == "fix"
    commit_file(app_repo, "backend/app/y.py", "y = 2\n")
    job.complete(app_repo, JOB, "fix")
    second = gate.run(app_repo, JOB)
    assert second["job"]["status"] == "blocked"
    assert "same way twice" in second["job"]["blocked_reason"]


def test_flags_pass_the_gate_and_reach_the_reviewers(app_repo: Path) -> None:
    run_to_gate(app_repo)
    commit_file(app_repo, "compose.yml", "services: {}\n")
    result = gate.run(app_repo, JOB)
    assert result["passed"]
    assert result["job"]["flags"] == ["sensitive-path: compose.yml"]
    job.next_action(app_repo, JOB)
    brief = (app_repo / f".factory/jobs/{JOB}/brief-code-reviewer.md").read_text()
    assert "sensitive-path: compose.yml" in brief


def test_gate_refuses_a_job_elsewhere(app_repo: Path) -> None:
    job.start(app_repo, app_repo / "docs/specs/0001-todo-list/spec.md")
    with pytest.raises(record.JobError, match="not at the gate"):
        gate.run(app_repo, JOB)


def test_long_output_is_cut_in_the_middle() -> None:
    text = "\n".join(str(n) for n in range(500))
    excerpt = gate._excerpt(text)
    assert excerpt.startswith("0\n") and excerpt.endswith("499") and "omitted" in excerpt


def with_check(root: Path, command: str) -> None:
    """Replace the app's gate checks with one command."""
    path = root / "factory.json"
    manifest = json.loads(path.read_text())
    manifest["factory"]["checks"] = [command]
    commit_file(root, "factory.json", json.dumps(manifest))


BACK_TO_GATE = ["gate", "review", "finish"]


@pytest.mark.parametrize(
    ("diagnostic", "stages"),
    [
        ("backend/tests/test_todo.py:14:12: error[x]", ["fix-tests", "fix"]),
        ("tests/test_todo.py::test_adds FAILED", ["fix-tests", "fix"]),
        ("e2e/todo.spec.ts(55,31): error TS2683", ["fix-tests", "fix"]),
        ("lib/todo.test.ts:97:25 error", ["fix-tests", "fix"]),
        ("backend/app/todo.py:14:12: error[x]", ["fix"]),
        ("FAILED tests/test_architecture.py::test_layer_imports", ["fix"]),
        ("tests/test_architecture.py:60: AssertionError", ["fix"]),
        (
            "FAIL Required test coverage of 80.0% not reached. Total coverage: 71.20%",
            ["fix-tests", "fix"],
        ),
        (
            "ERROR: Coverage for lines (65.9%) does not meet global threshold (80%)",
            ["fix-tests", "fix"],
        ),
        ("backend/tests/test_todo.py 14ms (unchanged)", ["fix"]),
    ],
)
def test_a_failure_blaming_a_test_reaches_the_test_writer(
    app_repo: Path, diagnostic: str, stages: list[str]
) -> None:
    run_to_gate(app_repo)
    with_check(app_repo, f"echo '{diagnostic}' && false")
    result = gate.run(app_repo, JOB)
    assert not result["passed"]
    assert [result["job"]["stage"], *result["job"]["queue"]] == [*stages, *BACK_TO_GATE]


def test_a_passing_check_blames_nothing(app_repo: Path) -> None:
    log = app_repo / "check.log"
    log.write_text("backend/tests/test_todo.py:14:12: error[x]\n")
    passed = gate.CheckResult("task verify", True, "", log)
    assert gate.blamed_tests([passed]) == []


def test_the_test_writer_may_find_nothing_to_fix(app_repo: Path) -> None:
    run_to_gate(app_repo)
    with_check(app_repo, "echo 'backend/tests/test_todo.py:1:1: error[x]' && false")
    assert gate.run(app_repo, JOB)["job"]["stage"] == "fix-tests"
    moved = job.complete(app_repo, JOB, "fix-tests")
    assert moved["stage"] == "fix"


def test_the_gate_report_path_uses_forward_slashes(app_repo: Path) -> None:
    run_to_gate(app_repo)
    with_check(app_repo, "echo boom && false")
    result = gate.run(app_repo, JOB)
    assert "\\" not in result["report"]
    job.next_action(app_repo, JOB)
    brief = (app_repo / f".factory/jobs/{JOB}/brief-builder.md").read_text()
    assert "\\" not in brief and result["report"] in brief


def test_reapproved_spec_folder_only_after_a_reapproval() -> None:
    job = {"id": "0001-thing", "events": [{"event": "started"}]}
    assert gate.reapproved_spec(job) == ""
    job["events"].append({"event": "reapproved"})
    assert gate.reapproved_spec(job) == "docs/specs/0001-thing/"


def result_with(tmp_path: Path, name: str, output: str) -> gate.CheckResult:
    log = tmp_path / f"{name}.log"
    log.write_text(output)
    return gate.CheckResult("task verify", False, output, log)


def test_two_different_failures_of_one_check_differ(tmp_path: Path) -> None:
    first = result_with(tmp_path, "a", "FAILED backend/tests/test_x.py::test_ac1\n1 failed\n")
    second = result_with(tmp_path, "b", "FAILED backend/tests/test_x.py::test_ac2\n1 failed\n")
    assert gate.signature([first], []) != gate.signature([second], [])


def test_the_same_failure_matches_across_line_numbers_and_timings(tmp_path: Path) -> None:
    first = result_with(tmp_path, "a", "x.py:14:3 error E1\n10 passed, 1 failed in 3.21s\n")
    second = result_with(
        tmp_path, "b", "x.py:15:3 error E1\nnew test ok\n12 passed, 1 failed in 4.02s\n"
    )
    assert gate.signature([first], []) == gate.signature([second], [])


def test_a_hung_check_is_killed_with_its_children(tmp_path: Path) -> None:
    started = time.monotonic()
    result = gate.run_check(tmp_path, "sleep 30 & sleep 30", tmp_path / "check.log", timeout=1)
    assert time.monotonic() - started < 15
    assert not result.passed and "killed after 1 seconds" in result.excerpt


def test_names_the_tasks_a_check_ran() -> None:
    log = "task: [_docker] docker info\ntask: [test] x\n3 passed\ntask: [e2e] y\ntask: [test] z\n"
    assert gate.steps(log) == ["test", "e2e"]
