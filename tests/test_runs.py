"""Run records: what a job took, kept with the app and compared between jobs."""

import json
from pathlib import Path

import pytest

from conftest import git
from factory import cli, finish, job, record, runs, version

ID = "0001-todo-list"


def make_job(id_: str = ID, build: str = "b1", **changes: object) -> dict:
    """A job that failed the gate, waited ten minutes for a person and got through."""
    steps = [
        ("00:00", "plan", "started"),
        ("02:00", "plan", "completed"),
        ("02:00", "gate", "entered"),
        ("03:00", "gate", "gate-failed"),
        ("03:00", "gate", "blocked"),
        ("08:00", "gate", "noted"),
        ("13:00", "gate", "resumed"),
        ("14:00", "gate", "gate-passed"),
        ("14:00", "review", "entered"),
        ("15:00", "review", "reviewed"),
        ("15:00", "finish", "entered"),
    ]
    events = [
        {"at": f"2026-01-01T00:{at}+00:00", "stage": s, "event": e, "detail": ""}
        for at, s, e in steps
    ]
    made = {"id": id_, "title": "Todo", "type": "feature", "layers": ["api"], "status": "done"}
    return {**made, "factory": {"version": "1", "build": build}, "events": events, **changes}


def add_usage(root: Path, job_id: str, *stages: str) -> None:
    folder = record.job_dir(root, job_id)
    folder.mkdir(parents=True, exist_ok=True)
    counts = {"input": 1000, "cached": 5000, "output": 200, "seconds": 90, "models": ["sonnet"]}
    lines = [
        json.dumps({"run": f"a{i}", "stage": stage, "agent": "builder", **counts})
        for i, stage in enumerate(stages)
    ]
    (folder / "usage.jsonl").write_text("\n".join(lines) + "\n")


def test_splits_working_time_from_waiting_for_a_person(app_repo: Path) -> None:
    run = runs.build(app_repo, make_job())
    assert (run["working_seconds"], run["waiting_seconds"]) == (300, 600)
    assert {s["stage"]: s["seconds"] for s in run["stages"]} == {
        "plan": 120,
        "gate": 120,
        "review": 60,
        "finish": 0,
    }


def test_counts_failures_from_events_not_the_counter_a_resume_resets(app_repo: Path) -> None:
    run = runs.build(app_repo, make_job(gate_failures=0))
    assert (run["gate_failures"], run["review_rounds"], run["stops"]) == (1, 1, 1)


def test_a_running_job_counts_time_up_to_now(app_repo: Path) -> None:
    assert runs.build(app_repo, make_job(status="running"))["working_seconds"] > 300


def test_says_which_stages_were_not_measured(app_repo: Path) -> None:
    add_usage(app_repo, ID, "plan")
    run = runs.build(app_repo, make_job())
    assert run["not_measured"] == ["review"]
    assert "Tokens not measured for: review." in runs.markdown(run)


def test_a_job_from_before_run_records_still_loads(app_repo: Path) -> None:
    old = make_job()
    del old["factory"], old["type"]
    run = runs.build(app_repo, old)
    assert (run["type"], run["factory"]["build"]) == ("feature", "unknown")


def test_finish_commits_the_record_and_shows_it_in_the_pull_request(app_repo: Path) -> None:
    state = job.start(app_repo, app_repo / f"docs/specs/{ID}/spec.md")
    assert state["factory"] == version.current()
    job._goto(app_repo, state, ["finish"])
    add_usage(app_repo, ID, "plan", "tests")
    body = Path(finish.run(app_repo, ID)["pr_body"]).read_text()
    assert "| tests | builder | sonnet | 1m 30s | 1,000 | 5,000 | 200 |" in body
    committed = json.loads(git(app_repo, "show", f"HEAD:docs/factory/runs/{ID}.json"))
    assert (committed["status"], committed["tokens"]["input"]) == ("done", 2000)
    assert git(app_repo, "status", "--porcelain") == ""


def test_a_committed_record_outlives_the_job_files(app_repo: Path) -> None:
    runs.write(app_repo, make_job())
    assert runs.load(app_repo, ID)["review_rounds"] == 1
    with pytest.raises(record.JobError, match="no run 0009-x"):
        runs.load(app_repo, "0009-x")


def test_compares_finished_jobs_of_one_type_and_build(app_repo: Path) -> None:
    jobs = [
        make_job("0001-a"),
        make_job("0002-b"),
        make_job("0003-c", type="fix"),
        make_job("0004-d", build="b2"),
        make_job("0005-e", status="abandoned"),
    ]
    for made in jobs:
        job.save(app_repo, made)
    add_usage(app_repo, "0001-a", "plan", "review")
    result = runs.compare(app_repo)
    assert len(result["runs"]) == 5
    averages = {(a["build"], a["type"]): a for a in result["averages"]}
    assert set(averages) == {("b1", "feature"), ("b1", "fix"), ("b2", "feature")}
    both = averages["b1", "feature"]
    assert (both["jobs"], both["gate_failures"], both["tokens"]["output"]) == (2, 1.0, 400)
    assert averages["b2", "feature"]["tokens"] is None


def test_runs_command(app_repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    job.save(app_repo, make_job())
    assert cli.main(["--root", str(app_repo), "runs"]) == 0
    assert json.loads(capsys.readouterr().out)["runs"][0]["id"] == ID
    assert cli.main(["--root", str(app_repo), "runs", ID]) == 0
    assert json.loads(capsys.readouterr().out)["stages"][0]["stage"] == "plan"


def test_build_changes_with_a_prompt_but_not_with_line_endings(tmp_path: Path) -> None:
    prompt = tmp_path / "agent.md"
    prompt.write_bytes(b"one\ntwo\n")
    first = version.build(tmp_path)
    prompt.write_bytes(b"one\r\ntwo\r\n")
    assert version.build(tmp_path) == first
    prompt.write_bytes(b"one\nthree\n")
    assert version.build(tmp_path) != first


@pytest.mark.parametrize(("total", "text"), [(45, "45s"), (200, "3m 20s"), (7500, "2h 5m")])
def test_duration(total: int, text: str) -> None:
    assert runs.duration(total) == text
