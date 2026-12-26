"""The checks an agent's work must pass before factoryctl moves the job on."""

import re
from pathlib import Path

from factory import git, impact, paths, record, slop
from factory import spec as spec_mod

DECISION = re.compile(r"decision/\d{3}-[a-z0-9]+(?:-[a-z0-9]+)*\.md")
DECISIONS_SECTION = "Decision records"
VERDICT = re.compile(r"Verdict:\s*(pass|fail-tests|fail)", re.IGNORECASE)


def mentions(text: str, criterion: str) -> bool:
    """True when text names the criterion: AC1, ac1 or test_ac1_x, but not AC10 or vac1."""
    pattern = rf"(?<![A-Za-z0-9]){criterion}(?![0-9])"
    return re.search(pattern, text, re.IGNORECASE) is not None


def _check_plan(root: Path, job: dict) -> None:
    path = root / record.plan_path(job["id"])
    if not path.exists():
        raise record.JobError(f"the planner must write {record.plan_path(job['id'])}")
    text = path.read_text(encoding="utf-8")
    missing = [ac for ac in job["criteria"] if not mentions(text, ac)]
    if missing:
        raise record.JobError(
            f"the plan does not map these criteria to tests: {', '.join(missing)}"
        )
    if "## Tasks" not in text:
        raise record.JobError("the plan needs a '## Tasks' section")
    _declared(text)
    _check_decisions(root, job, text)
    if job.get("plan_review") == "revise":
        _check_plan_changed(root, job)


def _check_decisions(root: Path, job: dict, plan: str) -> None:
    """The plan lists every decision record it adds, or 'none'; existing ones never change."""
    text = spec_mod.sections(plan).get(DECISIONS_SECTION, "").strip()
    named = set(DECISION.findall(text))
    if not named and text.strip("-* .").lower() != "none":
        raise record.JobError(
            f"the plan needs a '## {DECISIONS_SECTION}' section: write 'none', or list each new "
            "decision/NNN-<slug>.md"
        )
    changed = [p for p in git.changed_files(root, job["base"]) if p.startswith("decision/")]
    added = set(decision_records(root, job))
    rewritten = sorted(set(changed) - added)
    if rewritten:
        raise record.JobError(
            f"decision records do not change: {', '.join(rewritten)}. Add a new one instead"
        )
    if named != added:
        raise record.JobError(
            f"the plan names {sorted(named) or 'no decision records'} but the job adds "
            f"{sorted(added) or 'none'}; make them match and commit"
        )


def decision_records(root: Path, job: dict) -> list[str]:
    """The decision records this job adds."""
    return [p for p in git.changed_files(root, job["base"], "A") if p.startswith("decision/")]


def _declared(plan: str) -> list[str]:
    try:
        return impact.declared(plan)
    except impact.ImpactError as error:
        raise record.JobError(str(error)) from error


def plan_impact(root: Path, job: dict) -> list[str]:
    """What the job's plan says it changes that a person decides on."""
    path = root / record.plan_path(job["id"])
    return _declared(path.read_text(encoding="utf-8"))


def unapproved_changes(root: Path, job: dict) -> list[str]:
    """What the job's diff changes that a person decides on and has not approved."""
    found = impact.changed(git.changed_files(root, job["base"]))
    return [area for area in found if area not in job.get("approved_changes", [])]


def _check_plan_changed(root: Path, job: dict) -> None:
    """A plan sent back must come back different."""
    path = record.plan_path(job["id"]).as_posix()
    if path not in git.changed_files(root, job["stage_start"]):
        raise record.JobError(
            f"a person asked for changes to the plan, but {path} is the same; make the changes "
            "listed in the brief and commit, or report BLOCKED with the reason"
        )


def _check_tests(root: Path, job: dict) -> None:
    changed = git.changed_files(root, job["stage_start"])
    not_tests = [p for p in changed if not paths.is_test(p)]
    if not_tests:
        raise record.JobError(
            f"the test-writer may only change tests; also changed: {', '.join(not_tests)}"
        )
    if job["stage"] == "fix-tests":
        return
    missing = [ac for ac, files in criteria_tests(root, job).items() if not files]
    if missing:
        raise record.JobError(
            f"no test this job added names these criteria: {', '.join(missing)}. "
            "Tests from earlier specs do not count: every spec numbers from AC1"
        )


def criteria_tests(root: Path, job: dict) -> dict[str, list[str]]:
    """Each criterion and the test files whose lines added by this job name it."""
    added = slop.added_lines(git.diff(root, job["base"]))
    texts = {path: "\n".join(lines) for path, lines in added.items() if paths.is_test(path)}
    return {
        ac: sorted(path for path, text in texts.items() if mentions(text, ac))
        for ac in job["criteria"]
    }


def _check_build(root: Path, job: dict) -> None:
    if job["tests_commit"] is not None:
        _check_tests_untouched(root, job)
    _check_layer(root, job)


def _check_tests_untouched(root: Path, job: dict) -> None:
    touched = changed_tests(root, job)
    if touched:
        raise record.JobError(
            "builders may not change tests; revert: "
            + ", ".join(touched)
            + ". If a test is wrong, report WRONG TEST with the reason."
        )


def changed_tests(root: Path, job: dict) -> list[str]:
    """Test files that changed since the test-writer finished."""
    return [p for p in git.changed_files(root, job["tests_commit"]) if paths.is_test(p)]


def _check_layer(root: Path, job: dict) -> None:
    """A build stage changes only its own layer; fix stages may change any.

    Tests have their own rule, so one that a person chose to keep is no stray here.
    """
    layer = job["stage"].partition(":")[2]
    if not layer:
        return
    stray = [
        path
        for path in git.changed_files(root, job["stage_start"])
        if paths.layer_of(path) not in (None, layer)
        and path not in slop.GENERATED
        and not paths.is_test(path)
    ]
    if stray:
        raise record.JobError(
            f"build:{layer} may only change the {layer} layer; also changed: "
            f"{', '.join(stray)}. Revert them, or report BLOCKED if the plan needs them"
        )


CHECKS = {
    "plan": _check_plan,
    "tests": _check_tests,
    "fix-tests": _check_tests,
    "build": _check_build,
    "fix": _check_build,
}


def read_verdicts(root: Path, job: dict) -> dict[str, str]:
    """Each reviewer's verdict for this round; refuse if a file or verdict is missing."""
    verdicts = {}
    for reviewer in job["reviewers"]:
        path = root / record.review_path(job, reviewer)
        verdict = verdict_of(path.read_text(encoding="utf-8")) if path.exists() else None
        if verdict is None:
            raise record.JobError(
                f"{reviewer} must write {record.review_path(job, reviewer)} whose last line is "
                "'Verdict: pass', 'Verdict: fail' or 'Verdict: fail-tests'"
            )
        verdicts[reviewer] = verdict
    return verdicts


def verdict_of(text: str) -> str | None:
    """The verdict on a review's last non-empty line; a verdict anywhere else does not count."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    match = VERDICT.fullmatch(lines[-1]) if lines else None
    return match.group(1).lower() if match else None
