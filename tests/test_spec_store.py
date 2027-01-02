"""Filing spec drafts: location, id, draft status and validation."""

import json
from pathlib import Path

import pytest

from conftest import spec_text
from factory import spec, spec_store

DRAFT = "\n".join(
    line for line in spec_text().splitlines() if not line.startswith(("id:", "status:"))
).replace("app: todo", "app: todo\nscreens: none")


def write_draft(root: Path, text: str = DRAFT) -> None:
    spec_store.draft_path(root).write_text(text + "\n")


def test_new_app_spec_goes_to_the_inbox_as_a_draft(tmp_path: Path) -> None:
    write_draft(tmp_path)
    saved = spec_store.save(tmp_path, spec_store.draft_path(tmp_path), "todo-list")
    assert saved["path"] == "inbox/todo/0001-todo-list/spec.md"
    assert saved["criteria"] == ["AC1", "AC2"] and saved["open_questions"] == ""
    text = (tmp_path / saved["path"]).read_text()
    assert "status: draft" in text and "id: 0001-todo-list" in text
    with pytest.raises(spec.SpecError, match="not approved"):
        spec.load(tmp_path / saved["path"])


def test_ids_count_up_per_folder(tmp_path: Path) -> None:
    (tmp_path / "inbox/todo/0007-old").mkdir(parents=True)
    write_draft(tmp_path)
    assert spec_store.save(tmp_path, spec_store.draft_path(tmp_path), "next")["id"] == "0008-next"


def test_existing_app_spec_goes_to_docs_specs(app_repo: Path) -> None:
    write_draft(app_repo)
    saved = spec_store.save(app_repo, spec_store.draft_path(app_repo), "sharing")
    assert saved["path"] == "docs/specs/0002-sharing/spec.md"


def test_refuses_a_draft_for_another_app(app_repo: Path) -> None:
    write_draft(app_repo, DRAFT.replace("app: todo", "app: other"))
    with pytest.raises(spec.SpecError, match="this repo is app 'todo'"):
        spec_store.save(app_repo, spec_store.draft_path(app_repo), "x")


def test_refuses_layers_the_app_lacks(app_repo: Path) -> None:
    manifest = json.loads((app_repo / "factory.json").read_text())
    (app_repo / "factory.json").write_text(json.dumps({**manifest, "layers": ["api"]}))
    write_draft(app_repo)
    with pytest.raises(spec.SpecError, match="no db, web layer"):
        spec_store.save(app_repo, spec_store.draft_path(app_repo), "x")
    assert not (app_repo / "docs/specs/0002-x").exists()


def test_an_invalid_draft_leaves_nothing_behind(tmp_path: Path) -> None:
    write_draft(tmp_path, DRAFT.replace("AC2", "AC3"))
    with pytest.raises(spec.SpecError, match="AC1..ACn"):
        spec_store.save(tmp_path, spec_store.draft_path(tmp_path), "todo-list")
    assert list((tmp_path / "inbox/todo").iterdir()) == []


def test_open_questions_are_reported_not_refused(tmp_path: Path) -> None:
    write_draft(tmp_path, DRAFT + "\n## Open questions\n- Round results?\n")
    saved = spec_store.save(tmp_path, spec_store.draft_path(tmp_path), "todo-list")
    assert saved["open_questions"] == "- Round results?"


def test_slug_must_be_lowercase_words(tmp_path: Path) -> None:
    write_draft(tmp_path)
    with pytest.raises(spec.SpecError, match="slug"):
        spec_store.save(tmp_path, spec_store.draft_path(tmp_path), "Todo List")


def test_draft_file_is_kept_out_of_git(app_repo: Path) -> None:
    spec_store.draft_path(app_repo).write_text("x")
    assert (app_repo / ".git/info/exclude").read_text().count(".factory/") == 1


def test_a_fix_is_filed_only_in_an_existing_app(app_repo: Path, tmp_path: Path) -> None:
    fix = DRAFT.replace("app: todo", "app: todo\ntype: fix")
    write_draft(app_repo, fix)
    saved = spec_store.save(app_repo, spec_store.draft_path(app_repo), "trim")
    assert saved["type"] == "fix"
    write_draft(tmp_path, fix)
    with pytest.raises(spec.SpecError, match="starts with a feature"):
        spec_store.save(tmp_path, spec_store.draft_path(tmp_path), "trim")


def test_a_feature_must_answer_every_quality_need(app_repo: Path) -> None:
    write_draft(
        app_repo, DRAFT.replace("- Privacy: none\n", "").replace("Logging: none", "Logging:")
    )
    with pytest.raises(spec.SpecError, match="Privacy, Logging"):
        spec_store.save(app_repo, spec_store.draft_path(app_repo), "x")
    assert not (app_repo / "docs/specs/0002-x").exists()


def test_a_feature_with_screens_says_where_the_designs_are(tmp_path: Path) -> None:
    write_draft(tmp_path, DRAFT.replace("screens: none\n", ""))
    with pytest.raises(spec.SpecError, match="whether they have designs"):
        spec_store.save(tmp_path, spec_store.draft_path(tmp_path), "todo-list")


def test_a_feature_without_screens_need_not(tmp_path: Path) -> None:
    text = DRAFT.replace("screens: none\n", "").replace("[db, api, web]", "[db, api]")
    write_draft(tmp_path, text)
    assert spec_store.save(tmp_path, spec_store.draft_path(tmp_path), "x")["layers"] == [
        "db",
        "api",
    ]


@pytest.mark.parametrize(("field", "value"), [("abbr", "todo"), ("azure", "yes")])
def test_only_a_new_app_needs_a_name_and_a_place_in_azure(
    app_repo: Path, tmp_path: Path, field: str, value: str
) -> None:
    without = DRAFT.replace(f"{field}: {value}\n", "")
    write_draft(app_repo, without)
    assert spec_store.save(app_repo, spec_store.draft_path(app_repo), "sharing")[field] == ""
    write_draft(tmp_path, without)
    with pytest.raises(spec.SpecError, match=f"a new app needs '{field}'"):
        spec_store.save(tmp_path, spec_store.draft_path(tmp_path), "todo-list")
    assert list((tmp_path / "inbox/todo").iterdir()) == []
