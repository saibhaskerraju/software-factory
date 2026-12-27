"""The gate's CodeQL step, with a stand-in for docker that answers like the app's scan."""

import json
import os
from pathlib import Path

import pytest

from conftest import commit_file, git
from factory import codeql, gate, job, pulls, record
from test_job import run_to_gate

JOB = "0001-todo-list"
RUN = "compose -f compose.codeql.yml run --rm --build codeql"
FINDING = "backend/app/todos.py:1:1: app/python/httpx-only: Use httpx.AsyncClient."

DOCKER = """#!/bin/sh
echo "$*" >> "{calls}"
for folder; do :; done
echo "#7 building /app/build.py:3:4: done"
[ -f "{answers}/$folder" ] && . "{answers}/$folder"
exit 0
"""


class Docker:
    """Records the commands the gate runs and answers per folder."""

    def __init__(self, folder: Path) -> None:
        self.answers = folder / "answers"
        self.answers.mkdir(parents=True)
        self.log = folder / "calls"
        self.log.touch()
        script = folder / "docker"
        script.write_text(DOCKER.format(calls=self.log, answers=self.answers))
        script.chmod(0o755)

    def answer(self, folder: str, code: int, *lines: str) -> None:
        text = "".join(f"echo '{line}'\n" for line in lines)
        (self.answers / folder).write_text(f"{text}exit {code}\n")

    @property
    def calls(self) -> list[str]:
        return self.log.read_text().splitlines()


@pytest.fixture
def docker(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Docker:
    """A public app on GitHub, and docker on the PATH."""
    monkeypatch.setenv("PATH", str(tmp_path / "bin"), prepend=os.pathsep)
    monkeypatch.setattr(pulls, "_gh", lambda *_: '{"private": false}')
    return Docker(tmp_path / "bin")


@pytest.fixture
def scanned_app(app_repo: Path) -> Path:
    """An app that brings the scan, with a job at its gate."""
    commit_file(app_repo, "compose.codeql.yml", "services: {}\n")
    run_to_gate(app_repo)
    return app_repo


def test_scans_each_changed_folder_through_compose(scanned_app: Path, docker: Docker) -> None:
    result = gate.run(scanned_app, JOB)
    assert result["passed"] and result["job"]["stage"] == "review"
    assert docker.calls == [f"{RUN} backend", f"{RUN} frontend"]


def test_scans_only_folders_the_job_changed(app_repo: Path) -> None:
    commit_file(app_repo, "compose.codeql.yml", "services: {}\n")
    commit_file(app_repo, "backend/app/x.py", "x = 1\n")
    changed = ["backend/app/x.py", "db/migrations/V2__x.sql", "frontend/gone.ts"]
    assert codeql.folders(app_repo, changed) == ["backend"]


def test_an_app_without_the_scan_is_not_asked_about(
    app_repo: Path, docker: Docker, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(pulls, "is_private", lambda _: pytest.fail("asked GitHub"))
    run_to_gate(app_repo)
    assert gate.run(app_repo, JOB)["passed"]
    assert docker.calls == []


def test_findings_go_to_the_builder_alone(scanned_app: Path, docker: Docker) -> None:
    docker.answer("backend", 1, "codeql: scanning backend", FINDING, "error: codeql found 1")
    result = gate.run(scanned_app, JOB)
    assert (result["job"]["stage"], result["job"]["queue"][0]) == ("fix", "gate")
    report = (scanned_app / result["report"]).read_text()
    assert f"```\n{FINDING}\n```" in report and "building" not in report
    job.next_action(scanned_app, JOB)
    brief = (scanned_app / f".factory/jobs/{JOB}/brief-builder.md").read_text()
    assert result["report"] in brief


def test_the_gate_runs_whole_again_after_a_fix(scanned_app: Path, docker: Docker) -> None:
    docker.answer("backend", 1, FINDING)
    gate.run(scanned_app, JOB)
    commit_file(scanned_app, "backend/app/todos.py", "y\n")
    job.complete(scanned_app, JOB, "fix")
    docker.answer("backend", 0, "codeql: no findings")
    assert gate.run(scanned_app, JOB)["passed"]
    assert len(docker.calls) == 4


def test_the_same_findings_twice_stop_the_job(scanned_app: Path, docker: Docker) -> None:
    docker.answer("backend", 1, FINDING)
    gate.run(scanned_app, JOB)
    commit_file(scanned_app, "backend/app/other.py", "y\n")
    job.complete(scanned_app, JOB, "fix")
    docker.answer("backend", 1, FINDING.replace(":1:1:", ":9:5:"))
    assert "same way twice" in gate.run(scanned_app, JOB)["job"]["blocked_reason"]


def test_fixing_one_of_two_equal_findings_is_progress() -> None:
    twice = [FINDING, FINDING.replace(":1:1:", ":9:5:")]
    assert codeql.identity(twice) != codeql.identity([FINDING])


@pytest.mark.parametrize(
    ("code", "line"), [(1, "Cannot connect to the Docker daemon"), (2, "error: codeql failed")]
)
def test_a_broken_scan_stops_for_a_person(
    scanned_app: Path, docker: Docker, code: int, line: str
) -> None:
    docker.answer("frontend", code, line)
    result = gate.run(scanned_app, JOB)
    assert not result["passed"]
    after = result["job"]
    assert (after["status"], after["stage"], after["gate_failures"]) == ("blocked", "gate", 0)
    assert "check-codeql-frontend.log" in after["blocked_reason"]
    docker.answer("frontend", 0)
    job.resume(scanned_app, JOB, "Docker runs again")
    assert gate.run(scanned_app, JOB)["passed"]


def test_no_scan_while_another_check_fails(scanned_app: Path, docker: Docker) -> None:
    path = scanned_app / "factory.json"
    manifest = json.loads(path.read_text())
    manifest["factory"]["checks"] = ["false"]
    path.write_text(json.dumps(manifest))
    git(scanned_app, "commit", "-qam", "failing check")
    assert not gate.run(scanned_app, JOB)["passed"]
    assert docker.calls == []


def test_a_private_repo_is_not_scanned_and_the_job_says_so(
    scanned_app: Path, docker: Docker, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(pulls, "_gh", lambda *_: '{"private": true}')
    result = gate.run(scanned_app, JOB)
    assert result["passed"] and docker.calls == []
    assert result["job"]["flags"] == [
        "not-scanned-with-codeql: backend, frontend (the repo is private)"
    ]


def test_no_gate_when_github_cannot_say_who_sees_the_repo(
    scanned_app: Path, docker: Docker, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(*_: object) -> str:
        raise pulls.PullError("gh api: not signed in")

    monkeypatch.setattr(pulls, "_gh", refuse)
    with pytest.raises(pulls.PullError, match="not signed in"):
        gate.run(scanned_app, JOB)
    assert record.job_dir(scanned_app, JOB).exists() and docker.calls == []
    assert job.load(scanned_app, JOB)["status"] == "running"
