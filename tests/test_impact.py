"""What a plan declares, and what a diff changes, that a person decides on."""

import pytest

from factory import impact


def plan(database: str = "none", api: str = "none", dependencies: str = "none") -> str:
    return (
        "## Tasks\n1. x\n\n## Needs approval\n"
        f"- Database: {database}\n- Public API: {api}\n- Dependencies: {dependencies}\n"
        "\n## Risks and questions\nnone\n"
    )


def test_none_everywhere_declares_nothing() -> None:
    assert impact.declared(plan(api="None.")) == []


def test_any_other_answer_counts_as_a_change() -> None:
    found = impact.declared(plan("adds table todo", "none that break clients"))
    assert found == ["Database", "Public API"]


@pytest.mark.parametrize("text", ["## Tasks\n1. x\n", plan(database=""), "- Database: none\n"])
def test_a_missing_answer_is_refused(text: str) -> None:
    with pytest.raises(impact.ImpactError, match="Database"):
        impact.declared(text)


@pytest.mark.parametrize(
    ("answer", "areas"),
    [
        ("none", []),
        ("None.", []),
        ("none (uses the installed `radix-ui`; no new packages).", []),
        ("none, except `cn`", ["Dependencies"]),
        ("adds `cn` (none of it at runtime)", ["Dependencies"]),
    ],
)
def test_none_may_carry_a_remark(answer: str, areas: list[str]) -> None:
    plan = f"## Needs approval\n- Database: none\n- Public API: none\n- Dependencies: {answer}\n"
    assert impact.declared(plan) == areas


@pytest.mark.parametrize(
    ("path", "areas"),
    [
        ("db/migrations/V002__todo.sql", ["Database"]),
        ("contract/openapi.json", ["Public API"]),
        ("backend/uv.lock", ["Dependencies"]),
        ("frontend/package.json", ["Dependencies"]),
        ("backend/app/services/todos.py", []),
        ("backend/tests/db/test_todos.py", []),
    ],
)
def test_changed_files_name_their_area(path: str, areas: list[str]) -> None:
    assert impact.changed([path]) == areas
