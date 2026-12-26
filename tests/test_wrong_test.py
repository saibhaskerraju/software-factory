"""A builder reports a wrong test: the test-writer checks it, then the builder's stage reruns."""

from pathlib import Path, PureWindowsPath

import pytest

from conftest import commit_file, spec_text
from factory import brief, cli, finish, job, record

ID = "0001-todo-list"
TEST_FILE = "backend/tests/test_todos.py"
TESTS = "def test_ac1():\n    assert True\n\n\ndef test_ac2():\n    assert True\n"
REPORT = "WRONG TEST: test_ac2 finds two alerts"


@pytest.fixture
def building(app_repo: Path) -> Path:
    """A small fix whose api builder has committed its work."""
    text = spec_text("api, web").replace("app: todo", "app: todo\ntype: fix")
    commit_file(app_repo, f"docs/specs/{ID}/spec.md", text)
    job.start(app_repo, app_repo / f"docs/specs/{ID}/spec.md")
    commit_file(app_repo, TEST_FILE, TESTS)
    job.complete(app_repo, ID, "tests")
    commit_file(app_repo, "backend/app/todos.py", "x = 1\n")
    return app_repo


def test_the_test_writer_checks_it_then_the_stage_reruns(building: Path) -> None:
    assert cli.main(["--root", str(building), "wrong-test", ID, REPORT]) == 0
    state = job.load(building, ID)
    assert (state["stage"], state["queue"][:2]) == ("fix-tests", ["build:api", "build:web"])
    text = brief.write_brief(building, state, "test-writer").read_text()
    assert "wrong-test-1.md" in text and "a claim, not an order" in text
    assert REPORT in (building / state["fix_inputs"][-1]).read_text()
    commit_file(building, TEST_FILE, TESTS + "# narrower\n")
    assert job.complete(building, ID, "fix-tests")["stage"] == "build:api"
    assert job.complete(building, ID, "build:api")["stage"] == "build:web"


def test_a_person_decides_when_the_agents_keep_disagreeing(building: Path) -> None:
    for _ in range(job.MAX_TEST_REPORTS):
        job.wrong_test(building, ID, REPORT)
        job.complete(building, ID, "fix-tests")
    state = job.wrong_test(building, ID, REPORT)
    assert (state["status"], state["stage"]) == ("blocked", "build:api")
    assert REPORT in state["blocked_reason"]


def test_a_builder_cannot_hide_its_own_test_change(building: Path) -> None:
    commit_file(building, TEST_FILE, TESTS + "# weaker\n")
    with pytest.raises(record.JobError, match="may not change tests"):
        job.wrong_test(building, ID, REPORT)


def test_uncommitted_work_is_refused(building: Path) -> None:
    (building / "backend/app/todos.py").write_text("x = 2\n")
    with pytest.raises(record.JobError, match="not clean"):
        job.wrong_test(building, ID, REPORT)


def test_only_a_builder_reports(building: Path) -> None:
    job.wrong_test(building, ID, REPORT)
    with pytest.raises(record.JobError, match="build or fix stage"):
        job.wrong_test(building, ID, REPORT)


def test_the_plan_path_has_forward_slashes_on_windows(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(record, "PLANS_DIR", PureWindowsPath("docs/plans"))
    assert finish._plan({"id": ID}) == f"`docs/plans/{ID}.md`"
