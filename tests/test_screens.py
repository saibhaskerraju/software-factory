"""Where a spec's screen designs are."""

from pathlib import Path

import pytest

from conftest import commit_file, spec_text
from factory import job, screens, spec

PICTURE = "- Picture: screens/01-list.png"
FIGMA = "- Figma: https://www.figma.com/design/abc/App?node-id=1-2"


def write(folder: Path, source: str | None, line: str = "", *pictures: str) -> Path:
    """An approved spec with a design source, a line under Screens and picture files."""
    text = spec_text().replace("A list page.", f"### 1. List\n{line}\n- Route: /")
    if source:
        text = text.replace("app: todo", f"app: todo\nscreens: {source}")
    for name in pictures:
        (folder / "screens").mkdir(exist_ok=True)
        (folder / "screens" / name).write_bytes(b"x")
    (folder / "spec.md").write_text(text)
    return folder / "spec.md"


@pytest.mark.parametrize(
    ("source", "line", "pictures"),
    [
        (None, "", ()),
        ("none", "", ()),
        ("local", PICTURE, ("01-list.png",)),
        ("local", "- Picture: `screens/01-list.png`", ("01-list.png",)),
        ("figma", FIGMA, ()),
        ("figma", f"{FIGMA}\n{PICTURE}", ("01-list.png",)),
    ],
)
def test_accepts(tmp_path: Path, source: str | None, line: str, pictures: tuple) -> None:
    screens.check(write(tmp_path, source, line, *pictures))


@pytest.mark.parametrize(
    ("source", "line", "message"),
    [
        ("sketch", "", "must be one of"),
        ("local", "", "needs a '- Picture"),
        ("local", f"<!-- {PICTURE} -->", "needs a '- Picture"),
        ("local", PICTURE, "01-list.png. Add them"),
        ("none", PICTURE, "01-list.png. Add them"),
        ("local", "- Picture: ../../secret.png", "secret.png. Add them"),
        ("figma", "", "needs a '- Figma"),
    ],
)
def test_refuses(tmp_path: Path, source: str, line: str, message: str) -> None:
    with pytest.raises(spec.SpecError, match=message):
        screens.check(write(tmp_path, source, line))


def test_a_job_does_not_start_when_a_picture_is_missing(app_repo: Path) -> None:
    path = write(app_repo / "docs/specs/0001-todo-list", "local", PICTURE)
    commit_file(app_repo, "note.txt", "x")
    with pytest.raises(spec.SpecError, match="Add them"):
        job.start(app_repo, path)
