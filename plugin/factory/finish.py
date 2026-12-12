"""Close a job: record the spec in factory.json and write the pull request body."""

import json
from pathlib import Path

from factory import git
from factory import job as job_mod


def run(root: Path, job_id: str) -> dict:
    """Finish a job at its finish stage; returns the job and the PR body path."""
    job = job_mod.load(root, job_id)
    if job["stage"] != "finish" or job["status"] != "running":
        raise job_mod.JobError(f"job is at '{job['stage']}' ({job['status']}), not at finish")
    if not git.is_clean(root):
        raise job_mod.JobError("the working tree is not clean; commit or discard changes first")
    _record_spec(root, job)
    body = job_mod.job_dir(root, job_id) / "pr.md"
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
        "plan": str(job_mod.plan_path(job["id"])),
    }
    manifest["specs"] = [s for s in manifest.get("specs", []) if s["id"] != job["id"]] + [entry]
    path.write_text(json.dumps(manifest, indent=2) + "\n")
    git.run(root, "add", "factory.json")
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
        f"- Plan: `{job_mod.plan_path(job['id'])}`",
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
    lines += [f"- {flag}" for flag in job["flags"]] or ["- Nothing flagged by the gate."]
    if job["notes"]:
        lines += [
            "",
            "### Decisions made by a person during the job",
            *[f"- ({job_mod.note_stage(n)}) {job_mod.note_text(n)}" for n in job["notes"]],
        ]
    lines += ["", f"Files changed: {len(git.changed_files(root, job['base']))}"]
    return "\n".join(lines) + "\n"


def _coverage(root: Path, job: dict) -> list[str]:
    """Each criterion and the test files that name it."""
    files = [f for f in git.run(root, "ls-files").splitlines() if job_mod.paths.is_test(f)]
    texts = {f: (root / f).read_text(encoding="utf-8", errors="replace") for f in files}
    rows = ["| Criterion | Tests |", "| --- | --- |"]
    for ac in job["criteria"]:
        found = [f"`{f}`" for f, text in texts.items() if job_mod.mentions(text, ac)]
        rows.append(f"| {ac} | {', '.join(found) or 'none'} |")
    return rows


def _verdicts(job: dict) -> list[str]:
    reviewed = [e for e in job["events"] if e["event"] == "reviewed"]
    if not reviewed:
        return ["- No review recorded."]
    latest = json.loads(reviewed[-1]["detail"])
    return [f"- {reviewer}: {verdict}" for reviewer, verdict in latest.items()]
