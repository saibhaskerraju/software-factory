"""Close a job: commit its spec entry and run record, and write the pull request body."""

import json
from pathlib import Path

from factory import checks, git, record, runs
from factory import job as job_mod


def run(root: Path, job_id: str) -> dict:
    """Finish a job at its finish stage; returns the job and the PR body path."""
    job = job_mod.load(root, job_id)
    if job["stage"] != "finish" or job["status"] != "running":
        raise record.JobError(f"job is at '{job['stage']}' ({job['status']}), not at finish")
    if not git.is_clean(root):
        raise record.JobError("the working tree is not clean; commit or discard changes first")
    _record_spec(root, job)
    body = record.job_dir(root, job_id) / "pr.md"
    body.write_text(pr_body(root, job))
    job["status"] = "done"
    job_mod._event(job, "finished")
    job_mod.save(root, job)
    return {
        "job": job,
        "pr_body": str(body),
        "title": f"{job['id']}: {job['title']}",
        "retro": needs_retro(job),
    }


def _record_spec(root: Path, job: dict) -> None:
    path = root / "factory.json"
    manifest = json.loads(path.read_text())
    entry = {
        "id": job["id"],
        "title": job["title"],
        "spec": job["spec"],
    }
    if not record.is_fix(job):
        entry["plan"] = str(record.plan_path(job["id"]))
    manifest["specs"] = [s for s in manifest.get("specs", []) if s["id"] != job["id"]] + [entry]
    path.write_text(json.dumps(manifest, indent=2) + "\n")
    git.run(root, "add", "factory.json", runs.write(root, job).as_posix())
    git.run(root, "commit", "-m", f"chore(factory): record {job['id']}")


def needs_retro(job: dict) -> bool:
    """A retro is worth it when the job needed fixes or a person."""
    return job["gate_failures"] > 0 or job["review_round"] > 1 or bool(job["notes"])


def pr_body(root: Path, job: dict) -> str:
    """Markdown for the pull request: links, coverage, gate, reviews, what needs a person."""
    lines = [
        f"## {job['id']}: {job['title']}",
        "",
        f"- Spec: `{job['spec']}`",
        f"- Plan: {_plan(job)}",
        f"- Layers: {', '.join(job['layers'])}",
        f"- Gate: passed after {job['gate_failures']} failed run(s)",
        f"- Review rounds: {job['review_round']}",
        "",
        "### Acceptance criteria",
        *_coverage(root, job),
        "",
        "### Reviews",
        *_verdicts(job),
    ]
    lines += ["", "### Needs a person before merge"]
    decisions = [f"decision to confirm: `{p}`" for p in checks.decision_records(root, job)]
    lines += [f"- {item}" for item in [*decisions, *job["flags"]]] or [
        "- Nothing flagged by the gate."
    ]
    if job["notes"]:
        lines += [
            "",
            "### Decisions made by a person during the job",
            *[f"- ({record.note_stage(n)}) {record.note_text(n)}" for n in job["notes"]],
        ]
    lines += ["", "### Run", *runs.markdown(runs.build(root, {**job, "status": "done"}))]
    lines += ["", f"Files changed: {len(git.changed_files(root, job['base']))}"]
    return "\n".join(lines) + "\n"


def _plan(job: dict) -> str:
    return "none (small fix)" if record.is_fix(job) else f"`{record.plan_path(job['id'])}`"


def _coverage(root: Path, job: dict) -> list[str]:
    """Each criterion and the test files this job added lines to that name it."""
    rows = ["| Criterion | Tests |", "| --- | --- |"]
    for ac, files in checks.criteria_tests(root, job).items():
        rows.append(f"| {ac} | {', '.join(f'`{f}`' for f in files) or 'none'} |")
    return rows


def _verdicts(job: dict) -> list[str]:
    reviewed = [e for e in job["events"] if e["event"] == "reviewed"]
    if not reviewed:
        return ["- No review recorded."]
    latest = json.loads(reviewed[-1]["detail"])
    return [f"- {reviewer}: {verdict}" for reviewer, verdict in latest.items()]
