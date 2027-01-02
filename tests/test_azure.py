"""Whether an app is ready for Azure, with GitHub's answers replaced."""

import json
from pathlib import Path

import pytest

from factory import azure, cli, pulls

RUN = {"status": "completed", "conclusion": "success", "html_url": "https://github.test/run"}


@pytest.fixture
def app(tmp_path: Path) -> Path:
    manifest = {"name": "todo", "abbreviation": "todo", "layers": ["db", "api", "web"]}
    (tmp_path / "factory.json").write_text(json.dumps(manifest))
    for path in (azure.SETUP, azure.PIPELINE, azure.TEARDOWN):
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / path).write_text("")
    return tmp_path


def github(monkeypatch, variables: tuple[str, ...] = (), private=False, runs=(RUN,)) -> None:
    """Answer the three questions; anything but reading them fails."""

    def answer(root: Path, path: str, method: str = "GET", body: dict | None = None) -> str:
        assert method == "GET" and body is None
        if "/actions/variables" in path:
            return json.dumps({"variables": [{"name": name} for name in variables]})
        if "/cd.yml/runs" in path:
            return json.dumps({"workflow_runs": list(runs)})
        assert path == pulls.REPO
        return json.dumps({"private": private})

    monkeypatch.setattr(pulls, "_gh", answer)


def test_an_app_with_images_is_ready(app: Path, monkeypatch, capsys) -> None:
    github(monkeypatch, variables=("OTHER",))
    assert cli.main(["--root", str(app), "azure"]) == 0
    assert json.loads(capsys.readouterr().out) == {
        "app": "todo",
        "resource_group": "todo-dev",
        "layers": ["db", "api", "web"],
        "connected": False,
        "blockers": [],
        "can_teardown": True,
    }


def test_a_connected_app_has_nothing_left_to_do(app: Path, monkeypatch) -> None:
    github(monkeypatch, variables=("AZURE_CLIENT_ID",), runs=())
    found = azure.status(app)
    assert found["connected"] and found["blockers"] == []


@pytest.mark.parametrize(
    ("answers", "blocker"),
    [
        ({"private": True}, "the repo is private"),
        ({"runs": ()}, "no image is published yet"),
        ({"runs": ({**RUN, "status": "in_progress", "conclusion": None},)}, "still running"),
        ({"runs": ({**RUN, "conclusion": "skipped"},)}, "did not publish images"),
    ],
)
def test_says_what_is_in_the_way(app: Path, monkeypatch, answers: dict, blocker: str) -> None:
    github(monkeypatch, **answers)
    (found,) = azure.status(app)["blockers"]
    assert blocker in found


def test_an_app_from_an_older_template_cannot(app: Path) -> None:
    (app / azure.SETUP).unlink()
    (found,) = azure.status(app)["blockers"]
    assert "older template" in found
