"""Run records: what each job took, to compare jobs and versions of the factory.

A finished job's record is committed at `docs/factory/runs/<id>.json`, so it
outlives the machine. Jobs still on this machine are worked out afresh.
"""

import json
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from factory import job as job_mod
from factory import record, usage

RUNS_DIR = Path("docs/factory/runs")
COUNTS = ("input", "cached", "output")
ENDED = ("done", "abandoned")
# Events that hand the job back to the factory after it stopped for a person.
ANSWERS = ("resumed", "plan-sent-back", "reapproved")
UNKNOWN = {"version": "unknown", "build": "unknown"}


def path_for(job_id: str) -> Path:
    """Where a finished job's record is committed."""
    return RUNS_DIR / f"{job_id}.json"


def build(root: Path, job: dict) -> dict:
    """The record of one job, from its events and its agents' usage."""
    events = job["events"]
    happened = Counter(event["event"] for event in events)
    agents = usage.load(root, job["id"])
    times, waiting = _times(job)
    run = {
        "id": job["id"],
        "title": job["title"],
        "type": job.get("type", "feature"),
        "layers": job["layers"],
        "status": job["status"],
        "factory": job.get("factory", UNKNOWN),
        "started": events[0]["at"],
        "working_seconds": sum(times.values()),
        "waiting_seconds": waiting,
        "gate_failures": happened["gate-failed"],
        "review_rounds": happened["reviewed"],
        "stops": happened["blocked"],
        "followups": job.get("followups", 0),
        "tokens": {name: sum(run[name] for run in agents) for name in COUNTS},
        "stages": _stages(events, times),
        "agents": [{k: v for k, v in run.items() if k != "run"} for run in agents],
        "not_measured": _not_measured(events, agents),
        "answered": job.get("answered", []),
    }
    return _joined(job["earlier_run"], run) if job.get("earlier_run") else run


def _joined(earlier: dict, run: dict) -> dict:
    """A rebuilt job's record, with what its first session committed added in."""
    stages = {stage["stage"]: dict(stage) for stage in earlier["stages"]}
    for stage in run["stages"]:
        known = stages.setdefault(stage["stage"], {**stage, "runs": 0, "seconds": 0})
        known["runs"] += stage["runs"]
        known["seconds"] += stage["seconds"]
    return {
        **run,
        "started": earlier["started"],
        **{key: earlier[key] + run[key] for key in AVERAGED},
        "tokens": {name: earlier["tokens"][name] + run["tokens"][name] for name in COUNTS},
        "stages": list(stages.values()),
        "agents": earlier["agents"] + run["agents"],
        "not_measured": sorted({*earlier["not_measured"], *run["not_measured"]}),
    }


def _times(job: dict) -> tuple[Counter, int]:
    """Seconds the job spent in each stage, and seconds it waited for a person.

    Time between the end of a job and its follow-up is neither.
    """
    events = job["events"]
    ends = [event["at"] for event in events[1:]]
    ends.append(events[-1]["at"] if job["status"] in ENDED else datetime.now(UTC).isoformat())
    times: Counter = Counter()
    waiting, stopped = 0, False
    for event, end in zip(events, ends, strict=True):
        if event["event"] == "blocked" or event["event"] in ANSWERS:
            stopped = event["event"] == "blocked"
        if event["event"] in ("finished", "rebuilt"):
            continue
        gap = datetime.fromisoformat(end) - datetime.fromisoformat(event["at"])
        if stopped:
            waiting += round(gap.total_seconds())
        else:
            times[event["stage"]] += round(gap.total_seconds())
    return times, waiting


def _stages(events: list[dict], times: Counter) -> list[dict]:
    """Each stage in the order it was first reached, how often it ran and for how long."""
    entered = Counter(e["stage"] for e in events if e["event"] in ("started", "entered"))
    return [{"stage": s, "runs": n, "seconds": times[s]} for s, n in entered.items()]


