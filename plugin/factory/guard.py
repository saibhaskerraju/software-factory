"""PreToolUse hook: stop file edits an agent must never make. Exit 2 blocks the tool.

Active only inside an app repo (one with factory.json). The job checks and the
gate catch the same things after the fact; this stops them before they happen.
"""

import fnmatch
import json
import re
import sys
from pathlib import Path

from factory import paths

WRITE_TOOLS = ("Edit", "Write", "MultiEdit", "NotebookEdit")
APPROVAL = re.compile(r"^status:\s*approved\b", re.MULTILINE | re.IGNORECASE)
DRAFT_STATUS = re.compile(r"^status:\s*draft\b", re.MULTILINE | re.IGNORECASE)
SPEC_FILE = "docs/specs/*/spec.md"
JOB_STATE = ".factory/jobs/*/job.json"
REVIEWERS = ("code-reviewer", "security-reviewer", "ui-reviewer")
ONLY_WRITES = {
    "planner": ("docs/plans/*",),
    "test-writer": paths.TEST_GLOBS,
    **{reviewer: (".factory/jobs/*/reviews/*",) for reviewer in REVIEWERS},
    "retro": (),
}


def app_root(start: Path) -> Path | None:
    """The nearest folder at or above start that holds factory.json."""
    for folder in (start, *start.parents):
        if (folder / "factory.json").is_file():
            return folder
    return None


def agent_name(agent_type: str | None) -> str:
    """Plugin agents arrive as 'factory:builder'; keep the part after the colon."""
    return (agent_type or "").rpartition(":")[2]


def new_text(tool_input: dict) -> str:
    """The text a write tool would put into the file."""
    edits = tool_input.get("edits") or [tool_input]
    parts = [tool_input.get("content") or ""]
    parts += [edit.get("new_string") or "" for edit in edits]
    return "\n".join(parts)


def approves_a_spec(tool: str, target: str, tool_input: dict) -> bool:
    """True when Claude would write 'status: approved' into a spec: only a person approves."""
    return (
        tool in WRITE_TOOLS
        and Path(target).name == "spec.md"
        and APPROVAL.search(new_text(tool_input)) is not None
    )


def is_draft_spec(root: Path, path: str) -> bool:
    """A spec in this app that is still a draft; the main session may refine it."""
    file = root / path
    return (
        fnmatch.fnmatch(path, SPEC_FILE)
        and file.is_file()
        and DRAFT_STATUS.search(file.read_text(encoding="utf-8")) is not None
    )


def reason_to_deny(tool: str, path: str, agent: str, draft_spec: bool = False) -> str | None:
    """Why this tool call must not happen, or None when it may."""
    if paths.matches(path, paths.SECRET_GLOBS):
        return f"{path} holds local secrets; no agent reads or writes it"
    if tool not in WRITE_TOOLS or (draft_spec and agent == ""):
        return None
    if paths.matches(path, paths.LOCKED_GLOBS) or fnmatch.fnmatch(path, JOB_STATE):
        return f"{path} is locked: specs, factory.json, job state and telemetry never change here"
    if agent == "builder" and paths.is_test(path):
        return f"{path} is a test; builders never change tests. Report BLOCKED if a test is wrong"
    allowed = ONLY_WRITES.get(agent)
    if allowed is not None and not paths.matches(path, allowed):
        return f"the {agent} agent may not write {path}"
    return None


def decide(event: dict) -> str | None:
    """The denial reason for a hook event, or None to allow it."""
    tool_input = event.get("tool_input") or {}
    target = tool_input.get("file_path") or tool_input.get("notebook_path")
    tool = event.get("tool_name", "")
    if target and approves_a_spec(tool, target, tool_input):
        return "approving a spec is a person's edit: set 'status: approved' yourself"
    cwd = Path(event.get("cwd") or ".")
    root = app_root(cwd.resolve())
    if not target or root is None:
        return None
    absolute = (cwd / target).resolve()
    if not absolute.is_relative_to(root.resolve()):
        return None
    relative = absolute.relative_to(root.resolve()).as_posix()
    agent = agent_name(event.get("agent_type"))
    return reason_to_deny(tool, relative, agent, is_draft_spec(root.resolve(), relative))


def main(raw: str) -> int:
    """Read the hook event; print the reason and return 2 to block, else 0."""
    reason = decide(json.loads(raw))
    if reason is None:
        return 0
    print(f"factory guard: {reason}", file=sys.stderr)
    return 2
