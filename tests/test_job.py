"""The job state machine, driven end to end in a throwaway git repo."""

import json
from pathlib import Path

import pytest

from conftest import commit_file, git, spec_text
from factory import checks, config, finish, gate, job, record

SPEC = Path("docs/specs/0001-todo-list/spec.md")
NOTHING = "\n## Needs approval\n- Database: none\n- Public API: none\n- Dependencies: none\n"
NOTHING += "\n## Decision records\nnone\n"
PLAN = "# Plan\n\n## Criteria to tests\nAC1 AC2\n\n## Tasks\n1. do it\n" + NOTHING
TESTS = "def test_ac1():\n    assert True\n\n\ndef test_ac2():\n    assert True\n"


def start(root: Path) -> dict:
    return job.start(root, root / SPEC)


def write_review(root: Path, reviewer: str, verdict: str, round_: int = 1) -> None:
    path = root / f".factory/jobs/0001-todo-list/reviews/{reviewer}-r{round_}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"# Review\nVerdict: {verdict}\n")


def run_to_gate(root: Path) -> None:
    start(root)
    commit_file(root, "docs/plans/0001-todo-list.md", PLAN)
    job.complete(root, "0001-todo-list", "plan")
    commit_file(root, "backend/tests/test_todos.py", TESTS)
    job.complete(root, "0001-todo-list", "tests")
    for layer, path in (
        ("db", "db/migrations/V002__todo.sql"),
        ("api", "backend/app/todos.py"),
        ("web", "frontend/app/todos/page.tsx"),
    ):
        commit_file(root, path, "x\n")
        job.complete(root, "0001-todo-list", f"build:{layer}")


def test_start_opens_a_branch_and_the_plan_stage(app_repo: Path) -> None:
    started = start(app_repo)
    assert started["stage"] == "plan"
    assert started["reviewers"] == ["code-reviewer", "security-reviewer", "ui-reviewer"]
    assert git(app_repo, "branch", "--show-current").strip() == "factory/0001-todo-list"
    assert git(app_repo, "status", "--porcelain") == ""


def test_start_refuses_a_spec_outside_docs_specs(app_repo: Path) -> None:
    commit_file(app_repo, "spec.md", spec_text())
    with pytest.raises(record.JobError, match="must live at"):
        job.start(app_repo, app_repo / "spec.md")


def test_start_refuses_layers_the_app_lacks(app_repo: Path) -> None:
    manifest = json.loads((app_repo / "factory.json").read_text())
    commit_file(app_repo, "factory.json", json.dumps({**manifest, "layers": ["api"]}))
    with pytest.raises(record.JobError, match="db, web"):
        start(app_repo)


def test_start_refuses_an_uncommitted_spec(app_repo: Path) -> None:
    (app_repo / SPEC).write_text(spec_text(title="Changed"))
    with pytest.raises(record.JobError):
        start(app_repo)


def test_next_writes_a_brief_for_the_agent(app_repo: Path) -> None:
    start(app_repo)
    action = job.next_action(app_repo, "0001-todo-list")
    assert action["action"] == "agent" and action["agent"] == "planner"
    brief = (app_repo / ".factory/jobs/0001-todo-list/brief-planner.md").read_text()
    assert "AC1, AC2" in brief and "docs/plans/0001-todo-list.md" in brief


def test_plan_must_map_every_criterion(app_repo: Path) -> None:
    start(app_repo)
    commit_file(app_repo, "docs/plans/0001-todo-list.md", "## Tasks\nAC1 only\n")
    with pytest.raises(record.JobError, match="AC2"):
        job.complete(app_repo, "0001-todo-list", "plan")


def test_complete_refuses_the_wrong_stage_and_a_dirty_tree(app_repo: Path) -> None:
    start(app_repo)
    with pytest.raises(record.JobError, match="not 'tests'"):
        job.complete(app_repo, "0001-todo-list", "tests")
    (app_repo / "docs/plans").mkdir(parents=True)
    (app_repo / "docs/plans/0001-todo-list.md").write_text(PLAN)
    with pytest.raises(record.JobError, match="commit"):
        job.complete(app_repo, "0001-todo-list", "plan")


