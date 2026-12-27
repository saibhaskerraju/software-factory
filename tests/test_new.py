"""Creating an app from the template, with gh replaced by a local clone."""

from pathlib import Path

import pytest

from conftest import commit_file, git, spec_text
from factory import new

INIT = """import json, sys
name, layers = sys.argv[1], sys.argv[3].split(",")
open("factory.json", "w").write(json.dumps({"name": name, "layers": layers, "specs": []}))
"""


@pytest.fixture
def template(tmp_path: Path) -> Path:
    root = tmp_path / "template"
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    git(root, "config", "user.email", "factory@example.com")
    git(root, "config", "user.name", "Factory Test")
    commit_file(root, "scripts/init.py", INIT)
    bare = tmp_path / "remote.git"
    git(tmp_path, "clone", "-q", "--bare", str(root), str(bare))
    return bare


def fake_gh(remote: Path, calls: list[tuple[str, ...]]):
    real = new._run

    def run(cwd: Path, *args: str) -> str:
        if args[0] == "task":
            calls.append(args)
            return ""
        if args[0] == "gh":
            calls.append(args[4:5])
            target = args[3].split("/")[1]
            real(cwd, "git", "clone", "-q", str(remote), target)
            for key, value in (
                ("user.email", "factory@example.com"),
                ("user.name", "Factory Test"),
            ):
                real(cwd / target, "git", "config", key, value)
            return ""
        return real(cwd, *args)

    return run


def test_creates_inits_and_commits_the_spec(tmp_path: Path, template: Path, monkeypatch) -> None:
    calls: list[tuple[str, ...]] = []
    monkeypatch.setattr(new, "_run", fake_gh(template, calls))
    inbox = tmp_path / "inbox/todo/0001-todo-list"
    inbox.mkdir(parents=True)
    (inbox / "spec.md").write_text(spec_text("db, api"))
    (inbox / "egm").mkdir()
    (inbox / "egm/review.md").write_text("notes\n")
    workdir = tmp_path / "apps"
    workdir.mkdir()
    app = new.create(inbox / "spec.md", "someone", workdir)
    assert (app / "docs/specs/0001-todo-list/egm/review.md").exists()
    assert '"layers": ["db", "api"]' in (app / "factory.json").read_text()
    assert git(app, "status", "--porcelain") == ""
    assert "origin/main" in git(app, "branch", "-r")
    assert calls == [("--public",), ("task", "contract:update")]


def test_a_private_app_only_when_asked(tmp_path: Path, template: Path, monkeypatch) -> None:
    calls: list[tuple[str, ...]] = []
    monkeypatch.setattr(new, "_run", fake_gh(template, calls))
    spec = tmp_path / "inbox/spec.md"
    spec.parent.mkdir()
    spec.write_text(spec_text("web"))
    workdir = tmp_path / "apps"
    workdir.mkdir()
    new.create(spec, "someone", workdir, private=True)
    assert calls == [("--private",)]


def test_refuses_a_draft_spec(tmp_path: Path) -> None:
    path = tmp_path / "spec.md"
    path.write_text(spec_text(status="draft"))
    with pytest.raises(Exception, match="not approved"):
        new.create(path, "someone", tmp_path)


def test_refuses_to_start_an_app_with_a_fix(tmp_path: Path) -> None:
    path = tmp_path / "spec.md"
    path.write_text(spec_text(status="approved\ntype: fix"))
    with pytest.raises(new.NewAppError, match="starts with a feature"):
        new.create(path, "someone", tmp_path)
