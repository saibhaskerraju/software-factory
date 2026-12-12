"""The gate runs the app's checks and the scan, then moves the job."""

import json
from pathlib import Path

import pytest

from conftest import commit_file
from factory import gate, job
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
    with pytest.raises(job.JobError, match="not at the gate"):
        gate.run(app_repo, JOB)


def test_long_output_is_cut_in_the_middle() -> None:
    text = "\n".join(str(n) for n in range(500))
    excerpt = gate._excerpt(text)
    assert excerpt.startswith("0\n") and excerpt.endswith("499") and "omitted" in excerpt


def test_reapproved_spec_folder_only_after_a_reapproval() -> None:
    job = {"id": "0001-thing", "events": [{"event": "started"}]}
    assert gate.reapproved_spec(job) == ""
    job["events"].append({"event": "reapproved"})
    assert gate.reapproved_spec(job) == "docs/specs/0001-thing/"
