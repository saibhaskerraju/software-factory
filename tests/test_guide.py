"""The steps: what is done, whose turn it is, and what each command says."""

import json
import re
from pathlib import Path

import pytest

from conftest import spec_text
from factory import guide, job, record

ID = "0001-todo-list"
SPEC = Path(f"docs/specs/{ID}/spec.md")
ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def home(tmp_path: Path) -> Path:
    """A factory repo with nothing in its inbox."""
    root = tmp_path / "home" / "software-factory"
    root.mkdir(parents=True)
    return root


def file_spec(home: Path, app: str = "todo", **changes: str) -> Path:
    path = home / "inbox" / app / ID / "spec.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(spec_text(**changes))
    return path


def steps(root: Path, key: str = "") -> dict[str, dict]:
    return {
        step["id"]: step for group in guide.view(root, key)["groups"] for step in group["steps"]
    }


def states(root: Path, key: str = "") -> dict[str, str]:
    return {name: step["state"] for name, step in steps(root, key).items()}


def test_a_new_idea_starts_with_every_command_but_the_first_hidden(home: Path) -> None:
    shown = list(steps(home).values())
    assert shown[0]["commands"] == ["/egm:egm-brainstorm <your idea>"]
    assert shown[0]["waits_for"] == ""
    assert {step["waits_for"] for step in shown[1:]} == {"Brainstorm"}


def test_a_tick_or_a_skip_gives_the_next_step_its_turn(home: Path) -> None:
    key = guide.view(home)["track"]
    guide.tick(home, key, "brainstorm", "done")
    assert steps(home)["design"]["waits_for"] == ""
    guide.tick(home, key, "design", "skipped")
    guide.tick(home, key, "design-review", "skipped")
    assert steps(home)["spec"]["waits_for"] == ""
    guide.tick(home, key, "brainstorm", "")
    assert steps(home)["spec"]["waits_for"] == "Brainstorm"


def test_only_optional_steps_can_be_skipped_and_only_known_ones_ticked(home: Path) -> None:
    key = guide.view(home)["track"]
    for step, state in (("spec", "skipped"), ("nonsense", "done"), ("spec", "maybe")):
        with pytest.raises(record.JobError):
            guide.tick(home, key, step, state)
    with pytest.raises(record.JobError, match="reload"):
        guide.tick(home, "../elsewhere", "spec", "done")
    assert not (home / guide.TICKS).exists()


def test_a_new_idea_goes_on_as_its_spec_and_the_next_idea_starts_afresh(home: Path) -> None:
    idea = guide.view(home)["track"]
    guide.tick(home, idea, "brainstorm", "done")
    file_spec(home, status="draft")
    shown = guide.view(home, idea)
    assert shown["track"] == f"todo/{ID}"
    found = states(home, idea)
    assert (found["spec"], found["approve"]) == ("found", "")
    assert states(home, shown["tracks"][-1]["key"])["brainstorm"] == ""


def test_files_prove_the_approval_the_app_and_the_job(home: Path, app_repo: Path) -> None:
    beside = app_repo.parent / "software-factory"
    file_spec(beside)
    found = states(beside)
    assert (found["approve"], found["new"], found["run"]) == ("found", "found", "")
    started = job.start(app_repo, app_repo / SPEC)
    assert (states(beside)["run"], states(beside)["follow"]) == ("found", "")
    job.save(app_repo, {**started, "status": "done"})
    assert states(beside)["follow"] == "found"
    file_spec(home)
    assert states(home)["new"] == ""


def test_ticks_are_the_same_from_the_factory_and_from_the_app(app_repo: Path) -> None:
    beside = app_repo.parent / "software-factory"
    file_spec(beside)
    guide.tick(beside, f"todo/{ID}", "verify", "done")
    assert states(app_repo, ID)["verify"] == "done"


def test_ticks_stay_out_of_git(app_repo: Path) -> None:
    guide.tick(app_repo, ID, "verify", "done")
    job.start(app_repo, app_repo / SPEC)  # refuses a working tree with changes


def test_commands_name_the_spec_and_the_place(home: Path) -> None:
    file_spec(home)
    shown = steps(home)
    assert shown["new"]["commands"] == [f"/factory:new inbox/todo/{ID}/spec.md"]
    assert shown["run"]["commands"] == [f"/factory:run docs/specs/{ID}/spec.md"]
    assert shown["new"]["where"] == "Claude Code, in software-factory"
    assert shown["run"]["where"] == "Claude Code, in todo"


def test_azure_later_folds_its_steps_away_without_holding_up_the_rest(home: Path) -> None:
    file_spec(home, azure="later")
    key = f"todo/{ID}"
    hidden = [group["title"] for group in guide.view(home)["groups"] if group["hidden"]]
    assert hidden == ["Put it online", "Remove it"]
    guide.tick(home, key, "new", "done")
    guide.tick(home, key, "verify", "skipped")
    assert steps(home)["run"]["waits_for"] == ""
    guide.tick(home, key, guide.SHOW_AZURE, "done")
    assert not any(group["hidden"] for group in guide.view(home)["groups"])
    assert steps(home)["run"]["waits_for"] == "Check it is ready for Azure"


def test_an_existing_app_starts_a_feature_or_a_fix(app_repo: Path) -> None:
    feature, fix = guide.tracks(app_repo)[-2:]
    assert list(steps(app_repo, feature.key)) == [
        *("brainstorm", "design", "design-review", "spec"),
        *("approve", "run", "follow", "merge"),
    ]
    assert list(steps(app_repo, fix.key)) == ["fix-spec", "approve", "run", "follow", "merge"]
    assert steps(app_repo, fix.key)["fix-spec"]["where"] == "Claude Code, in todo"


def test_what_comes_after_a_new_app(app_repo: Path) -> None:
    left = [step["title"] for step in guide.remaining(app_repo)]
    assert left[:2] == ["Check the empty app", "Check it is ready for Azure"]
    assert left[-1] == "Review and merge"
    (app_repo / SPEC).write_text(spec_text(azure="later"))
    assert "Set up Azure" not in [step["title"] for step in guide.remaining(app_repo)]


def test_a_spec_or_ticks_that_cannot_be_read_do_not_stop_the_page(home: Path) -> None:
    file_spec(home).write_text("half a sp")
    (home / ".factory").mkdir()
    (home / guide.TICKS).write_text("{")
    assert states(home)["approve"] == ""


def test_every_change_the_page_shows_is_watched(app_repo: Path) -> None:
    beside = app_repo.parent / "software-factory"
    inbox = file_spec(beside)
    guide.tick(beside, f"todo/{ID}", "verify", "done")
    job.start(app_repo, app_repo / SPEC)
    watched = guide.watched(beside)
    jobs = app_repo / record.JOBS_DIR / ID / "job.json"
    assert {inbox, app_repo / guide.TICKS, app_repo / "factory.json", jobs} <= set(watched)


def test_the_steps_name_commands_places_and_facts_that_exist() -> None:
    listed = [
        step for group in json.loads(guide.STEPS.read_text("utf-8")) for step in group["steps"]
    ]
    assert len({step["id"] for step in listed}) == len(listed)
    skills = {path.name for path in (ROOT / "plugin/skills").iterdir()}
    for step in listed:
        assert step["where"] in guide.PLACES
        assert step.get("fact", "spec") in {"spec", "approved", "app", "job", "done"}
        assert set(re.findall(r"/factory:([\w-]+)", " ".join(step["commands"]))) <= skills
