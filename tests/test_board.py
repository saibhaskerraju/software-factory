"""The live board shows job files and answers through the job module; it trusts only its URL."""

import json
import shlex
import subprocess
import threading
import urllib.error
import urllib.request
from collections.abc import Iterator
from pathlib import Path

import pytest

from factory import board, floor, job, record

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


def post(server: board.BoardServer, path: str, text: str, token: str) -> tuple[int, dict]:
    request = urllib.request.Request(
        f"http://127.0.0.1:{server.server_port}{path}",
        data=json.dumps({"text": text}).encode(),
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


def test_state_shows_each_job_with_its_limits_and_activity(app_repo: Path) -> None:
    job.start(app_repo, app_repo / SPEC)
    log = record.job_dir(app_repo, JOB) / "activity.jsonl"
    log.write_text(json.dumps({"agent": "planner", "tool": "Read", "target": "x"}) + "\n")
    shown = board.state(app_repo)
    assert shown["app"] == "todo"
    first = shown["jobs"][0]
    assert (first["stage"], first["limits"]) == ("plan", {"gate": 3, "review": 2})
    assert first["activity"][0]["agent"] == "planner" and first["gate_log"] is None


def test_version_changes_when_a_job_file_changes(app_repo: Path) -> None:
    job.start(app_repo, app_repo / SPEC)
    before = board.version(app_repo)
    job.note(app_repo, JOB, "hello")
    assert board.version(app_repo) != before


def test_every_place_a_job_can_be_is_on_the_floor() -> None:
    layout = floor.anchors()
    assert set(layout["route"]) <= set(layout["places"])
    assert {"fix", "fix-tests", "done", "you", "guard"} <= set(layout["places"])
    assert 'id="live"' in floor.factory_floor(live=True)
    assert 'id="live"' not in floor.factory_floor()


def test_the_page_needs_the_token(server: board.BoardServer) -> None:
    assert fetch(server, "/api/state")[0] == 403
    status, body = fetch(server, f"/api/state?token={server.token}")
    assert status == 200 and json.loads(body)["jobs"][0]["id"] == JOB
    assert fetch(server, "/board.js")[0] == 200


def test_another_host_name_is_refused(server: board.BoardServer) -> None:
    status, _ = fetch(server, f"/api/state?token={server.token}", Host="evil.example")
    assert status == 403


def test_buttons_need_the_token_in_a_header(server: board.BoardServer) -> None:
    assert post(server, f"/api/jobs/{JOB}/note?token={server.token}", "hi", "")[0] == 403
    status, result = post(server, f"/api/jobs/{JOB}/note", "Use soft deletes.", server.token)
    assert status == 200 and result["id"] == JOB
    assert job.load(server.root, JOB)["notes"][0]["text"] == "Use soft deletes."


def test_a_refused_button_says_why(server: board.BoardServer) -> None:
    status, result = post(server, f"/api/jobs/{JOB}/resume", "go on", server.token)
    assert status == 409 and result == {"error": "job is not blocked"}


def test_waiting_returns_once_a_person_answers(app_repo: Path) -> None:
    job.start(app_repo, app_repo / SPEC)
    job.block(app_repo, JOB, "which colour?")
    answer = threading.Timer(0.3, job.resume, (app_repo, JOB, "blue"))
    answer.start()
    assert job.wait_for_person(app_repo, JOB, seconds=5, poll=0.05)["status"] == "running"


def test_tail_reads_only_the_end_of_a_long_log(tmp_path: Path) -> None:
    log = tmp_path / "check-1.log"
    log.write_text("".join(f"line {n} {'x' * 100}\n" for n in range(5000)))
    lines = board.tail(log)
    assert len(lines) == board.TAIL
    assert lines[-1].startswith("line 4999 ")
    log.write_text("only\ntwo\n")
    assert board.tail(log) == ["only", "two"]


def test_own_window_command_starts_a_board(app_repo: Path) -> None:
    command = board.own_window(app_repo, windows=False)
    assert board.own_window(app_repo, windows=True) == f"& {command}"
    with subprocess.Popen(shlex.split(command), stdout=subprocess.PIPE, text=True) as running:
        assert running.stdout is not None
        assert "token=" in json.loads(running.stdout.readline())["url"]
        running.terminate()
