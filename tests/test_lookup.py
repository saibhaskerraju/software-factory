"""Documentation lookups: only short library questions leave the machine, and they never wait."""

import json
import re
from pathlib import Path

import pytest

from factory import guard, job, lookup, record

PLUGIN = Path(lookup.__file__).resolve().parent.parent
QUERY = "mcp__plugin_factory_context7__query-docs"
MICROSOFT = "mcp__plugin_factory_microsoft-learn__microsoft_docs_search"
SHADCN = "mcp__plugin_factory_shadcn__"
LIST = f"{SHADCN}list_items_in_registries"
GOOD = {"libraryId": "/tiangolo/fastapi", "query": "How do I declare a lifespan?"}


def event(root: Path, tool_input: dict, agent: str | None = "factory:builder") -> dict:
    found = {"tool_name": QUERY, "tool_input": tool_input, "cwd": str(root)}
    return {**found, "agent_type": agent} if agent else found


@pytest.mark.parametrize("agent", lookup.READERS)
def test_a_short_question_is_approved(
    app_repo: Path, agent: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert guard.main(json.dumps(event(app_repo, GOOD, f"factory:{agent}"))) == 0
    reply = json.loads(capsys.readouterr().out)["hookSpecificOutput"]
    assert reply["permissionDecision"] == "allow"


@pytest.mark.parametrize("agent", [None, "factory:retro"])
def test_anyone_else_goes_through_the_normal_permissions(
    app_repo: Path, agent: str | None, capsys: pytest.CaptureFixture[str]
) -> None:
    assert guard.main(json.dumps(event(app_repo, GOOD, agent))) == 0
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize(
    ("field", "text", "message"),
    [
        ("query", "x" * (lookup.MAX_CHARS + 1), "one question"),
        ("query", "why does this fail?\ndef add(a, b): ...", "one question"),
        ("question", "x" * (lookup.MAX_CHARS + 1), "one question"),
        ("query", "is AKIAABCDEFGHIJKLMNOP valid?", "credential"),
    ],
)
def test_code_spec_text_and_credentials_stay_here(
    app_repo: Path, field: str, text: str, message: str
) -> None:
    assert message in (guard.decide(event(app_repo, {**GOOD, field: text})) or "")


def test_a_lookup_shows_on_the_board_by_its_short_name(app_repo: Path) -> None:
    started = job.start(app_repo, app_repo / "docs/specs/0001-todo-list/spec.md")
    guard.main(json.dumps(event(app_repo, GOOD)))
    log = record.job_dir(app_repo, started["id"]) / "activity.jsonl"
    line = json.loads(log.read_text())
    assert (line["tool"], line["denied"]) == ("query-docs", None)
    assert "lifespan" in line["target"]


def test_microsoft_lookups_follow_the_same_rules(
    app_repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    ask = {**event(app_repo, {"query": "Azure Monitor OpenTelemetry"}), "tool_name": MICROSOFT}
    assert guard.main(json.dumps(ask)) == 0
    assert '"allow"' in capsys.readouterr().out
    assert guard.decide({**ask, "tool_input": {"query": "x" * 201}}) is not None
    assert lookup.short_name(MICROSOFT) == "microsoft_docs_search"


@pytest.mark.parametrize(
    ("name", "tool_input"),
    [
        ("list_items_in_registries", {"registries": ["@shadcn"], "types": ["ui"]}),
        ("view_items_in_registries", {"items": ["@shadcn/sheet"]}),
        ("get_item_examples_from_registries", {"registries": ["@shadcn"], "query": "sheet-demo"}),
    ],
)
def test_shadcn_components_are_looked_up_without_asking(
    app_repo: Path, name: str, tool_input: dict, capsys: pytest.CaptureFixture[str]
) -> None:
    ask = {**event(app_repo, tool_input, "factory:planner"), "tool_name": SHADCN + name}
    assert guard.main(json.dumps(ask)) == 0
    assert '"allow"' in capsys.readouterr().out


@pytest.mark.parametrize(
    ("name", "tool_input", "message"),
    [
        ("list_items_in_registries", {}, "pass registries"),
        ("list_items_in_registries", {"registries": ["@shadcn", "@acme"]}, "no other registry"),
        ("view_items_in_registries", {"items": ["@shadcn/sheet", "someone/repo/x"]}, "no other"),
        ("view_items_in_registries", {"items": []}, "name every component"),
        ("search_items_in_registries", {"registries": ["@shadcn"], "query": "x"}, "use only"),
        (
            "get_item_examples_from_registries",
            {"registries": ["@shadcn"], "query": "x" * (lookup.MAX_CHARS + 1)},
            "one question",
        ),
    ],
)
def test_other_registries_and_tools_are_refused(
    app_repo: Path, name: str, tool_input: dict, message: str
) -> None:
    ask = {**event(app_repo, tool_input), "tool_name": SHADCN + name}
    assert message in (guard.decide(ask) or "")


def test_only_the_planner_and_builder_look_up_components(
    app_repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    ask = {**event(app_repo, {"registries": ["@shadcn"]}, "factory:test-writer"), "tool_name": LIST}
    assert guard.main(json.dumps(ask)) == 0
    assert capsys.readouterr().out == ""


def test_the_shadcn_server_is_pinned() -> None:
    server = json.loads((PLUGIN / ".mcp.json").read_text())["mcpServers"]["shadcn"]
    assert any(re.fullmatch(r"shadcn@\d+\.\d+\.\d+", arg) for arg in server["args"])


def test_the_servers_hook_and_agents_use_the_same_names() -> None:
    servers = json.loads((PLUGIN / ".mcp.json").read_text())["mcpServers"]
    assert tuple(servers) == lookup.SERVERS
    matcher = json.loads((PLUGIN / "hooks/hooks.json").read_text())["hooks"]["PreToolUse"][0]
    for tool in (QUERY, MICROSOFT, *(SHADCN + name for name in lookup.SHADCN_TOOLS)):
        assert re.fullmatch(matcher["matcher"], tool)
        allowed = {p.stem for p in (PLUGIN / "agents").glob("*.md") if tool in p.read_text()}
        assert allowed == set(lookup.readers(tool))
