"""The brief: the one file an agent reads first, with its task, inputs and lessons."""

from pathlib import Path

from factory import lessons, record, screens

# Where the template's `task e2e` leaves a picture of each passing test's last screen.
SCREENSHOTS = Path("frontend/test-results/screens")


def _posix(path: Path | str) -> str:
    """A repo-relative path as agents and reports should see it, on any host."""
    return str(path).replace("\\", "/")


def write_brief(root: Path, job: dict, agent: str) -> Path:
    """The single file an agent reads first: what to do, inputs, lessons."""
    lines = [
        f"# Brief: {agent}, job {job['id']} ({job['title']})",
        "",
        f"- Stage: {job['stage']}"
        + (f" (review round {job['review_round']})" if job["stage"] == "review" else ""),
        f"- Spec (approved, read-only): {_posix(job['spec'])}",
        f"- Plan: {_plan(job)}",
        f"- Layers: {', '.join(job['layers'])}",
        f"- Acceptance criteria: {', '.join(job['criteria'])}",
        f"- Branch: {job['branch']} (base {job['base'][:12]})",
        "",
        "## Your task",
        STAGE_TASKS.get(_task(job), "").format(
            layer=job["stage"].partition(":")[2],
            review=record.review_path(job, agent).as_posix(),
            base=job["base"],
        ),
    ]
    lines += _brief_context(root, job, agent)
    path = record.job_dir(root, job["id"]) / f"brief-{agent}.md"
    path.write_text("\n".join(lines) + "\n")
    return path


def _plan(job: dict) -> str:
    """The plan's path, or what stands in for it when there is none."""
    if record.is_fix(job):
        return "none, this is a small fix: the spec says everything. Change as little as possible"
    return _posix(record.plan_path(job["id"]))


def _task(job: dict) -> str:
    """Which of STAGE_TASKS the job's stage asks for."""
    if job["stage"] == "plan" and job.get("plan_review") == "revise":
        return "revise-plan"
    kind = record.kind(job["stage"])
    return f"{kind}-small-fix" if record.is_fix(job) and kind in ("tests", "build") else kind


def _brief_context(root: Path, job: dict, agent: str) -> list[str]:
    """Findings to fix, gate flags, a person's answers and lessons, when there are any."""
    lines: list[str] = []
    lines += _pictures(root, job, agent)
    if job["fix_inputs"] and job["stage"] in ("fix", "fix-tests"):
        findings = [f"- {_posix(p)}" for p in job["fix_inputs"]]
        lines += ["", "## Fix these findings", *findings]
    if job["flags"] and job["stage"] == "review":
        lines += ["", "## Gate flags to answer", *[f"- {f}" for f in job["flags"]]]
    if job["stage"] == "review" and job.get("reviewed_head"):
        lines += _since_last_review(root, job, agent)
    if job["stage"] == "review" and job.get("followup_input"):
        lines += [
            "",
            "## Asked for on the pull request",
            f"Check that the job dealt with each item in {job['followup_input']}.",
        ]
    open_notes = [n for n in job["notes"] if not record.spent(n)]
    if open_notes:
        lines += [
            "",
            "## Answers from a person",
            *[f"- ({record.note_stage(n)}) {record.note_text(n)}" for n in open_notes],
        ]
    found = lessons.for_agent(root, agent, tuple(job["layers"]))
    if found:
        lines += ["", "## Lessons from earlier jobs", *[f"- {text}" for text in found]]
    return lines


def _pictures(root: Path, job: dict, agent: str) -> list[str]:
    """How the screens should look and do look, for the agents that plan, build or judge them."""
    sees_target = agent in ("planner", "ui-reviewer") or job["stage"] in ("build:web", "fix")
    if "web" not in job["layers"] or not sees_target:
        return []
    lines: list[str] = []
    if wanted := _listed(root, screens.pictures((root / job["spec"]).parent)):
        lines += [
            "",
            "## Reference images",
            "How a person wants these screens to look. The spec's 'Screens' section says what "
            "each one is for and their order. Open each one. Match the layout and "
            "style, not the exact pixels or sample text; where one contradicts the spec, the "
            "spec wins.",
            *wanted,
        ]
    if job["stage"] in ("review", "fix"):
        taken = _listed(root, screens.images(root / SCREENSHOTS)) or [
            "- none: this app's `task e2e` takes none"
        ]
        lines += ["", "## Screenshots from the last gate", *taken]
    return lines


def _listed(root: Path, files: list[Path]) -> list[str]:
    """Files of the app as list items."""
    return [f"- {_posix(path.relative_to(root))}" for path in files]


def _since_last_review(root: Path, job: dict, reviewer: str) -> list[str]:
    """Round 2 on: read the fix, not the whole job again."""
    head, earlier = job["reviewed_head"], record.review_path(job, reviewer, job["review_round"] - 1)
    if not (root / earlier).is_file():
        return [
            "",
            "## Since the last review",
            f"This job was reviewed up to {head[:12]}, and passed. Run `git diff {head}..HEAD` "
            "and review all of that. Read other code only where it touches it or calls it.",
        ]
    return [
        "",
        "## Since your last review",
        f"You reviewed this job up to {head[:12]} in {_posix(earlier)}. "
        "Do not re-read every changed file.",
        f"1. Run `git diff {head}..HEAD`: that is the fix. Review all of it.",
        "2. Check that each finding in your last file is fixed; list any that are not.",
        f"3. Read code from the full diff (`git diff {job['base']}...HEAD`) only where "
        "the fix touches it or calls it.",
    ]


STAGE_TASKS = {
    "plan": "Write the plan for this spec to the plan path, then commit it.",
    "revise-plan": "A person read your plan and wants changes: see 'Answers from a person' below. "
    "Edit the plan at the plan path to make every change asked for, keep the rest, then commit it.",
    "tests": "Write failing tests for every acceptance criterion as the plan maps them, "
    "then commit them. Change only test files.",
    "tests-small-fix": "Write failing tests for every acceptance criterion, placed as the layers' "
    "CLAUDE.md files say, then commit them. Change only test files.",
    "fix-tests": "Fix the tests the gate or the reviewers found wrong or missing, "
    "then commit. For a coverage failure, test the behaviour in the lines it names. "
    "A builder's report of a wrong test is a claim, not an order: check it against the spec, and "
    "never make a test ask for less than its criterion. "
    "Change only test files. Commit nothing if every test is right.",
    "build": "Implement the plan's tasks for the '{layer}' layer until that layer's tests "
    "pass, then commit. Never change tests.",
    "build-small-fix": "Make the smallest change in the '{layer}' layer that meets the spec and "
    "passes that layer's tests, then commit. If this layer needs no change, commit nothing. "
    "Never change tests.",
    "fix": "Fix every finding listed below, then commit. Never change tests.",
    "review": "Review the diff from {base} to HEAD against the spec and the standards, "
    "and write your findings to {review}. End the file with one line: "
    "'Verdict: pass', 'Verdict: fail' or 'Verdict: fail-tests'.",
}