def test_test_writer_may_only_change_tests(app_repo: Path) -> None:
    start(app_repo)
    commit_file(app_repo, "docs/plans/0001-todo-list.md", PLAN)
    job.complete(app_repo, "0001-todo-list", "plan")
    commit_file(app_repo, "backend/tests/test_todos.py", TESTS)
    commit_file(app_repo, "backend/app/todos.py", "x\n")
    with pytest.raises(record.JobError, match="backend/app/todos.py"):
        job.complete(app_repo, "0001-todo-list", "tests")


def test_tests_must_name_every_criterion(app_repo: Path) -> None:
    start(app_repo)
    commit_file(app_repo, "docs/plans/0001-todo-list.md", PLAN)
    job.complete(app_repo, "0001-todo-list", "plan")
    commit_file(app_repo, "backend/tests/test_todos.py", "def test_ac1():\n    pass  # AC1\n")
    with pytest.raises(record.JobError, match="AC2"):
        job.complete(app_repo, "0001-todo-list", "tests")


def test_builder_may_not_change_tests(app_repo: Path) -> None:
    start(app_repo)
    commit_file(app_repo, "docs/plans/0001-todo-list.md", PLAN)
    job.complete(app_repo, "0001-todo-list", "plan")
    commit_file(app_repo, "backend/tests/test_todos.py", TESTS)
    job.complete(app_repo, "0001-todo-list", "tests")
    commit_file(app_repo, "backend/tests/test_todos.py", TESTS + "# weakened\n")
    with pytest.raises(record.JobError, match="may not change tests"):
        job.complete(app_repo, "0001-todo-list", "build:db")


def test_full_run_to_done(app_repo: Path) -> None:
    run_to_gate(app_repo)
    assert gate.run(app_repo, "0001-todo-list")["passed"]
    assert job.next_action(app_repo, "0001-todo-list")["action"] == "review"
    for reviewer in ("code-reviewer", "security-reviewer", "ui-reviewer"):
        write_review(app_repo, reviewer, "pass")
    assert job.complete(app_repo, "0001-todo-list", "review")["stage"] == "finish"
    result = finish.run(app_repo, "0001-todo-list")
    assert result["job"]["status"] == "done" and result["retro"] is False
    body = Path(result["pr_body"]).read_text()
    assert "| AC1 | `backend/tests/test_todos.py` |" in body
    assert "## Why\nKeep a list of todos." in body and "chore(factory)" not in body
    assert "| `true` | - | passed |" in body
    manifest = json.loads((app_repo / "factory.json").read_text())
    assert manifest["specs"][0]["id"] == "0001-todo-list"
    assert git(app_repo, "status", "--porcelain") == ""


def test_failed_review_goes_back_to_fix_then_gate(app_repo: Path) -> None:
    run_to_gate(app_repo)
    gate.run(app_repo, "0001-todo-list")
    write_review(app_repo, "code-reviewer", "fail-tests")
    write_review(app_repo, "security-reviewer", "pass")
    write_review(app_repo, "ui-reviewer", "pass")
    after = job.complete(app_repo, "0001-todo-list", "review")
    assert (after["stage"], after["queue"]) == ("fix-tests", ["fix", "gate", "review", "finish"])
    assert after["review_round"] == 2
    brief = job.next_action(app_repo, "0001-todo-list")
    text = (app_repo / ".factory/jobs/0001-todo-list/brief-test-writer.md").read_text()
    assert brief["agent"] == "test-writer" and "code-reviewer-r1.md" in text


def test_review_round_cap_blocks(app_repo: Path) -> None:
    run_to_gate(app_repo)
    gate.run(app_repo, "0001-todo-list")
    for round_ in (1, 2):
        for reviewer in ("code-reviewer", "security-reviewer", "ui-reviewer"):
            write_review(app_repo, reviewer, "fail", round_)
        current = job.complete(app_repo, "0001-todo-list", "review")
        if round_ == 1:
            commit_file(app_repo, "backend/app/todos.py", "fixed\n")
            job.complete(app_repo, "0001-todo-list", "fix")
            gate.run(app_repo, "0001-todo-list")
    assert current["status"] == "blocked"
    assert job.next_action(app_repo, "0001-todo-list")["action"] == "human"


def test_review_needs_a_verdict_from_every_reviewer(app_repo: Path) -> None:
    run_to_gate(app_repo)
    gate.run(app_repo, "0001-todo-list")
    write_review(app_repo, "code-reviewer", "pass")
    with pytest.raises(record.JobError, match="security-reviewer"):
        job.complete(app_repo, "0001-todo-list", "review")


