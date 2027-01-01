"""Small fixes without a plan, and the changes that stop a job for a person."""

import json
from pathlib import Path

import pytest

from conftest import commit_file, spec_text
from factory import finish, gate, job, record

ID = "0001-todo-list"
SPEC = f"docs/specs/{ID}/spec.md"
TESTS = "def test_ac1():\n    assert True\n\n\ndef test_ac2():\n    assert True\n"
FIX_SPEC = f"""---
id: {ID}
title: Trim titles
app: todo
type: fix
status: approved
layers: [api]
---

## Goal
Trim titles.

## Acceptance criteria
- AC1: Given " a ", when saved, then it is "a".
- AC2: Given "a", when saved, then it is "a".

## Out of scope
Everything else.
"""


def set_approval(root: Path, value: object) -> None:
    manifest = json.loads((root / "factory.json").read_text())
    if value is None:
        manifest["factory"].pop("approve_plan")
    else:
        manifest["factory"]["approve_plan"] = value
    commit_file(root, "factory.json", json.dumps(manifest))


def write_plan(root: Path, database: str = "none") -> dict:
    text = (
        "# Plan\n\n## Criteria to tests\nAC1 AC2\n\n## Tasks\n1. do it\n\n## Needs approval\n"
        f"- Database: {database}\n- Public API: none\n- Dependencies: none\n\n"
        "## Decision records\nnone\n"
    )
    commit_file(root, f"docs/plans/{ID}.md", text)
    return job.complete(root, ID, "plan")


def write_tests(root: Path) -> dict:
    commit_file(root, "backend/tests/test_todos.py", TESTS)
    return job.complete(root, ID, "tests")


def build_api(root: Path, path: str) -> dict:
    commit_file(root, path, "x\n")
    return job.complete(root, ID, "build:api")


def start_feature(root: Path) -> None:
    commit_file(root, SPEC, spec_text("api"))
    job.start(root, root / SPEC)


def start_fix(root: Path) -> dict:
    commit_file(root, SPEC, FIX_SPEC)
    return job.start(root, root / SPEC)


def test_by_default_every_plan_stops(app_repo: Path) -> None:
    set_approval(app_repo, None)
    start_feature(app_repo)
    after = write_plan(app_repo)
    assert (after["status"], after["plan_review"]) == ("blocked", "waiting")


def test_when_it_matters_a_plan_that_changes_nothing_important_does_not_stop(
    app_repo: Path,
) -> None:
    set_approval(app_repo, "when_it_matters")
    start_feature(app_repo)
    after = write_plan(app_repo)
    assert (after["status"], after["stage"]) == ("running", "tests")


def test_when_it_matters_a_plan_that_changes_the_database_stops(app_repo: Path) -> None:
    set_approval(app_repo, "when_it_matters")
    start_feature(app_repo)
    after = write_plan(app_repo, "adds table todo")
    assert (after["status"], after["plan_review"]) == ("blocked", "waiting")
    assert "It changes: Database." in after["blocked_reason"]
    assert job.resume(app_repo, ID, "ok")["approved_changes"] == ["Database"]


def test_a_plan_must_say_what_needs_approval(app_repo: Path) -> None:
    start_feature(app_repo)
    commit_file(app_repo, f"docs/plans/{ID}.md", "AC1 AC2\n## Tasks\n1. do it\n")
    with pytest.raises(record.JobError, match="Needs approval"):
        job.complete(app_repo, ID, "plan")


def test_a_change_the_plan_hid_stops_before_the_gate(app_repo: Path) -> None:
    set_approval(app_repo, "when_it_matters")
    start_feature(app_repo)
    write_plan(app_repo)
    write_tests(app_repo)
    after = build_api(app_repo, "contract/openapi.json")
    assert (after["status"], after["stage"]) == ("blocked", "gate")
    assert "Public API" in after["blocked_reason"] and "did not say so" in after["blocked_reason"]


def test_with_approval_off_a_feature_never_stops(app_repo: Path) -> None:
    start_feature(app_repo)
    write_plan(app_repo, "adds table todo")
    write_tests(app_repo)
    assert build_api(app_repo, "contract/openapi.json")["status"] == "running"


