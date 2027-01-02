"""The live board shows job files and answers through the job module; it trusts only its URL."""

import json
import re
import shlex
import subprocess
import threading
import urllib.error
import urllib.request
from collections.abc import Iterator
from pathlib import Path

import pytest

from factory import board, config, job, routing

SPEC = Path("docs/specs/0001-todo-list/spec.md")
JOB = "0001-todo-list"


@pytest.fixture
def server(app_repo: Path) -> Iterator[board.BoardServer]:
    job.start(app_repo, app_repo / SPEC)
    running = board.BoardServer(app_repo, 0)
    thread = threading.Thread(target=running.serve_forever, daemon=True)
    thread.start()
    yield running
    running.shutdown()
    running.server_close()


def fetch(server: board.BoardServer, path: str, **headers: str) -> tuple[int, bytes]:
    request = urllib.request.Request(
        f"http://127.0.0.1:{server.server_port}{path}", headers=headers, method="GET"
    )
    return _open(request)


def post(
    server: board.BoardServer, path: str, text: str, token: str, track: str = ""
) -> tuple[int, dict]:
    request = urllib.request.Request(
        f"http://127.0.0.1:{server.server_port}{path}",
        data=json.dumps({"text": text, "track": track}).encode(),
        headers={"X-Factory-Token": token, "Content-Type": "application/json"},
        method="POST",
    )
    status, body = _open(request)
    return status, json.loads(body) if status != 403 else {}


def _open(request: urllib.request.Request) -> tuple[int, bytes]:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(request, timeout=5) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()


def shown(root: Path, **changes: object) -> dict:
    """What the board shows of the sample job with some of its fields changed."""
    found = {**job.load(root, JOB), **changes}
    return board.view(found, config.load(root))


def test_state_shows_the_job_and_nothing_more(app_repo: Path) -> None:
    job.start(app_repo, app_repo / SPEC)
    state = board.state(app_repo)
    assert state["app"] == "todo"
    first = state["job"]
    assert (first["title"], first["at"], first["criteria"]) == ("Todo list", "plan", 2)
    assert first["gate"] == {"failures": 0, "limit": 3} and first["question"] is None
    assert set(first) == {
        *("id", "title", "status", "layers", "reviewers"),
        *("criteria", "at", "steps", "question", "gate"),
    }


def test_an_app_without_jobs_has_none_to_show(app_repo: Path) -> None:
    assert board.state(app_repo) == {"app": "todo", "job": None}


def test_a_feature_waits_for_approval_between_plan_and_tests(app_repo: Path) -> None:
    job.start(app_repo, app_repo / SPEC)
    steps = {step["id"]: step["who"] for step in shown(app_repo)["steps"]}
    assert list(steps)[:3] == ["plan", "approve", "tests"]
    assert (steps["plan"], steps["approve"], steps["gate"]) == (
        "planner agent",
        "you",
        "factory code",
    )
    assert steps["review"] == "code-reviewer, security-reviewer, ui-reviewer"


def test_a_small_fix_has_neither_plan_nor_approval(app_repo: Path) -> None:
    job.start(app_repo, app_repo / SPEC)
    assert shown(app_repo, type="fix")["steps"][0]["id"] == "tests"


@pytest.mark.parametrize("stage", board.FIXES)
def test_a_fix_is_a_step_only_while_it_lasts(app_repo: Path, stage: str) -> None:
    job.start(app_repo, app_repo / SPEC)
    assert stage not in [step["id"] for step in shown(app_repo)["steps"]]
    ids = [step["id"] for step in shown(app_repo, stage=stage)["steps"]]
    assert ids[ids.index("gate") + 1] == stage


def test_every_stage_has_a_name_and_a_place_in_the_hall() -> None:
    stages = {*routing.stages(routing.BUILD_ORDER), *board.FIXES, "approve"}
    assert stages == set(board.STEP_NAMES)
    places = (board.STATIC / "hall.js").read_text(encoding="utf-8").split("const ORDER")[0]
    # Tests are fixed where code is.
    assert all(stage in places for stage in stages - {"fix-tests"})


