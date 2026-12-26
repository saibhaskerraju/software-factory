"""New tests are formatted before a builder sees them, and a person can keep a change."""

import shutil
from pathlib import Path

import pytest

from conftest import commit_file, git, spec_text
from factory import brief, cli, formatting, job, record

ID = "0001-todo-list"
TEST_FILE = "backend/tests/test_todos.py"
WEB_TEST = "frontend/e2e/todos.spec.ts"
TESTS = "def test_ac1():\n    assert True\n\n\ndef test_ac2():\n    assert True\n"


@pytest.fixture
def formatter(app_repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A stand-in for pre-commit: its prettier hook drops double spaces from each file."""
    folder = tmp_path / "bin"
    folder.mkdir()
    script = folder / "pre-commit"
    script.write_text(
        '#!/bin/sh\n[ "$2" = prettier ] || exit 0\nshift 3\nsed -i "s/  */ /g" "$@"\nexit 1\n'
    )
    script.chmod(0o755)
    monkeypatch.setenv("PATH", f"{folder}:/usr/bin:/bin")
    commit_file(app_repo, formatting.CONFIG, "repos: []\n")
    return script


def start_fix(root: Path) -> None:
    text = spec_text("api, web").replace("app: todo", "app: todo\ntype: fix")
    commit_file(root, f"docs/specs/{ID}/spec.md", text)
    job.start(root, root / f"docs/specs/{ID}/spec.md")


def blocked_builder(root: Path) -> None:
    """The api builder committed a change to a web test, and the factory refused it."""
    start_fix(root)
    commit_file(root, TEST_FILE, TESTS)
    commit_file(root, WEB_TEST, "// AC1  AC2\n")
    job.complete(root, ID, "tests")
    commit_file(root, "backend/app/todos.py", "x = 1\n")
    commit_file(root, WEB_TEST, "// AC1 AC2\n")
    with pytest.raises(record.JobError, match="may not change tests") as refused:
        job.complete(root, ID, "build:api")
    job.block(root, ID, str(refused.value))


def test_new_tests_are_formatted_and_committed(app_repo: Path, formatter: Path) -> None:
    start_fix(app_repo)
    commit_file(app_repo, WEB_TEST, "// AC1  AC2\n")
    state = job.complete(app_repo, ID, "tests")
    assert (app_repo / WEB_TEST).read_text() == "// AC1 AC2\n"
    assert git(app_repo, "status", "--porcelain") == ""
    assert state["tests_commit"] == git(app_repo, "rev-parse", "HEAD").strip()
    commit_file(app_repo, "backend/app/todos.py", "x = 1\n")
    assert job.complete(app_repo, ID, "build:api")["stage"] == "build:web"


def test_formatted_tests_add_no_commit(app_repo: Path, formatter: Path) -> None:
    start_fix(app_repo)
    commit_file(app_repo, WEB_TEST, "// AC1 AC2\n")
    before = git(app_repo, "rev-parse", "HEAD")
    job.complete(app_repo, ID, "tests")
    assert git(app_repo, "rev-parse", "HEAD") == before


def test_a_change_of_line_endings_alone_adds_no_commit(app_repo: Path, formatter: Path) -> None:
    git(app_repo, "config", "core.autocrlf", "input")
    script = '#!/bin/sh\n[ "$2" = prettier ] || exit 0\nshift 3\nsed -i "s/$/\\r/" "$@"\n'
    formatter.write_text(script)
    commit_file(app_repo, WEB_TEST, "// AC1 AC2\n")
    before = git(app_repo, "rev-parse", "HEAD")
    assert formatting.commit_formatted(app_repo, [WEB_TEST]) is False
    assert git(app_repo, "rev-parse", "HEAD") == before


def test_works_without_pre_commit(app_repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    commit_file(app_repo, formatting.CONFIG, "repos: []\n")
    monkeypatch.setattr(shutil, "which", lambda name: None)
    assert formatting.commit_formatted(app_repo, [formatting.CONFIG]) is False


def test_a_person_can_keep_changed_tests(app_repo: Path) -> None:
    blocked_builder(app_repo)
    assert cli.main(["--root", str(app_repo), "keep-tests", ID, "formatting only"]) == 0
    state = job.load(app_repo, ID)
    assert (state["status"], state["stage"]) == ("running", "build:api")
    text = brief.write_brief(app_repo, state, "builder").read_text()
    assert "formatting only" in text and WEB_TEST in text
    assert job.complete(app_repo, ID, "build:api")["stage"] == "build:web"


def test_keeping_tests_does_not_open_them_to_the_builder(app_repo: Path) -> None:
    blocked_builder(app_repo)
    job.keep_tests(app_repo, ID, "formatting only")
    commit_file(app_repo, TEST_FILE, TESTS + "# weaker\n")
    with pytest.raises(record.JobError, match="may not change tests"):
        job.complete(app_repo, ID, "build:api")


def test_an_agent_cannot_keep_tests_while_it_works(app_repo: Path) -> None:
    start_fix(app_repo)
    with pytest.raises(record.JobError, match="no builder is blocked"):
        job.keep_tests(app_repo, ID, "mine")


def test_nothing_to_keep_is_refused(app_repo: Path) -> None:
    start_fix(app_repo)
    commit_file(app_repo, TEST_FILE, TESTS)
    job.complete(app_repo, ID, "tests")
    job.block(app_repo, ID, "help")
    with pytest.raises(record.JobError, match="no test changed"):
        job.keep_tests(app_repo, ID, "x")