def test_edited_spec_blocks_until_reapproved(app_repo: Path) -> None:
    start(app_repo)
    commit_file(app_repo, str(SPEC), spec_text(title="Todo list v2"))
    assert job.next_action(app_repo, "0001-todo-list")["action"] == "human"
    again = job.reapprove(app_repo, "0001-todo-list")
    assert (again["status"], again["stage"]) == ("running", "plan")


def test_resume_records_the_answer_for_later_briefs(app_repo: Path) -> None:
    start(app_repo)
    job.block(app_repo, "0001-todo-list", "BLOCKED: which sort order?")
    job.resume(app_repo, "0001-todo-list", "Newest first.")
    job.next_action(app_repo, "0001-todo-list")
    assert (
        "Newest first." in (app_repo / ".factory/jobs/0001-todo-list/brief-planner.md").read_text()
    )


def test_an_answer_is_spent_once_its_stage_completes(app_repo: Path) -> None:
    """The deadlock this prevents: an answer that unblocked a stage kept being
    presented as outstanding work on every later pass, until an agent refused it."""
    start(app_repo)
    job.block(app_repo, "0001-todo-list", "BLOCKED: which sort order?")
    job.resume(app_repo, "0001-todo-list", "Newest first.")
    brief = app_repo / ".factory/jobs/0001-todo-list/brief-planner.md"

    job.next_action(app_repo, "0001-todo-list")
    assert "(plan) Newest first." in brief.read_text()

    commit_file(app_repo, "docs/plans/0001-todo-list.md", PLAN)
    job.complete(app_repo, "0001-todo-list", "plan")
    job.reapprove(app_repo, "0001-todo-list")
    job.next_action(app_repo, "0001-todo-list")
    assert "Newest first." not in brief.read_text()


def test_an_answer_survives_a_rewind_before_its_stage_runs(app_repo: Path) -> None:
    start(app_repo)
    job.block(app_repo, "0001-todo-list", "BLOCKED: which sort order?")
    job.resume(app_repo, "0001-todo-list", "Newest first.")
    job.reapprove(app_repo, "0001-todo-list")
    job.next_action(app_repo, "0001-todo-list")
    assert (
        "Newest first." in (app_repo / ".factory/jobs/0001-todo-list/brief-planner.md").read_text()
    )


def test_the_pull_request_body_keeps_every_answer(app_repo: Path) -> None:
    start(app_repo)
    job.block(app_repo, "0001-todo-list", "BLOCKED: which sort order?")
    job.resume(app_repo, "0001-todo-list", "Newest first.")
    commit_file(app_repo, "docs/plans/0001-todo-list.md", PLAN)
    job.complete(app_repo, "0001-todo-list", "plan")
    loaded = job.load(app_repo, "0001-todo-list")
    assert [record.note_text(n) for n in loaded["notes"]] == ["Newest first."]
    assert record.note_stage(loaded["notes"][0]) == "plan"


def test_a_note_from_an_older_job_file_still_renders(app_repo: Path) -> None:
    start(app_repo)
    loaded = job.load(app_repo, "0001-todo-list")
    loaded["notes"] = ["a plain string, written before notes carried a stage"]
    job.save(app_repo, loaded)
    job.next_action(app_repo, "0001-todo-list")
    brief = (app_repo / ".factory/jobs/0001-todo-list/brief-planner.md").read_text()
    assert "(earlier) a plain string" in brief


def test_job_files_stay_out_of_git(app_repo: Path) -> None:
    start(app_repo)
    assert git(app_repo, "status", "--porcelain", "--ignored").count(".factory") == 1
    assert git(app_repo, "status", "--porcelain") == ""


def test_tests_from_an_earlier_spec_do_not_cover_this_one(app_repo: Path) -> None:
    commit_file(app_repo, "backend/tests/test_old.py", "def test_ac1(): ...\ndef test_ac2(): ...\n")
    start(app_repo)
    commit_file(app_repo, "docs/plans/0001-todo-list.md", PLAN)
    job.complete(app_repo, "0001-todo-list", "plan")
    with pytest.raises(record.JobError, match="no test this job added names these criteria: AC1"):
        job.complete(app_repo, "0001-todo-list", "tests")