def test_a_small_fix_runs_from_tests_to_the_pull_request_without_a_plan(app_repo: Path) -> None:
    started = start_fix(app_repo)
    assert [started["stage"], *started["queue"]] == [
        "tests",
        "build:api",
        "gate",
        "review",
        "finish",
    ]
    job.next_action(app_repo, ID)
    brief = (app_repo / f".factory/jobs/{ID}/brief-test-writer.md").read_text()
    assert "Plan: none" in brief and "as the plan maps" not in brief
    write_tests(app_repo)
    job.next_action(app_repo, ID)
    brief = (app_repo / f".factory/jobs/{ID}/brief-builder.md").read_text()
    assert "smallest change in the 'api' layer" in brief
    assert build_api(app_repo, "backend/app/todos.py")["status"] == "running"
    assert gate.run(app_repo, ID)["passed"]
    for reviewer in started["reviewers"]:
        path = app_repo / record.review_path(started, reviewer)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("Verdict: pass\n")
    job.complete(app_repo, ID, "review")
    body = Path(finish.run(app_repo, ID)["pr_body"])
    assert "Plan: none (small fix)" in (app_repo / body).read_text()
    assert "plan" not in json.loads((app_repo / "factory.json").read_text())["specs"][0]


def test_a_small_fix_that_grew_stops_even_with_approval_off(app_repo: Path) -> None:
    start_fix(app_repo)
    write_tests(app_repo)
    after = build_api(app_repo, "backend/uv.lock")
    assert after["change_review"] == ["Dependencies"]
    assert "small fix" in after["blocked_reason"]
    resumed = job.resume(app_repo, ID, "fine")
    assert (resumed["status"], resumed["stage"]) == ("running", "gate")
    assert resumed["approved_changes"] == ["Dependencies"]


def test_a_change_made_while_fixing_stops_once_and_keeps_the_gate_count(app_repo: Path) -> None:
    start_fix(app_repo)
    write_tests(app_repo)
    build_api(app_repo, "backend/app/todos.py")
    commit_file(app_repo, "note.txt", "x\n")
    set_checks(app_repo, "false")
    assert gate.run(app_repo, ID)["job"]["stage"] == "fix"
    commit_file(app_repo, "backend/uv.lock", "x\n")
    assert job.complete(app_repo, ID, "fix")["change_review"] == ["Dependencies"]
    resumed = job.resume(app_repo, ID, "fine")
    assert resumed["gate_failures"] == 1
    again = gate.run(app_repo, ID)["job"]
    assert (again["status"], again["change_review"]) == ("blocked", [])


def set_checks(root: Path, command: str) -> None:
    manifest = json.loads((root / "factory.json").read_text())
    manifest["factory"]["checks"] = [command]
    commit_file(root, "factory.json", json.dumps(manifest))


def test_a_fix_reapproved_as_a_feature_starts_from_a_plan(app_repo: Path) -> None:
    start_fix(app_repo)
    commit_file(app_repo, SPEC, spec_text("api"))
    after = job.reapprove(app_repo, ID)
    assert (after["type"], after["stage"]) == ("feature", "plan")


def plan_with_decisions(text: str) -> str:
    return (
        "AC1 AC2\n## Tasks\n1. do it\n## Needs approval\n- Database: none\n- Public API: none\n"
        f"- Dependencies: none\n## Decision records\n{text}\n"
    )


@pytest.mark.parametrize(
    ("section", "file", "message"),
    [
        ("", None, "write 'none'"),
        ("- decision/007-queue.md", None, "make them match"),
        ("none", "decision/007-queue.md", "make them match"),
        ("none", "decision/002-old.md", "do not change"),
    ],
)
def test_a_plan_and_its_decision_records_must_match(
    app_repo: Path, section: str, file: str | None, message: str
) -> None:
    commit_file(app_repo, "decision/002-old.md", "# ADR-002\n")
    start_feature(app_repo)
    if file:
        commit_file(app_repo, file, "# changed\n")
    commit_file(app_repo, f"docs/plans/{ID}.md", plan_with_decisions(section))
    with pytest.raises(record.JobError, match=message):
        job.complete(app_repo, ID, "plan")


def test_a_new_decision_record_is_listed_for_the_person(app_repo: Path) -> None:
    start_feature(app_repo)
    commit_file(app_repo, "decision/007-queue.md", "# ADR-007\n")
    commit_file(
        app_repo, f"docs/plans/{ID}.md", plan_with_decisions("- decision/007-queue.md: a queue")
    )
    after = job.complete(app_repo, ID, "plan")
    assert after["stage"] == "tests"
    assert "decision to confirm: `decision/007-queue.md`" in finish.pr_body(app_repo, after)
