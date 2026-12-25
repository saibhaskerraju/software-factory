"""Stages and reviewers follow the layers."""

import pytest

from factory import routing


@pytest.mark.parametrize(
    ("layers", "builds", "reviewers"),
    [
        (("db",), ["build:db"], ["code-reviewer", "security-reviewer"]),
        (("api",), ["build:api"], ["code-reviewer", "security-reviewer"]),
        (("web",), ["build:web"], ["code-reviewer", "ui-reviewer"]),
        (
            ("db", "api", "web"),
            ["build:db", "build:api", "build:web"],
            ["code-reviewer", "security-reviewer", "ui-reviewer"],
        ),
    ],
)
def test_layers_choose_stages_and_reviewers(layers, builds, reviewers) -> None:
    assert routing.stages(layers) == ["plan", "tests", *builds, "gate", "review", "finish"]
    assert routing.reviewers(layers) == reviewers


def test_agents_for_stages() -> None:
    assert [routing.agent_for(s) for s in ("plan", "tests", "build:api", "fix", "fix-tests")] == [
        "planner",
        "test-writer",
        "builder",
        "builder",
        "test-writer",
    ]


def test_a_small_fix_has_no_plan_stage() -> None:
    assert routing.stages(("api",), "fix") == ["tests", "build:api", "gate", "review", "finish"]
