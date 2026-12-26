"""SubagentStop hook: what one agent run used, added to its job's usage.jsonl.

The numbers come from the agent's own transcript. The total in the Agent tool's
result covers only the agent's last message, so it cannot be used.
Only numbers, names and times are kept, never what the agent read or wrote.

It never blocks: a job matters more than its numbers. When it fails it says so
and exits 1, and `runs` lists the stage as not measured.
"""

import json
import re
import sys
from datetime import datetime
from pathlib import Path

from factory import guard, record

USAGE_FILE = "usage.jsonl"
# The prompts that `job` and the run skill give an agent.
PROMPT = re.compile(r"Factory job (?P<job>[\w-]+), (?:stage (?P<stage>[\w:-]+)|review round \d+)\.")
RETRO = re.compile(r"Retrospective for job (?P<job>[\w-]+)\.")


def entries(transcript: Path) -> list[dict]:
    """The transcript's lines that hold a message."""
    lines = transcript.read_text(encoding="utf-8").splitlines()
    parsed = [json.loads(line) for line in lines if line.strip()]
    return [entry for entry in parsed if isinstance(entry.get("message"), dict)]


def first_prompt(messages: list[dict]) -> str:
    """The text the agent was started with."""
    content = next((e["message"].get("content") for e in messages if e.get("type") == "user"), "")
    if isinstance(content, str):
        return content
    return "\n".join(part.get("text", "") for part in content or [] if isinstance(part, dict))


def job_and_stage(prompt: str) -> tuple[str, str] | None:
    """The job and stage an agent was started for, or None if its prompt names none."""
    if found := PROMPT.search(prompt):
        return found["job"], found["stage"] or "review"
    if found := RETRO.search(prompt):
        return found["job"], "retro"
    return None


def tokens(messages: list[dict]) -> dict[str, int]:
    """Tokens over the whole run. A message can span several lines, each with its usage."""
    by_message = {
        e["message"]["id"]: e["message"]["usage"] for e in messages if e["message"].get("usage")
    }

    def total(*names: str) -> int:
        return sum(usage.get(name) or 0 for usage in by_message.values() for name in names)

    return {
        "input": total("input_tokens", "cache_creation_input_tokens"),
        "cached": total("cache_read_input_tokens"),
        "output": total("output_tokens"),
    }


def seconds(messages: list[dict]) -> int:
    """Time from the agent's first message to its last."""
    times = [datetime.fromisoformat(e["timestamp"]) for e in messages if e.get("timestamp")]
    return round((max(times) - min(times)).total_seconds()) if times else 0


def measure(event: dict, messages: list[dict], stage: str) -> dict:
    """One agent run as a line of usage.jsonl."""
    models = {e["message"]["model"] for e in messages if e["message"].get("usage")}
    return {
        "run": event["agent_id"],
        "stage": stage,
        "agent": guard.agent_name(event["agent_type"]),
        "models": sorted(models),
        "seconds": seconds(messages),
        **tokens(messages),
    }


def append(raw: str) -> None:
    """Measure the agent run a hook event reports, if it worked on a job in this app."""
    event = json.loads(raw)
    root = guard.app_root(Path(event.get("cwd") or ".").resolve())
    if root is None:
        return
    messages = entries(Path(event["agent_transcript_path"]).expanduser())
    found = job_and_stage(first_prompt(messages))
    if found is None or not (record.job_dir(root, found[0]) / "job.json").is_file():
        return
    line = json.dumps(measure(event, messages, found[1]))
    with (record.job_dir(root, found[0]) / USAGE_FILE).open("a", encoding="utf-8") as log:
        log.write(line + "\n")


def load(root: Path, job_id: str) -> list[dict]:
    """A job's agent runs. An agent that was continued reports twice; the last one counts."""
    path = record.job_dir(root, job_id) / USAGE_FILE
    if not path.is_file():
        return []
    lines = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    return list({line["run"]: line for line in lines}.values())


def main(raw: str) -> int:
    """Handle one hook event; 1 reports a failure to the person without blocking the agent."""
    try:
        append(raw)
    except Exception as error:  # whatever goes wrong, the agent's work must still count
        print(
            f"factory usage: could not measure this agent ({type(error).__name__}: {error})",
            file=sys.stderr,
        )
        return 1
    return 0
