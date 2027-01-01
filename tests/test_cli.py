"""factoryctl prints JSON and turns refusals into exit code 1."""

import json
import subprocess
import sys
from pathlib import Path

from conftest import spec_text
from factory import cli, lessons

FACTORYCTL = Path(__file__).resolve().parent.parent / "plugin/factoryctl.py"


def run(root: Path, *args: str) -> tuple[int, dict]:
    result = subprocess.run(
        [sys.executable, str(FACTORYCTL), "--root", str(root), *args],
        capture_output=True,
        text=True,
        check=False,
    )
    return result.returncode, json.loads(result.stdout)


def test_start_next_and_status(app_repo: Path) -> None:
    code, started = run(app_repo, "start", "docs/specs/0001-todo-list/spec.md")
    assert code == 0 and started["stage"] == "plan"
    assert run(app_repo, "next", "0001-todo-list")[1]["agent"] == "planner"
    assert run(app_repo, "status")[1]["jobs"][0]["stage"] == "plan"


def test_refusal_is_json_and_exit_1(app_repo: Path) -> None:
    assert run(app_repo, "next", "9999-missing") == (
        1,
        {"error": "no job 9999-missing; start it with: factoryctl start <spec>"},
    )


def test_check_spec(app_repo: Path) -> None:
    code, summary = run(app_repo, "check-spec", str(app_repo / "docs/specs/0001-todo-list/spec.md"))
    assert code == 0 and summary["criteria"] == ["AC1", "AC2"]


def test_lessons_count_repeats_and_reach_matching_agents(app_repo: Path) -> None:
    for _ in range(3):
        cli.main(
            [
                "--root",
                str(app_repo),
                "lesson",
                "add",
                "Use Page[T] for lists.",
                "--agents",
                "builder",
                "--layers",
                "api",
            ]
        )
    assert lessons.for_agent(app_repo, "builder", ("api",)) == ["L1: Use Page[T] for lists."]
    assert lessons.for_agent(app_repo, "builder", ("web",)) == []
    assert lessons.for_agent(app_repo, "planner", ("api",)) == []
    assert [item["id"] for item in lessons.to_promote(app_repo)] == ["L1"]


def test_spec_save_files_a_draft(tmp_path: Path) -> None:
    draft = json.loads(
        subprocess.run(
            [sys.executable, str(FACTORYCTL), "--root", str(tmp_path), "spec-draft-path"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    )["path"]
    Path(draft).write_text(spec_text().replace("status: approved\n", "screens: none\n"))
    code, saved = run(tmp_path, "spec-save", "--slug", "todo-list")
    assert code == 0 and saved["path"] == "inbox/todo/0001-todo-list/spec.md"
    code, checked = run(tmp_path, "check-spec", "--draft", saved["path"])
    assert code == 0 and checked["open_questions"] == ""
    assert run(tmp_path, "check-spec", saved["path"])[0] == 1


def test_lesson_seen_counts_or_refuses(app_repo: Path) -> None:
    run(app_repo, "lesson", "add", "Use Page[T] for lists.")
    code, seen = run(app_repo, "lesson", "seen", "L1")
    assert code == 0 and seen["count"] == 2
    code, refused = run(app_repo, "lesson", "seen", "L7")
    assert code == 1 and "no lesson L7" in refused["error"]


def test_job_results_print_a_short_summary(app_repo: Path) -> None:
    _, started = run(app_repo, "start", "docs/specs/0001-todo-list/spec.md")
    assert set(started) == set(cli.JOB_SUMMARY) and started["branch"] == "factory/0001-todo-list"
    assert "events" in run(app_repo, "show", "0001-todo-list")[1]


def test_a_job_under_a_key_is_summarised_too() -> None:
    record = {"id": "x", "stage": "fix", "events": [{"at": "now"}], "notes": []}
    out = cli.compact({"passed": False, "report": "r.md", "job": record})
    assert isinstance(out, dict)
    assert out["report"] == "r.md" and "events" not in out["job"] and out["job"]["stage"] == "fix"
