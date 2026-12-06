"""PreToolUse hook: stop file edits an agent must never make. Exit 2 blocks the tool.

Active only inside an app repo (one with factory.json). The job checks and the
gate catch the same things after the fact; this stops them before they happen.
"""

import fnmatch
import json
import sys
from pathlib import Path

from factory import paths

WRITE_TOOLS = ("Edit", "Write", "MultiEdit", "NotebookEdit")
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


def reason_to_deny(tool: str, path: str, agent: str) -> str | None:
    """Why this tool call must not happen, or None when it may."""
    if paths.matches(path, paths.SECRET_GLOBS):
        return f"{path} holds local secrets; no agent reads or writes it"
    if tool not in WRITE_TOOLS:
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
    cwd = Path(event.get("cwd") or ".")
    root = app_root(cwd.resolve())
    if not target or root is None:
        return None
    absolute = (cwd / target).resolve()
    if not absolute.is_relative_to(root.resolve()):
        return None
    relative = absolute.relative_to(root.resolve()).as_posix()
    return reason_to_deny(event.get("tool_name", ""), relative, agent_name(event.get("agent_type")))


def main(raw: str) -> int:
    """Read the hook event; print the reason and return 2 to block, else 0."""
    reason = decide(json.loads(raw))
    if reason is None:
        return 0
    print(f"factory guard: {reason}", file=sys.stderr)
    return 2
