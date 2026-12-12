"""PreToolUse hook: stop file edits an agent must never make. Exit 2 blocks the tool.

Active only inside an app repo (one with factory.json). The job checks and the
gate catch the same things after the fact; this stops them before they happen.

`Bash` is matched as well as the write tools, because an agent that writes
through a redirect, `sed -i` or a heredoc would otherwise escape every rule
here. A shell command cannot be parsed exactly, so the test is coarse: a
command counts as a write when it contains anything write-shaped, and then
every path-like token in it is checked. Reads are checked too, for secrets.

An edit with no `agent_type` comes from the main session, which is a person's
to make. Those are not denied; where the running job says the file should not
be changing, the hook asks the person to confirm instead.
"""

import fnmatch
import json
import re
import sys
from datetime import UTC, datetime
from pathlib import Path

from factory import paths

WRITE_TOOLS = ("Edit", "Write", "MultiEdit", "NotebookEdit")
APPROVAL = re.compile(r"^status:\s*approved\b", re.MULTILINE | re.IGNORECASE)
APPROVAL_ANYWHERE = re.compile(r"status:\s*approved\b", re.IGNORECASE)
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
# Anything in a shell command that could create, change or remove a file.
WRITE_SHAPED = re.compile(
    r">|\btee\b|\bsed\b[^|;&]*\s-[a-zA-Z]*i|\bcp\b|\bmv\b|\brm\b|\bdd\b|\btruncate\b"
    r"|\binstall\b|\bpatch\b|\bgit\s+(apply|checkout|restore|clean)\b"
    r"|\bopen\([^)]*[\"'][wa]"
)
PATH_TOKEN = re.compile(r"[\w.@~-]*/[\w./@~*?-]*|[\w@~-]+\.[\w]+")
# Stages whose own work is writing tests; anywhere else a test must stay put.
TEST_STAGES = ("tests", "fix-tests")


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


def bash_paths(command: str) -> list[str]:
    """Every path-like token in a shell command."""
    found = {token.strip("'\"") for token in PATH_TOKEN.findall(command)}
    return sorted(token for token in found if token.strip("./"))


def targets(event: dict) -> tuple[list[str], bool]:
    """The paths this tool call touches, and whether it would write them."""
    tool = event.get("tool_name", "")
    tool_input = event.get("tool_input") or {}
    if tool == "Bash":
        command = tool_input.get("command") or ""
        return bash_paths(command), WRITE_SHAPED.search(command) is not None
    target = tool_input.get("file_path") or tool_input.get("notebook_path")
    return ([target] if target else []), tool in WRITE_TOOLS


def inside(candidates: list[str], cwd: Path, root: Path) -> list[str]:
    """The candidates that sit within the app, as app-relative posix paths."""
    found = []
    for candidate in candidates:
        try:
            absolute = (cwd / candidate).resolve()
        except (OSError, ValueError):
            continue
        if absolute.is_relative_to(root):
            found.append(absolute.relative_to(root).as_posix())
    return found


def approves_a_spec(event: dict, agent: str) -> bool:
    """True when Claude would write 'status: approved' into a spec: only a person approves."""
    tool = event.get("tool_name", "")
    tool_input = event.get("tool_input") or {}
    if tool == "Bash":
        command = tool_input.get("command") or ""
        return (
            bool(agent) and "spec.md" in command and APPROVAL_ANYWHERE.search(command) is not None
        )
    target = tool_input.get("file_path") or tool_input.get("notebook_path")
    return (
        tool in WRITE_TOOLS
        and target is not None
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


def running_job(root: Path) -> dict | None:
    """The one running job in this app, or None when there is none or several."""
    running = []
    for state in (root / ".factory" / "jobs").glob("*/job.json"):
        try:
            job = json.loads(state.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if job.get("status") == "running":
            running.append(job)
    return running[0] if len(running) == 1 else None


def active_stage(root: Path) -> str:
    """The stage of the one running job in this app, or '' when that is not clear."""
    job = running_job(root)
    return (job.get("stage") or "") if job else ""


def activity_target(event: dict, root: Path) -> str:
    """What a tool call touched, short: a repo path, or the start of a command."""
    tool_input = event.get("tool_input") or {}
    if event.get("tool_name") == "Bash":
        return " ".join(str(tool_input.get("command", "")).split())[:120]
    path = str(tool_input.get("file_path") or tool_input.get("notebook_path") or "")
    try:
        return Path(path).resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path


def record_activity(event: dict, denied: str | None) -> None:
    """Append this tool call to the running job's activity log, for the live board.

    Never fails the hook: a lost line is better than a blocked agent.
    """
    root = app_root(Path(event.get("cwd") or ".").resolve())
    job = running_job(root) if root else None
    if root is None or job is None:
        return
    line = {
        "at": datetime.now(UTC).isoformat(timespec="seconds"),
        "stage": job.get("stage"),
        "agent": agent_name(event.get("agent_type")) or "orchestrator",
        "tool": event.get("tool_name", ""),
        "target": activity_target(event, root),
        "denied": denied,
    }
    try:
        with (root / ".factory" / "jobs" / job["id"] / "activity.jsonl").open("a") as log:
            log.write(json.dumps(line) + "\n")
    except (OSError, KeyError):
        return


def reason_to_deny(path: str, agent: str, write: bool, draft_spec: bool = False) -> str | None:
    """Why this tool call must not happen, or None when it may."""
    if paths.matches(path, paths.SECRET_GLOBS):
        return f"{path} holds local secrets; no agent reads or writes it"
    if not write or (draft_spec and agent == ""):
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
    agent = agent_name(event.get("agent_type"))
    if approves_a_spec(event, agent):
        return "approving a spec is a person's edit: set 'status: approved' yourself"
    cwd = Path(event.get("cwd") or ".")
    root = app_root(cwd.resolve())
    if root is None:
        return None
    candidates, write = targets(event)
    for path in inside(candidates, cwd, root.resolve()):
        reason = reason_to_deny(path, agent, write, is_draft_spec(root.resolve(), path))
        if reason is not None:
            return reason
    return None


def question_for(event: dict) -> str | None:
    """Why an unidentified writer's edit needs a person's word, or None to allow it."""
    if agent_name(event.get("agent_type")):
        return None
    cwd = Path(event.get("cwd") or ".")
    root = app_root(cwd.resolve())
    if root is None:
        return None
    stage = active_stage(root.resolve())
    if not stage or stage in TEST_STAGES:
        return None
    candidates, write = targets(event)
    if not write:
        return None
    for path in inside(candidates, cwd, root.resolve()):
        if paths.is_test(path):
            return (
                f"{path} is a test and this job is at {stage}, where tests do not change. "
                "Confirm only if you are the person making this edit"
            )
    return None


def ask(question: str) -> str:
    """The hook's JSON reply that puts a tool call to the person."""
    return json.dumps(
        {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "ask",
                "permissionDecisionReason": f"factory guard: {question}",
            }
        }
    )


def main(raw: str) -> int:
    """Read the hook event; print the reason and return 2 to block, else 0."""
    event = json.loads(raw)
    reason = decide(event)
    record_activity(event, reason)
    if reason is not None:
        print(f"factory guard: {reason}", file=sys.stderr)
        return 2
    question = question_for(event)
    if question is not None:
        print(ask(question))
    return 0
