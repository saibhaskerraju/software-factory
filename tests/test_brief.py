"""What an agent reads first: the pictures of the screens."""

from pathlib import Path

import pytest

from conftest import spec_text
from factory import brief, job

ID = "0001-todo-list"
SPEC = f"docs/specs/{ID}/spec.md"
WANTED = f"docs/specs/{ID}/screens/list.png"
TAKEN = "frontend/test-results/screens/todos-ac1.png"


def add(root: Path, *files: str) -> None:
    for name in files:
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_bytes(b"x")


def text(root: Path, agent: str, stage: str, layers: str = "db, api, web") -> str:
    """The brief an agent gets at a stage of a new job."""
    if layers != "db, api, web":
        (root / SPEC).write_text(spec_text(layers))
    started = job._new_job(root, job.spec_mod.load(root / SPEC), "factory/x")
    return brief.write_brief(root, {**started, "stage": stage}, agent).read_text()


@pytest.fixture(autouse=True)
def job_folder(app_repo: Path) -> None:
    (app_repo / ".factory/jobs" / ID).mkdir(parents=True)


def test_the_ui_reviewer_gets_the_reference_images_and_the_screenshots(app_repo: Path) -> None:
    add(app_repo, WANTED, TAKEN, f"docs/specs/{ID}/screens/notes.txt")
    found = text(app_repo, "ui-reviewer", "review")
    assert f"- {WANTED}" in found and f"- {TAKEN}" in found
    assert "notes.txt" not in found


def test_reference_images_are_optional(app_repo: Path) -> None:
    add(app_repo, TAKEN)
    found = text(app_repo, "ui-reviewer", "review")
    assert "## Reference images" not in found and TAKEN in found


def test_an_app_whose_tests_take_no_screenshots_says_so(app_repo: Path) -> None:
    assert "- none: this app's `task e2e` takes none" in text(app_repo, "ui-reviewer", "review")


@pytest.mark.parametrize(
    ("agent", "stage", "listed"),
    [
        ("planner", "plan", True),
        ("builder", "build:web", True),
        ("builder", "fix", True),
        ("builder", "build:api", False),
        ("test-writer", "tests", False),
    ],
)
def test_who_sees_the_reference_images(
    app_repo: Path, agent: str, stage: str, listed: bool
) -> None:
    add(app_repo, WANTED)
    assert (WANTED in text(app_repo, agent, stage)) is listed


def test_a_job_without_a_web_layer_gets_no_pictures(app_repo: Path) -> None:
    add(app_repo, WANTED, TAKEN)
    found = text(app_repo, "planner", "plan", "api")
    assert "Reference images" not in found and "Screenshots" not in found