def test_the_pull_request_lists_only_this_jobs_tests(app_repo: Path) -> None:
    commit_file(app_repo, "backend/tests/test_old.py", "def test_ac1(): ...\n")
    run_to_gate(app_repo)
    coverage = checks.criteria_tests(app_repo, job.load(app_repo, "0001-todo-list"))
    assert coverage == {
        "AC1": ["backend/tests/test_todos.py"],
        "AC2": ["backend/tests/test_todos.py"],
    }


def to_build(root: Path) -> None:
    start(root)
    commit_file(root, "docs/plans/0001-todo-list.md", PLAN)
    job.complete(root, "0001-todo-list", "plan")
    commit_file(root, "backend/tests/test_todos.py", TESTS)
    job.complete(root, "0001-todo-list", "tests")


def test_a_build_stage_may_not_change_another_layer(app_repo: Path) -> None:
    to_build(app_repo)
    commit_file(app_repo, "frontend/app/page.tsx", "export default 1\n")
    with pytest.raises(record.JobError, match="build:db may only change the db layer.*frontend"):
        job.complete(app_repo, "0001-todo-list", "build:db")


def test_a_build_stage_may_regenerate_the_api_client(app_repo: Path) -> None:
    to_build(app_repo)
    commit_file(app_repo, "db/migrations/V002__todo.sql", "x\n")
    job.complete(app_repo, "0001-todo-list", "build:db")
    commit_file(app_repo, "backend/app/todos.py", "x\n")
    commit_file(app_repo, "frontend/lib/api/schema.d.ts", "export {}\n")
    assert job.complete(app_repo, "0001-todo-list", "build:api")["stage"] == "build:web"


def test_only_the_last_line_is_the_verdict() -> None:
    assert checks.verdict_of("# Review\nUse 'Verdict: pass' when...\n\nVerdict: fail\n\n") == "fail"
    assert checks.verdict_of("# Review\nVerdict: pass\n## Notes\nlooks fine\n") is None
    assert checks.verdict_of("Verdict: FAIL-TESTS") == "fail-tests"


def test_a_second_review_reads_the_fix_not_the_whole_job(app_repo: Path) -> None:
    run_to_gate(app_repo)
    gate.run(app_repo, "0001-todo-list")
    first = job.next_action(app_repo, "0001-todo-list")
    brief = app_repo / ".factory/jobs/0001-todo-list/brief-code-reviewer.md"
    assert first["round"] == 1 and "Since your last review" not in brief.read_text()
    for reviewer in ("code-reviewer", "security-reviewer", "ui-reviewer"):
        write_review(app_repo, reviewer, "fail" if reviewer == "code-reviewer" else "pass")
    reviewed = git(app_repo, "rev-parse", "HEAD").strip()
    job.complete(app_repo, "0001-todo-list", "review")
    commit_file(app_repo, "backend/app/todos.py", "fixed\n")
    job.complete(app_repo, "0001-todo-list", "fix")
    gate.run(app_repo, "0001-todo-list")
    assert job.next_action(app_repo, "0001-todo-list")["round"] == 2
    text = brief.read_text()
    assert "## Since your last review" in text
    assert f"git diff {reviewed}..HEAD" in text and "code-reviewer-r1.md" in text


def test_a_note_reaches_the_next_agent(app_repo: Path) -> None:
    start(app_repo)
    job.note(app_repo, "0001-todo-list", "Keep the list sorted by due date.")
    commit_file(app_repo, "docs/plans/0001-todo-list.md", PLAN)
    job.complete(app_repo, "0001-todo-list", "plan")
    job.next_action(app_repo, "0001-todo-list")
    brief = (app_repo / ".factory/jobs/0001-todo-list/brief-test-writer.md").read_text()
    assert "(tests) Keep the list sorted by due date." in brief


def test_an_abandoned_job_stops_for_good(app_repo: Path) -> None:
    start(app_repo)
    job.abandon(app_repo, "0001-todo-list", "wrong idea")
    assert job.next_action(app_repo, "0001-todo-list") == {
        "action": "abandoned",
        "job": "0001-todo-list",
        "reason": "wrong idea",
    }
    with pytest.raises(record.JobError, match="abandoned"):
        job.note(app_repo, "0001-todo-list", "too late")


