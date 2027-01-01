"""Close a job: commit its spec entry and run record, and write the pull request body."""

import json
from pathlib import Path

from factory import checks, git, record, runs
from factory import job as job_mod
from factory import spec as spec_mod


def run(root: Path, job_id: str) -> dict:
    """Finish a job at its finish stage; returns the job and the PR body path."""
    job = job_mod.load(root, job_id)
    if job["stage"] != "finish" or job["status"] != "running":
        raise record.JobError(f"job is at '{job['stage']}' ({job['status']}), not at finish")
    if not git.is_clean(root):
        raise record.JobError("the working tree is not clean; commit or discard changes first")
    _record_spec(root, job)
    body = body_path(root, job)
    text = followup_section(root, job) if job.get("followups") else pr_body(root, job)
    body.write_text(text, encoding="utf-8")
    job["status"] = "done"
    job_mod._event(job, "finished")
    job_mod.save(root, job)
    return {
        "job": job,
        "pr_body": str(body),
        "retro": needs_retro(job),
    }


def body_path(root: Path, job: dict) -> Path:
    """The pull request's text, or the section that the latest follow-up adds to it."""
    number = job.get("followups")
    name = f"pr-followup-{number}.md" if number else "pr.md"
    return record.job_dir(root, job["id"]) / name


def followup_section(root: Path, job: dict) -> str:
    """What a follow-up did. Its first line marks it, so it is added only once."""
    run = runs.build(root, {**job, "status": "done"})
    commits = git.run(root, "log", "--reverse", "--format=- %h %s", f"{job['scan_base']}..HEAD")
    lines = [
        f"<!-- factory follow-up {job['followups']} -->",
        f"## Follow-up {job['followups']}",
        "",
        "The gate passed again. Commits:",
        *commits.splitlines(),
        "",
        "Reviews of these changes:",
        *_verdicts(job),
        "",
        "Needs a person before merge:",
        *([f"- {flag}" for flag in job["flags"]] or ["- Nothing new flagged by the gate."]),
        "",
        f"The job so far: {runs.duration(run['working_seconds'])} of work, "
        f"{run['tokens']['input']:,} new input, {run['tokens']['cached']:,} cached input and "
        f"{run['tokens']['output']:,} output tokens.",
    ]
    return "\n".join(lines) + "\n"


def _record_spec(root: Path, job: dict) -> None:
    path = root / "factory.json"
    manifest = json.loads(path.read_text())
    entry = {
        "id": job["id"],
        "title": job["title"],
        "spec": job["spec"],
    }
    if not record.is_fix(job):
        entry["plan"] = record.plan_path(job["id"]).as_posix()
    manifest["specs"] = [s for s in manifest.get("specs", []) if s["id"] != job["id"]] + [entry]
    path.write_text(json.dumps(manifest, indent=2) + "\n")
    git.run(root, "add", "factory.json", runs.write(root, job).as_posix())
    git.run(root, "commit", "-m", f"chore(factory): record {job['id']}")


def needs_retro(job: dict) -> bool:
    """A retro is worth it when the job needed fixes or a person."""
    fixed = job["gate_failures"] > 0 or job["review_round"] > 1
    return fixed or bool(job["notes"]) or bool(job.get("followups"))


def pr_body(root: Path, job: dict) -> str:
    """Markdown for the pull request, in the order of the app's pull request template."""
    lines = [
        "## Why",
        _goal(root, job),
        "",
        "## What changed",
        *_commits(root, job),
        "",
        f"- Spec: `{job['spec']}`",
        f"- Plan: {_plan(job)}",
        f"- Layers: {', '.join(job['layers'])}",
        "",
        "## Tests",
        *_tests(job),
        "",
        f"The gate passed after {job['gate_failures']} failed run(s).",
        "",
        "### Acceptance criteria",
        *_coverage(root, job),
        "",
        "## Reviews",
        f"Rounds: {job['review_round']}",
        "",
        *_verdicts(job),
    ]
    lines += ["", "## Needs a person before merge"]
    decisions = [f"decision to confirm: `{p}`" for p in checks.decision_records(root, job)]
    lines += [f"- {item}" for item in [*decisions, *job["flags"]]] or [
        "- Nothing flagged by the gate."
    ]
    if job["notes"]:
        lines += [
            "",
            "## Decisions made by a person during the job",
            *[f"- ({record.note_stage(n)}) {record.note_text(n)}" for n in job["notes"]],
        ]
    lines += ["", "## Run", *runs.markdown(runs.build(root, {**job, "status": "done"}))]
    lines += ["", f"Files changed: {len(git.changed_files(root, job['base']))}"]
    return "\n".join(lines) + "\n"


def _goal(root: Path, job: dict) -> str:
    """The spec's own words for why this exists."""
    _, body = spec_mod.parse_front_matter((root / job["spec"]).read_text(encoding="utf-8"))
    return spec_mod.COMMENT.sub("", spec_mod.sections(body).get("Goal", "")).strip()


def _commits(root: Path, job: dict) -> list[str]:
    """What the job committed, oldest first, without the factory's own bookkeeping."""
    log = git.run(root, "log", "--reverse", "--format=- %s (%h)", f"{job['base']}..HEAD")
    return [line for line in log.splitlines() if not line.startswith("- chore(factory):")]


def _tests(job: dict) -> list[str]:
    """What the last gate ran, from its own record: nobody types these results."""
    tested = job.get("tested")
    if tested is None:
        return ["The gate left no record of its checks; see the checks on this pull request."]
    rows = [
        f"| `{check['command']}` | {', '.join(check['steps']) or '-'} | passed |"
        for check in tested["checks"]
    ]
    return [
        f"Run by the gate on commit {tested['commit'][:12]}:",
        "",
        "| Check | Steps it ran | Result |",
        "| --- | --- | --- |",
        *rows,
    ]


def _plan(job: dict) -> str:
    return (
        "none (small fix)" if record.is_fix(job) else f"`{record.plan_path(job['id']).as_posix()}`"
    )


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