def _not_measured(events: list[dict], agents: list[dict]) -> list[str]:
    """Stages an agent completed without its usage being recorded."""
    done = {e["stage"] for e in events if e["event"] in ("completed", "reviewed")}
    return sorted(done - {run["stage"] for run in agents})


def write(root: Path, job: dict) -> Path:
    """Write a finishing job's record; the caller commits it."""
    path = path_for(job["id"])
    (root / path).parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(build(root, {**job, "status": "done"}), indent=2)
    (root / path).write_text(text + "\n", encoding="utf-8")
    return path


def load_all(root: Path) -> list[dict]:
    """Every known run, newest first: committed records, and the jobs on this machine."""
    found = {}
    for path in (root / RUNS_DIR).glob("*.json"):
        found[path.stem] = json.loads(path.read_text(encoding="utf-8"))
    for job in job_mod.list_jobs(root):
        found[job["id"]] = build(root, job)
    return sorted(found.values(), key=lambda run: run["started"], reverse=True)


def load(root: Path, job_id: str) -> dict:
    """One run in full."""
    for run in load_all(root):
        if run["id"] == job_id:
            return run
    raise record.JobError(f"no run {job_id}; list them with: factoryctl runs")


LISTED = ("id", "type", "status", "factory", "working_seconds", "waiting_seconds")
LISTED += ("gate_failures", "review_rounds", "stops", "followups", "tokens", "not_measured")
AVERAGED = ("working_seconds", "waiting_seconds", "gate_failures", "review_rounds", "stops")


def compare(root: Path) -> dict:
    """Every run in short, and averages of finished ones per factory build and job type."""
    runs = load_all(root)
    groups: dict[tuple[str, str], list[dict]] = {}
    for run in runs:
        if run["status"] == "done":
            groups.setdefault((run["factory"]["build"], run["type"]), []).append(run)
    return {
        "runs": [{key: run.get(key) for key in LISTED} for run in runs],
        "averages": [_average(*key, group) for key, group in groups.items()],
    }


def _average(build_: str, type_: str, group: list[dict]) -> dict:
    """Averages of like jobs. Tokens leave out runs with a stage that was not measured."""
    measured = [run["tokens"] for run in group if not run["not_measured"]]
    return {
        "build": build_,
        "type": type_,
        "jobs": len(group),
        **{key: round(sum(run[key] for run in group) / len(group), 1) for key in AVERAGED},
        "tokens": {n: round(sum(t[n] for t in measured) / len(measured)) for n in COUNTS}
        if measured
        else None,
    }


def markdown(run: dict) -> list[str]:
    """The run as pull request lines: a row per agent run, then the totals."""
    lines = ["| Stage | Agent | Model | Time | New input | Cached input | Output |"]
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    for a in run["agents"]:
        counts = " | ".join(f"{a[name]:,}" for name in COUNTS)
        lines.append(
            f"| {a['stage']} | {a['agent']} | {', '.join(a['models'])} "
            f"| {duration(a['seconds'])} | {counts} |"
        )
    totals = " | ".join(f"{run['tokens'][name]:,}" for name in COUNTS)
    lines += [f"| **Total** | | | {duration(run['working_seconds'])} | {totals} |", ""]
    lines.append(
        f"The total time includes the gate. The job also waited {duration(run['waiting_seconds'])} "
        f"for a person, in {run['stops']} stop(s). Tokens leave out the session that ran the job."
    )
    if run["not_measured"]:
        lines.append(f"Tokens not measured for: {', '.join(run['not_measured'])}.")
    lines.append(f"Factory {run['factory']['version']}, build {run['factory']['build']}.")
    return lines


def duration(total: int) -> str:
    """Seconds as '45s', '3m 20s' or '2h 5m'."""
    minutes, rest = divmod(total, 60)
    if minutes >= 60:
        return f"{minutes // 60}h {minutes % 60}m"
    return f"{minutes}m {rest}s" if minutes else f"{rest}s"