def test_a_waiting_plan_is_a_question_without_terminal_commands(app_repo: Path) -> None:
    started = job.start(app_repo, app_repo / SPEC)
    job._wait_for_plan_approval(started, ["database"])
    job.save(app_repo, started)
    waiting = shown(app_repo)
    assert waiting["at"] == "approve"
    assert waiting["question"] == {
        "kind": "plan",
        "text": f"the plan is ready for you: read docs/plans/{JOB}.md. It changes: database.",
    }
    assert "Approve it with /factory:resume" in started["blocked_reason"]


def test_a_change_and_an_open_question_are_told_apart(app_repo: Path) -> None:
    started = job.start(app_repo, app_repo / SPEC)
    job._wait_for_change_approval(started, ["dependencies"])
    change = board.question(started)
    assert change is not None and change["kind"] == "change"
    assert change["text"].endswith(f"Read the diff from {started['base'][:12]}.")
    asked = shown(app_repo, status="blocked", blocked_reason="which colour?")["question"]
    assert asked == {"kind": "answer", "text": "which colour?"}


def test_the_unfinished_job_that_changed_last_is_shown() -> None:
    def made(name: str, status: str, at: str) -> dict:
        return {"id": name, "status": status, "events": [{"at": at}]}

    jobs = [made("old", "blocked", "1"), made("new", "running", "2"), made("last", "done", "3")]
    for expected in ("new", "old", "last"):
        found = board.current(jobs)
        assert found is not None and found["id"] == expected
        jobs.remove(found)
    assert board.current(jobs) is None


def test_version_changes_when_a_job_file_changes(app_repo: Path) -> None:
    job.start(app_repo, app_repo / SPEC)
    before = board.version(app_repo)
    job.note(app_repo, JOB, "hello")
    assert board.version(app_repo) != before


def test_the_page_needs_the_token(server: board.BoardServer) -> None:
    assert fetch(server, "/api/state")[0] == 403
    status, body = fetch(server, f"/api/state?token={server.token}")
    assert status == 200 and json.loads(body)["job"]["id"] == JOB
    assert fetch(server, "/")[0] == 403


def test_the_page_loads_only_files_the_board_serves(server: board.BoardServer) -> None:
    page = fetch(server, f"/?token={server.token}")[1].decode()
    used = re.findall(r'(?:src|href)="([^"]+)"', page)
    assert sorted(f"/{name}" for name in used if name != "data:,") == sorted(board.PUBLIC)
    assert all(fetch(server, path)[0] == 200 for path in board.PUBLIC)


def test_the_page_opens_on_the_view_that_was_asked_for(app_repo: Path) -> None:
    for view in board.VIEWS:
        server = board.BoardServer(app_repo, 0, view)
        server.server_close()
        assert server.url.endswith(f"&view={view}")
        assert f" {view}" in board.own_window(app_repo, view)


