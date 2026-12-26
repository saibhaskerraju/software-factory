"""Documentation lookups: only short library questions leave the machine, and they never wait."""

import json
import re
from pathlib import Path

import pytest

from factory import guard, job, lookup, record

PLUGIN = Path(lookup.__file__).resolve().parent.parent
QUERY = "mcp__plugin_factory_context7__query-docs"
MICROSOFT = "mcp__plugin_factory_microsoft-learn__microsoft_docs_search"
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


def test_the_servers_hook_and_agents_use_the_same_names() -> None:
    servers = json.loads((PLUGIN / ".mcp.json").read_text())["mcpServers"]
    assert tuple(servers) == lookup.SERVERS
    matcher = json.loads((PLUGIN / "hooks/hooks.json").read_text())["hooks"]["PreToolUse"][0]
    for tool in (QUERY, MICROSOFT):
        assert re.fullmatch(matcher["matcher"], tool)
        allowed = {p.stem for p in (PLUGIN / "agents").glob("*.md") if tool in p.read_text()}
        assert allowed == set(lookup.READERS)
