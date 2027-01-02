"""Spec parsing and validation."""

from pathlib import Path

import pytest

from conftest import spec_text
from factory import spec


def write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "spec.md"
    path.write_text(text)
    return path


def test_loads_an_approved_spec(tmp_path: Path) -> None:
    loaded = spec.load(write(tmp_path, spec_text()))
    assert loaded.id == "0001-todo-list"
    assert loaded.layers == ("db", "api", "web")
    assert loaded.criteria == ("AC1", "AC2")


def test_an_existing_app_needs_no_abbreviation(tmp_path: Path) -> None:
    text = spec_text()
    assert spec.load(write(tmp_path, text)).abbr == "todo"
    assert spec.load(write(tmp_path, text.replace("abbr: todo\n", ""))).abbr == ""


def test_layers_are_put_in_build_order(tmp_path: Path) -> None:
    assert spec.load(write(tmp_path, spec_text("web, api, db"))).layers == ("db", "api", "web")


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"status": "draft"}, "not approved"),
        ({"id": "todo"}, "'id'"),
        ({"app": "Todo App"}, "'app'"),
        ({"abbr": "abc"}, "'abbr'"),
        ({"abbr": "toolong"}, "'abbr'"),
        ({"abbr": "To-Do"}, "'abbr'"),
        ({"abbr": "[todo]"}, "'abbr'"),
        ({"azure": "no"}, "'azure' must be one of: yes, later"),
        ({"azure": "[yes]"}, "'azure'"),
    ],
)
def test_rejects_bad_front_matter(tmp_path: Path, changes: dict, message: str) -> None:
    with pytest.raises(spec.SpecError, match=message):
        spec.load(write(tmp_path, spec_text(**changes)))


def test_rejects_web_and_db_without_api(tmp_path: Path) -> None:
    with pytest.raises(spec.SpecError, match="need api"):
        spec.load(write(tmp_path, spec_text("db, web")))


def test_rejects_unknown_layer(tmp_path: Path) -> None:
    with pytest.raises(spec.SpecError, match="unknown layers"):
        spec.load(write(tmp_path, spec_text("db, mobile")))


def test_requires_the_section_of_each_layer(tmp_path: Path) -> None:
    text = spec_text("api").replace("## API\nPOST /api/v1/todos.\n", "")
    with pytest.raises(spec.SpecError, match="API"):
        spec.load(write(tmp_path, text))


def test_does_not_require_sections_of_other_layers(tmp_path: Path) -> None:
    text = spec_text("db").replace("## Screens\nA list page.\n", "")
    assert spec.load(write(tmp_path, text)).layers == ("db",)


def test_criteria_must_not_have_gaps(tmp_path: Path) -> None:
    with pytest.raises(spec.SpecError, match="AC1..ACn"):
        spec.load(write(tmp_path, spec_text().replace("AC2", "AC3")))


def test_front_matter_is_required(tmp_path: Path) -> None:
    with pytest.raises(spec.SpecError, match="front matter"):
        spec.load(write(tmp_path, "# no front matter\n"))


def test_refuses_an_approved_spec_with_open_questions(tmp_path: Path) -> None:
    text = spec_text() + "\n## Open questions\n- Should results be rounded?\n"
    with pytest.raises(spec.SpecError, match="Should results be rounded"):
        spec.load(write(tmp_path, text))


@pytest.mark.parametrize("answer", ["", "None", "none.", "<!-- guidance only -->"])
def test_accepts_an_empty_open_questions_section(tmp_path: Path, answer: str) -> None:
    text = spec_text() + f"\n## Open questions\n{answer}\n"
    assert spec.load(write(tmp_path, text)).id == "0001-todo-list"


def test_fingerprint_changes_with_any_edit() -> None:
    assert spec.fingerprint("a") != spec.fingerprint("a ")


def test_template_spec_is_valid_once_approved(tmp_path: Path) -> None:
    template = Path(__file__).parent.parent / "plugin/templates/spec.md"
    approved = template.read_text().replace("status: draft", "status: approved", 1)
    assert spec.load(write(tmp_path, approved)).criteria == ("AC1", "AC2")
    fields, body = spec.parse_front_matter(template.read_text())
    assert fields["status"] == "draft"
    assert spec.validate_layers(fields["layers"]) == ("db", "api", "web")
    assert spec.acceptance_criteria(spec.sections(body)["Acceptance criteria"]) == ("AC1", "AC2")


def test_a_fix_needs_no_stories_or_layer_sections(tmp_path: Path) -> None:
    text = spec_text(status="approved\ntype: fix")
    short = text.replace("## User stories", "## Notes").replace("## API", "## More")
    assert spec.load(write(tmp_path, short)).type == "fix"
    with pytest.raises(spec.SpecError, match="User stories, API"):
        spec.load(write(tmp_path, short.replace("type: fix\n", "")))


def test_an_unknown_type_is_refused(tmp_path: Path) -> None:
    with pytest.raises(spec.SpecError, match="feature, fix"):
        spec.load(write(tmp_path, spec_text(status="approved\ntype: bug")))
