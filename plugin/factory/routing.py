"""Which stages and reviewers a job gets, decided from its type and layers."""

BUILD_ORDER = ("db", "api", "web")


def build_stages(layers: tuple[str, ...]) -> list[str]:
    """One build stage per layer, data first: build:db, build:api, build:web."""
    return [f"build:{layer}" for layer in BUILD_ORDER if layer in layers]


def stages(layers: tuple[str, ...], type_: str = "feature") -> list[str]:
    """The forward path of a job; a small fix has no plan. Fix stages are inserted on failure."""
    plan = [] if type_ == "fix" else ["plan"]
    return [*plan, "tests", *build_stages(layers), "gate", "review", "finish"]


def reviewers(layers: tuple[str, ...]) -> list[str]:
    """Code review always; security for anything with data or an API; UI for web."""
    chosen = ["code-reviewer"]
    if {"db", "api"} & set(layers):
        chosen.append("security-reviewer")
    if "web" in layers:
        chosen.append("ui-reviewer")
    return chosen


AGENT_FOR_STAGE = {
    "plan": "planner",
    "tests": "test-writer",
    "fix": "builder",
    "fix-tests": "test-writer",
}


def agent_for(stage: str) -> str:
    """The agent that works a stage."""
    if stage.startswith("build:"):
        return "builder"
    return AGENT_FOR_STAGE[stage]
