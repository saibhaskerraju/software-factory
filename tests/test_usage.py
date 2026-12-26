"""The SubagentStop hook measures an agent run from its transcript."""

import json
from pathlib import Path

import pytest

from factory import job, usage

ID = "0001-todo-list"
STAGE = f"Factory job {ID}, stage build:api. Read x first and do exactly what it says."


def message(id_: str, second: int, output: int, model: str = "claude-sonnet-x") -> dict:
    counts = {
        "input_tokens": 2,
        "cache_creation_input_tokens": 100,
        "cache_read_input_tokens": 1000,
        "output_tokens": output,
    }
    return {
        "type": "assistant",
        "timestamp": f"2026-01-01T00:00:{second:02}.000Z",
        "message": {"id": id_, "model": model, "usage": counts, "content": []},
    }


def event(root: Path, prompt: object, agent: str = "a1", outputs: tuple[int, ...] = (5, 7)) -> str:
    """A hook event whose transcript repeats every message, as Claude Code's do."""
    start = {"type": "user", "timestamp": "2026-01-01T00:00:00.000Z", "message": {}}
    start["message"] = {"role": "user", "content": prompt}
    replies = [message(f"m{i}", 10 * i, n) for i, n in enumerate(outputs, 1) for _ in range(2)]
    transcript = root.parent / f"{agent}.jsonl"
    lines = [start, {"type": "attachment"}, *replies]
    transcript.write_text("\n".join(json.dumps(line) for line in lines) + "\n")
    return json.dumps(
        {
            "cwd": str(root),
            "agent_id": agent,
            "agent_type": "factory:builder",
            "agent_transcript_path": str(transcript),
        }
    )


@pytest.fixture
def started(app_repo: Path) -> Path:
    job.start(app_repo, app_repo / f"docs/specs/{ID}/spec.md")
    return app_repo


def test_counts_each_message_once_over_the_whole_run(started: Path) -> None:
    assert usage.main(event(started, STAGE)) == 0
    assert usage.load(started, ID) == [
        {
            "run": "a1",
            "stage": "build:api",
            "agent": "builder",
            "models": ["claude-sonnet-x"],
            "seconds": 20,
            "input": 204,
            "cached": 2000,
            "output": 12,
        }
    ]


@pytest.mark.parametrize(
    ("prompt", "stage"),
    [
        (STAGE + " The factory refused your work: x.", "build:api"),
        (f"Factory job {ID}, review round 2. Read x.", "review"),
        (f"Retrospective for job {ID}. Use this command", "retro"),
        ([{"type": "text", "text": f"Factory job {ID}, stage fix-tests. Read x."}], "fix-tests"),
    ],
)
def test_the_prompt_names_the_job_and_stage(started: Path, prompt: object, stage: str) -> None:
    usage.main(event(started, prompt))
    assert [run["stage"] for run in usage.load(started, ID)] == [stage]


def test_the_prompts_the_factory_gives_are_recognised(started: Path) -> None:
    action = job.next_action(started, ID)
    assert usage.job_and_stage(action["prompt"]) == (ID, "plan")
    state = job.load(started, ID)
    job.save(started, {**state, "stage": "review"})
    prompts = [a["prompt"] for a in job.next_action(started, ID)["agents"].values()]
    assert {usage.job_and_stage(prompt) for prompt in prompts} == {(ID, "review")}


def test_a_continued_agent_counts_once(started: Path) -> None:
    usage.main(event(started, STAGE, outputs=(5,)))
    usage.main(event(started, STAGE, outputs=(5, 7)))
    usage.main(event(started, STAGE, agent="a2"))
    assert [(r["run"], r["output"]) for r in usage.load(started, ID)] == [("a1", 12), ("a2", 12)]


@pytest.mark.parametrize("prompt", ["Fix a typo.", "Factory job 0009-other, stage plan. Read x."])
def test_ignores_work_outside_a_job(started: Path, prompt: str) -> None:
    assert usage.main(event(started, prompt)) == 0
    assert usage.load(started, ID) == []


def test_a_failure_is_reported_without_blocking(
    started: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    broken = {**json.loads(event(started, STAGE)), "agent_transcript_path": "/nowhere.jsonl"}
    assert usage.main(json.dumps(broken)) == 1
    assert "could not measure" in capsys.readouterr().err
