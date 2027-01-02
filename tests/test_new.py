"""Creating an app from the template, with gh replaced by a local clone."""

import json
from pathlib import Path

import pytest

from conftest import commit_file, git, spec_text
from factory import new
from factory import spec as spec_mod
from factory.spec import SpecError

INIT = """import json, sys
options = dict(zip(sys.argv[2::2], sys.argv[3::2]))
manifest = {
    "name": sys.argv[1],
    "abbreviation": options["--abbr"],
    "layers": options["--layers"].split(","),
    "specs": [],
}
open("factory.json", "w").write(json.dumps(manifest))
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
    (inbox / "spec.md").write_text(spec_text("db, api", abbr="tdls", azure="later"))
    (inbox / "egm").mkdir()
    (inbox / "egm/review.md").write_text("notes\n")
    workdir = tmp_path / "apps"
    workdir.mkdir()
    app = new.create(inbox / "spec.md", "someone", workdir)
    assert (app / "docs/specs/0001-todo-list/egm/review.md").exists()
    manifest = json.loads((app / "factory.json").read_text())
    assert (manifest["abbreviation"], manifest["layers"]) == ("tdls", ["db", "api"])
    assert manifest["azure"] == "later"
    assert git(app, "status", "--porcelain") == ""
    assert "origin/main" in git(app, "branch", "-r")
    assert calls == [("--public",), ("task", "contract:update")]


@pytest.mark.parametrize("marked", [True, False])
def test_the_readme_says_what_the_app_is_for(
    tmp_path: Path, template: Path, monkeypatch, marked: bool
) -> None:
    start, end = new.GOAL if marked else ("", "")
    source = tmp_path / "template"
    old = f"# Todo\n\n{start}\n\nWhat this app is for.\n\n{end}\n\n## Features\n"
    commit_file(source, "README.md", old)
    git(source, "push", "-q", str(template), "HEAD")
    monkeypatch.setattr(new, "_run", fake_gh(template, []))
    spec = tmp_path / "inbox/spec.md"
    spec.parent.mkdir()
    spec.write_text(spec_text())
    workdir = tmp_path / "apps"
    workdir.mkdir()
    app = new.create(spec, "someone", workdir)
    readme = (app / "README.md").read_text()
    goal = spec_mod.goal(spec)
    assert goal
    expected = old.replace("What this app is for.", goal) if marked else old
    assert readme == expected
    assert git(app, "status", "--porcelain") == ""


def test_a_private_app_only_when_asked(tmp_path: Path, template: Path, monkeypatch) -> None:
    calls: list[tuple[str, ...]] = []
    monkeypatch.setattr(new, "_run", fake_gh(template, calls))
    spec = tmp_path / "inbox/spec.md"
    spec.parent.mkdir()
    spec.write_text(spec_text("web", azure="later"))
    workdir = tmp_path / "apps"
    workdir.mkdir()
    new.create(spec, "someone", workdir, private=True)
    assert calls == [("--private",)]


def test_refuses_a_draft_spec(tmp_path: Path) -> None:
    path = tmp_path / "spec.md"
    path.write_text(spec_text(status="draft"))
    with pytest.raises(Exception, match="not approved"):
        new.create(path, "someone", tmp_path)


def test_refuses_a_private_app_on_azure_before_creating_a_repo(
    tmp_path: Path, template: Path, monkeypatch
) -> None:
    calls: list[tuple[str, ...]] = []
    monkeypatch.setattr(new, "_run", fake_gh(template, calls))
    path = tmp_path / "spec.md"
    path.write_text(spec_text())
    with pytest.raises(new.NewAppError, match="a private app cannot go on Azure"):
        new.create(path, "someone", tmp_path, private=True)
    assert calls == []


@pytest.mark.parametrize("field", ["abbr: todo", "azure: yes"])
def test_refuses_an_incomplete_spec_before_creating_a_repo(
    tmp_path: Path, template: Path, monkeypatch, field: str
) -> None:
    calls: list[tuple[str, ...]] = []
    monkeypatch.setattr(new, "_run", fake_gh(template, calls))
    path = tmp_path / "spec.md"
    path.write_text(spec_text().replace(f"{field}\n", ""))
    with pytest.raises(SpecError, match=f"a new app needs '{field.partition(':')[0]}'"):
        new.create(path, "someone", tmp_path)
    assert calls == [] and not (tmp_path / "todo").exists()


def test_refuses_to_start_an_app_with_a_fix(tmp_path: Path) -> None:
    path = tmp_path / "spec.md"
    path.write_text(spec_text(status="approved\ntype: fix"))
    with pytest.raises(new.NewAppError, match="starts with a feature"):
        new.create(path, "someone", tmp_path)