def test_the_steps_work_before_there_is_an_app(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(board.subprocess, "Popen", lambda *args, **kwargs: None)
    assert board.open_window(tmp_path, "guide", windows=True)["window"] is True
    shown = board.page(tmp_path)
    assert shown["job"] is None and shown["guide"]["tracks"][0]["name"] == "New app"


def test_a_tick_is_sent_and_shown(server: board.BoardServer) -> None:
    path = "/api/steps/verify"
    assert post(server, path, "done", "wrong")[0] == 403
    status, refused = post(server, path, "done", server.token)
    assert status == 409 and "reload" in refused["error"]
    status, page = post(server, path, "done", server.token, track=JOB)
    states = {s["id"]: s["state"] for g in page["guide"]["groups"] for s in g["steps"]}
    assert status == 200 and states["verify"] == "done"


def test_the_job_of_the_chosen_app_is_answered(app_repo: Path) -> None:
    """The page was opened in the factory repo, before the app existed."""
    job.start(app_repo, app_repo / SPEC)
    job.block(app_repo, JOB, "which colour?")
    home = app_repo.parent / "factory-repo"
    for app in ("todo", "other"):
        spec = home / "inbox" / app / JOB / "spec.md"
        spec.parent.mkdir(parents=True)
        spec.write_text((app_repo / SPEC).read_text())
    assert board.page(home, f"todo/{JOB}")["job"]["question"]["text"] == "which colour?"
    assert board.page(home, f"other/{JOB}")["job"] is None


def test_another_host_name_is_refused(server: board.BoardServer) -> None:
    status, _ = fetch(server, f"/api/state?token={server.token}", Host="evil.example")
    assert status == 403


def test_buttons_need_the_token_in_a_header(server: board.BoardServer) -> None:
    job.block(server.root, JOB, "which colour?")
    assert post(server, f"/api/jobs/{JOB}/resume?token={server.token}", "blue", "")[0] == 403
    status, result = post(server, f"/api/jobs/{JOB}/resume", "blue", server.token)
    assert status == 200 and result["id"] == JOB
    assert job.load(server.root, JOB)["notes"][0]["text"] == "blue"


def test_a_refused_button_says_why(server: board.BoardServer) -> None:
    status, result = post(server, f"/api/jobs/{JOB}/resume", "go on", server.token)
    assert status == 409 and result == {"error": "job is not blocked"}


def test_waiting_returns_once_a_person_answers(app_repo: Path) -> None:
    job.start(app_repo, app_repo / SPEC)
    job.block(app_repo, JOB, "which colour?")
    answer = threading.Timer(0.3, job.resume, (app_repo, JOB, "blue"))
    answer.start()
    assert job.wait_for_person(app_repo, JOB, seconds=5, poll=0.05)["status"] == "running"


def test_own_window_command_starts_a_board(app_repo: Path) -> None:
    command = board.own_window(app_repo, windows=False)
    assert board.own_window(app_repo, windows=True) == f"& {command}"
    with subprocess.Popen(shlex.split(command), stdout=subprocess.PIPE, text=True) as running:
        assert running.stdout is not None
        assert "token=" in json.loads(running.stdout.readline())["url"]
        running.terminate()


def test_windows_gets_a_window_that_outlives_the_command(app_repo: Path, monkeypatch) -> None:
    started: list[tuple[list[str], int]] = []

    def popen(command: list[str], creationflags: int) -> None:
        started.append((command, creationflags))

    monkeypatch.setattr(board.subprocess, "Popen", popen)
    assert board.open_window(app_repo, windows=True)["window"] is True
    ((command, flags),) = started
    assert command[-4:] == ["--root", str(app_repo), "board", "--browser"]
    assert flags == board.NEW_CONSOLE


def test_elsewhere_the_caller_runs_the_board(app_repo: Path, monkeypatch) -> None:
    monkeypatch.setattr(board.subprocess, "Popen", None)
    found = board.open_window(app_repo, windows=False)
    assert found == {"window": False, "own_window": board.own_window(app_repo, windows=False)}


def test_no_window_opens_outside_an_app(tmp_path: Path) -> None:
    with pytest.raises(config.ConfigError, match="not found"):
        board.open_window(tmp_path, windows=True)


def test_the_window_opens_the_page_and_speaks_to_a_person(
    app_repo: Path, monkeypatch, capsys
) -> None:
    opened: list[str] = []

    def interrupted(server: board.BoardServer) -> None:
        raise KeyboardInterrupt

    monkeypatch.setattr(board.webbrowser, "open", opened.append)
    monkeypatch.setattr(board.BoardServer, "serve_forever", interrupted)
    board.serve(app_repo, browser=True)
    (url,) = opened
    text = capsys.readouterr().out
    assert url in text and "Close this window to stop the page" in text