def plan_waiting_for_approval(root: Path) -> dict:
    """A job stopped after its plan, in an app that sets approve_plan."""
    settings = json.loads((root / "factory.json").read_text())
    settings.setdefault("factory", {})["approve_plan"] = True
    commit_file(root, "factory.json", json.dumps(settings))
    start(root)
    commit_file(root, "docs/plans/0001-todo-list.md", PLAN)
    return job.complete(root, "0001-todo-list", "plan")


def test_approve_plan_stops_the_job_after_the_plan(app_repo: Path) -> None:
    after = plan_waiting_for_approval(app_repo)
    assert after["status"] == "blocked" and "plan is ready" in after["blocked_reason"]
    resumed = job.resume(app_repo, "0001-todo-list", "approved; keep it small")
    assert (resumed["status"], resumed["stage"]) == ("running", "tests")


def test_a_docstring_names_a_criterion_as_the_template_asks(app_repo: Path) -> None:
    start(app_repo)
    commit_file(app_repo, "docs/plans/0001-todo-list.md", PLAN)
    job.complete(app_repo, "0001-todo-list", "plan")
    tests = (
        'def test_todo_created_when_title_given_returns_201():\n    """AC1: create."""\n\n\n'
        'def test_todo_deleted_when_id_known_returns_204():\n    """AC2: delete."""\n'
    )
    commit_file(app_repo, "backend/tests/test_todos.py", tests)
    assert job.complete(app_repo, "0001-todo-list", "tests")["stage"] == "build:db"


def test_a_plan_sent_back_is_reworked_then_waits_again(app_repo: Path) -> None:
    plan_waiting_for_approval(app_repo)
    sent_back = job.revise(app_repo, "0001-todo-list", "Use soft deletes.")
    assert (sent_back["status"], sent_back["stage"]) == ("running", "plan")
    assert sent_back["queue"] == job.routing.stages(("db", "api", "web"))[1:]
    assert job.next_action(app_repo, "0001-todo-list")["agent"] == "planner"
    brief = (app_repo / ".factory/jobs/0001-todo-list/brief-planner.md").read_text()
    assert "Use soft deletes." in brief and "Edit the plan" in brief
    with pytest.raises(record.JobError, match="is the same"):
        job.complete(app_repo, "0001-todo-list", "plan")
    commit_file(app_repo, "docs/plans/0001-todo-list.md", "Soft deletes.\n" + PLAN)
    again = job.complete(app_repo, "0001-todo-list", "plan")
    assert (again["status"], again["plan_review"]) == ("blocked", "waiting")
    approved = job.resume(app_repo, "0001-todo-list", "good")
    assert (approved["stage"], approved["plan_review"]) == ("tests", None)


def test_a_planner_question_while_revising_keeps_the_revision(app_repo: Path) -> None:
    plan_waiting_for_approval(app_repo)
    job.revise(app_repo, "0001-todo-list", "Use soft deletes.")
    job.block(app_repo, "0001-todo-list", "BLOCKED: for how long?")
    assert job.resume(app_repo, "0001-todo-list", "30 days")["plan_review"] == "revise"


def test_revise_needs_a_waiting_plan_and_a_change(app_repo: Path) -> None:
    start(app_repo)
    job.block(app_repo, "0001-todo-list", "which order?")
    with pytest.raises(record.JobError, match="no plan is waiting"):
        job.revise(app_repo, "0001-todo-list", "x")


def test_revise_refuses_an_empty_change(app_repo: Path) -> None:
    plan_waiting_for_approval(app_repo)
    with pytest.raises(record.JobError, match="say what to change"):
        job.revise(app_repo, "0001-todo-list", " ")


def test_a_bad_setting_stops_the_plan_before_it_moves_on(app_repo: Path) -> None:
    start(app_repo)
    commit_file(app_repo, "docs/plans/0001-todo-list.md", PLAN)
    manifest = {"name": "todo", "layers": ["api"], "factory": {"aprove_plan": True}}
    commit_file(app_repo, "factory.json", json.dumps(manifest))
    with pytest.raises(config.ConfigError, match="approve_plan"):
        job.complete(app_repo, "0001-todo-list", "plan")
    assert job.load(app_repo, "0001-todo-list")["stage"] == "plan"
