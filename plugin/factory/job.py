"""The job state machine. It is the only writer of job.json.

A job moves plan -> tests -> build:<layer>... -> gate -> review -> finish.
Failures insert fix stages; caps and repeated failures hand the job to a person.
Agents report back through the orchestrator; this module checks their work
before a job may move on.
"""

import json
import re
import time
from datetime import UTC, datetime
from pathlib import Path

from factory import config, git, lessons, paths, routing, slop
from factory import spec as spec_mod

JOBS_DIR = Path(".factory/jobs")
PLANS_DIR = Path("docs/plans")
SPECS_DIR = Path("docs/specs")
VERDICT = re.compile(r"Verdict:\s*(pass|fail-tests|fail)", re.IGNORECASE)


class JobError(Exception):
    """The requested step is not allowed now; the message says what to do."""


def job_dir(root: Path, job_id: str) -> Path:
    """Local, uncommitted folder holding a job's state, briefs and reports."""
    return root / JOBS_DIR / job_id


def load(root: Path, job_id: str) -> dict:
    """Read a job's state."""
    path = job_dir(root, job_id) / "job.json"
    if not path.exists():
        raise JobError(f"no job {job_id}; start it with: factoryctl start <spec>")
    return json.loads(path.read_text())


def save(root: Path, job: dict) -> None:
    """Write a job's state. Only this package calls it."""
    path = job_dir(root, job["id"]) / "job.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(job, indent=2) + "\n")


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _event(job: dict, event: str, detail: str = "") -> None:
    job["events"].append({"at": _now(), "stage": job["stage"], "event": event, "detail": detail})


def plan_path(job_id: str) -> Path:
    """Where the planner writes the plan for a job."""
    return PLANS_DIR / f"{job_id}.md"


def mentions(text: str, criterion: str) -> bool:
    """True when text names the criterion: AC1, ac1 or test_ac1_x, but not AC10 or vac1."""
    pattern = rf"(?<![A-Za-z0-9]){criterion}(?![0-9])"
    return re.search(pattern, text, re.IGNORECASE) is not None


# --------------------------------------------------------------------------- start


def start(root: Path, spec_path: Path) -> dict:
    """Validate an approved spec against the app and open a job on a new branch."""
    app = config.load(root)
    spec = spec_mod.load(spec_path)
    _check_spec_fits_app(root, spec, app)
    if (job_dir(root, spec.id) / "job.json").exists():
        raise JobError(f"job {spec.id} exists; continue it with: factoryctl next {spec.id}")
    if not git.is_clean(root):
        raise JobError("working tree has uncommitted changes; commit or stash them first")
    git.exclude(root, ".factory/")
    branch = f"factory/{spec.id}"
    git.run(root, "checkout", "-b", branch)
    job = _new_job(root, spec, branch)
    _event(job, "started", f"layers={','.join(spec.layers)}")
    save(root, job)
    return job


def _new_job(root: Path, spec: spec_mod.Spec, branch: str) -> dict:
    """Initial state of a job: first stage, queue, counters and empty history."""
    stages = routing.stages(spec.layers)
    head = git.head(root)
    return {
        "id": spec.id,
        "title": spec.title,
        "spec": spec.path.relative_to(root).as_posix(),
        "fingerprint": spec.fingerprint,
        "layers": list(spec.layers),
        "criteria": list(spec.criteria),
        "reviewers": routing.reviewers(spec.layers),
        "branch": branch,
        "base": head,
        "stage": stages[0],
        "queue": stages[1:],
        "stage_start": head,
        "status": "running",
        "blocked_reason": None,
        "plan_review": None,  # "waiting" for a person, or "revise" while the plan is reworked
        "tests_commit": None,
        "gate_failures": 0,
        "last_gate_signature": None,
        "review_round": 1,
        "reviewed_head": None,
        "fix_inputs": [],
        "flags": [],
        "notes": [],
        "events": [],
    }


def _check_spec_fits_app(root: Path, spec: spec_mod.Spec, app: config.AppConfig) -> None:
    expected = (root / SPECS_DIR / spec.id / "spec.md").resolve()
    if spec.path.resolve() != expected:
        raise JobError(f"the spec must live at {expected.relative_to(root.resolve())}")
    if spec.app != app.name:
        raise JobError(f"spec is for app '{spec.app}' but this repo is '{app.name}'")
    missing = set(spec.layers) - set(app.layers)
    if missing:
        raise JobError(
            f"spec needs layers this app does not have: {', '.join(sorted(missing))}. "
            "Adding a layer is a decision for a person, not the factory."
        )
    tracked = git.run(root, "ls-files", str(spec.path.resolve().relative_to(root.resolve())))
    if not tracked.strip():
        raise JobError("commit the approved spec before starting the job")


# ---------------------------------------------------------------------------- next


def next_action(root: Path, job_id: str) -> dict:
    """What the orchestrator must do now. Writes the brief for agent stages."""
    job = _check_fingerprint(root, load(root, job_id))
    if job["status"] == "blocked":
        return {"action": "human", "job": job_id, "reason": job["blocked_reason"]}
    if job["status"] == "done":
        return {"action": "done", "job": job_id, "pr_body": str(job_dir(root, job_id) / "pr.md")}
    if job["status"] == "abandoned":
        return {"action": "abandoned", "job": job_id, "reason": job["blocked_reason"]}
    stage = job["stage"]
    if stage == "gate":
        return {"action": "gate", "job": job_id, "run": f"factoryctl gate {job_id}"}
    if stage == "review":
        return _review_action(root, job)
    if stage == "finish":
        return {"action": "finish", "job": job_id, "run": f"factoryctl finish {job_id}"}
    return _agent_action(root, job)


def _check_fingerprint(root: Path, job: dict) -> dict:
    """Block the job if the approved spec was edited since it started."""
    text = (root / job["spec"]).read_text(encoding="utf-8")
    if spec_mod.fingerprint(text) == job["fingerprint"] or job["status"] != "running":
        return job
    return block(
        root,
        job["id"],
        f"the spec changed after approval; run 'factoryctl reapprove {job['id']}' or restore it",
    )


def _agent_action(root: Path, job: dict) -> dict:
    agent = routing.agent_for(job["stage"])
    brief = write_brief(root, job, agent)
    return {
        "action": "agent",
        "job": job["id"],
        "stage": job["stage"],
        "agent": agent,
        "prompt": f"Factory job {job['id']}, stage {job['stage']}. "
        f"Read {brief.relative_to(root)} first and do exactly what it says.",
        "then": f"factoryctl complete {job['id']} {job['stage']}",
    }


def _review_action(root: Path, job: dict) -> dict:
    round_ = job["review_round"]
    outputs = {}
    for reviewer in job["reviewers"]:
        brief = write_brief(root, job, reviewer)
        outputs[reviewer] = {
            "prompt": f"Factory job {job['id']}, review round {round_}. "
            f"Read {brief.relative_to(root)} first and do exactly what it says.",
            "writes": str(review_path(job, reviewer).as_posix()),
        }
    return {
        "action": "review",
        "job": job["id"],
        "round": round_,
        "agents": outputs,
        "then": f"factoryctl complete {job['id']} review",
    }


def review_path(job: dict, reviewer: str, round_: int | None = None) -> Path:
    """Where a reviewer writes its findings for a round, the current one by default."""
    round_ = round_ or job["review_round"]
    return JOBS_DIR / job["id"] / "reviews" / f"{reviewer}-r{round_}.md"


# ------------------------------------------------------------------------ complete


def complete(root: Path, job_id: str, stage: str) -> dict:
    """Check an agent stage's output and advance; raise JobError if it is not done."""
    job = load(root, job_id)
    if job["status"] != "running":
        raise JobError(f"job is {job['status']}: {job['blocked_reason'] or ''}")
    if stage != job["stage"]:
        raise JobError(f"job is at stage '{job['stage']}', not '{stage}'")
    if stage == "review":
        return _complete_review(root, job)
    needs_approval = stage == "plan" and _plan_needs_approval(root, job)
    if not git.is_clean(root):
        raise JobError("commit the stage's work first; the working tree is not clean")
    CHECKS[_kind(stage)](root, job)
    if stage in ("tests", "fix-tests"):
        job["tests_commit"] = git.head(root)
    _event(job, "completed")
    _advance(root, job)
    if needs_approval:
        _wait_for_plan_approval(job)
        save(root, job)
    return job


def _plan_needs_approval(root: Path, job: dict) -> bool:
    """True with approve_plan set, and for a plan a person sent back, whatever the setting."""
    return config.load(root).approve_plan or job.get("plan_review") == "revise"


def _wait_for_plan_approval(job: dict) -> None:
    """A person reads the plan before any test is written."""
    job["plan_review"] = "waiting"
    _block(
        job,
        f"the plan is ready for you: read {plan_path(job['id']).as_posix()}. Approve it with "
        f"/factory:resume {job['id']} <notes>, send it back with "
        f"/factory:revise {job['id']} <what to change>, or reject it with "
        f"factoryctl abandon {job['id']} <reason>",
    )


def _kind(stage: str) -> str:
    return "build" if stage.startswith("build:") else stage


def _check_plan(root: Path, job: dict) -> None:
    path = root / plan_path(job["id"])
    if not path.exists():
        raise JobError(f"the planner must write {plan_path(job['id'])}")
    text = path.read_text(encoding="utf-8")
    missing = [ac for ac in job["criteria"] if not mentions(text, ac)]
    if missing:
        raise JobError(f"the plan does not map these criteria to tests: {', '.join(missing)}")
    if "## Tasks" not in text:
        raise JobError("the plan needs a '## Tasks' section")
    if job.get("plan_review") == "revise":
        _check_plan_changed(root, job)


def _check_plan_changed(root: Path, job: dict) -> None:
    """A plan sent back must come back different."""
    path = plan_path(job["id"]).as_posix()
    if path not in git.changed_files(root, job["stage_start"]):
        raise JobError(
            f"a person asked for changes to the plan, but {path} is the same; make the changes "
            "listed in the brief and commit, or report BLOCKED with the reason"
        )


def _check_tests(root: Path, job: dict) -> None:
    changed = git.changed_files(root, job["stage_start"])
    not_tests = [p for p in changed if not paths.is_test(p)]
    if not_tests:
        raise JobError(
            f"the test-writer may only change tests; also changed: {', '.join(not_tests)}"
        )
    if job["stage"] == "fix-tests":
        return
    missing = [ac for ac, files in criteria_tests(root, job).items() if not files]
    if missing:
        raise JobError(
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
    touched = [p for p in git.changed_files(root, job["tests_commit"]) if paths.is_test(p)]
    if touched:
        raise JobError(
            "builders may not change tests; revert: "
            + ", ".join(touched)
            + ". If a test is wrong, report BLOCKED with the reason."
        )


def _check_layer(root: Path, job: dict) -> None:
    """A build stage changes only its own layer; fix stages may change any."""
    layer = job["stage"].partition(":")[2]
    if not layer:
        return
    stray = [
        path
        for path in git.changed_files(root, job["stage_start"])
        if paths.layer_of(path) not in (None, layer) and path not in slop.GENERATED
    ]
    if stray:
        raise JobError(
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


def _read_verdicts(root: Path, job: dict) -> dict[str, str]:
    """Each reviewer's verdict for this round; refuse if a file or verdict is missing."""
    verdicts = {}
    for reviewer in job["reviewers"]:
        path = root / review_path(job, reviewer)
        verdict = verdict_of(path.read_text(encoding="utf-8")) if path.exists() else None
        if verdict is None:
            raise JobError(
                f"{reviewer} must write {review_path(job, reviewer)} whose last line is "
                "'Verdict: pass', 'Verdict: fail' or 'Verdict: fail-tests'"
            )
        verdicts[reviewer] = verdict
    return verdicts


def verdict_of(text: str) -> str | None:
    """The verdict on a review's last non-empty line; a verdict anywhere else does not count."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    match = VERDICT.fullmatch(lines[-1]) if lines else None
    return match.group(1).lower() if match else None


def _complete_review(root: Path, job: dict) -> dict:
    verdicts = _read_verdicts(root, job)
    _event(job, "reviewed", json.dumps(verdicts))
    failed = [r for r, v in verdicts.items() if v != "pass"]
    if not failed:
        _advance(root, job)
        return job
    if job["review_round"] >= config.load(root).max_review_rounds:
        _block(
            job, f"reviews still failing after {job['review_round']} rounds: {', '.join(failed)}"
        )
        save(root, job)
        return job
    job["fix_inputs"] = [review_path(job, r).as_posix() for r in failed]
    job["reviewed_head"] = git.head(root)
    job["review_round"] += 1
    fix = ["fix-tests"] if "fail-tests" in verdicts.values() else []
    _goto(root, job, [*fix, "fix", "gate", "review", "finish"])
    return job


# ------------------------------------------------------------------- transitions


def _advance(root: Path, job: dict) -> None:
    _spend_notes(job)
    _goto(root, job, job["queue"])


def _spend_notes(job: dict) -> None:
    """Spend the answers that unblocked this stage; it is done, so they are history.

    Only a completing stage spends them, so a rewind before the stage runs again
    leaves the answer standing.
    """
    for note in job["notes"]:
        if isinstance(note, dict) and note["stage"] == job["stage"]:
            note["spent"] = True


def _goto(root: Path, job: dict, stages: list[str]) -> None:
    job["stage"], job["queue"] = stages[0], stages[1:]
    job["stage_start"] = git.head(root)
    _event(job, "entered")
    save(root, job)


def _block(job: dict, reason: str) -> None:
    job["status"] = "blocked"
    job["blocked_reason"] = reason
    _event(job, "blocked", reason)


def block(root: Path, job_id: str, reason: str) -> dict:
    """Hand the job to a person with a reason."""
    job = load(root, job_id)
    _block(job, reason)
    save(root, job)
    return job


def note(root: Path, job_id: str, text: str) -> dict:
    """A person's comment while the job runs: it reaches the next agent's brief."""
    job = load(root, job_id)
    if job["status"] in ("done", "abandoned"):
        raise JobError(f"job is {job['status']}; a note would reach no agent")
    stage = (job["queue"] or [job["stage"]])[0] if job["status"] == "running" else job["stage"]
    job["notes"].append({"text": text, "stage": stage, "spent": False})
    _event(job, "noted", text)
    save(root, job)
    return job


def abandon(root: Path, job_id: str, reason: str) -> dict:
    """A person stops the job for good. Its branch and commits stay as they are."""
    job = load(root, job_id)
    if job["status"] in ("done", "abandoned"):
        raise JobError(f"job is already {job['status']}")
    job["status"], job["blocked_reason"] = "abandoned", reason
    _event(job, "abandoned", reason)
    save(root, job)
    return job


def note_text(note: object) -> str:
    """An answer's text. A note from an older job file is a plain string."""
    return note["text"] if isinstance(note, dict) else str(note)


def note_stage(note: object) -> str:
    """The stage an answer unblocked, or "earlier" for a note from an older job file."""
    return note["stage"] if isinstance(note, dict) else "earlier"


def _spent(note: object) -> bool:
    return bool(note["spent"]) if isinstance(note, dict) else False


def resume(root: Path, job_id: str, note: str) -> dict:
    """A person answered; record the answer for the next agent and continue."""
    job = load(root, job_id)
    if job["status"] != "blocked":
        raise JobError("job is not blocked")
    job["status"], job["blocked_reason"] = "running", None
    if job.get("plan_review") == "waiting":
        job["plan_review"] = None
    job["notes"].append({"text": note, "stage": job["stage"], "spent": False})
    if job["stage"] == "gate":
        job["gate_failures"], job["last_gate_signature"] = 0, None
    _event(job, "resumed", note)
    save(root, job)
    return job


def revise(root: Path, job_id: str, changes: str) -> dict:
    """A person read the plan and wants changes: the planner reworks it, then they read it again."""
    job = load(root, job_id)
    if job["status"] != "blocked" or job.get("plan_review") != "waiting":
        raise JobError("no plan is waiting for approval; answer a block with: factoryctl resume")
    if not changes.strip():
        raise JobError("say what to change in the plan")
    job.update(status="running", blocked_reason=None, plan_review="revise")
    job["notes"].append({"text": changes, "stage": "plan", "spent": False})
    _event(job, "plan-sent-back", changes)
    _goto(root, job, routing.stages(tuple(job["layers"])))
    return job


def wait_for_person(root: Path, job_id: str, seconds: float, poll: float = 2.0) -> dict:
    """Return once the job is no longer blocked (a person answered), or after seconds."""
    deadline = time.monotonic() + seconds
    job = load(root, job_id)
    while job["status"] == "blocked" and time.monotonic() < deadline:
        time.sleep(poll)
        job = load(root, job_id)
    return job


def reapprove(root: Path, job_id: str) -> dict:
    """Accept an edited spec: validate it again and restart from the plan."""
    job = load(root, job_id)
    spec = spec_mod.load(root / job["spec"])
    if not git.is_clean(root):
        raise JobError("commit the edited spec first")
    job.update(
        fingerprint=spec.fingerprint,
        criteria=list(spec.criteria),
        status="running",
        blocked_reason=None,
        plan_review=None,
        tests_commit=None,
    )
    _event(job, "reapproved")
    _goto(root, job, routing.stages(tuple(job["layers"])))
    return job


# ---------------------------------------------------------------------------- brief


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
        f"- Plan: {_posix(plan_path(job['id']))}",
        f"- Layers: {', '.join(job['layers'])}",
        f"- Acceptance criteria: {', '.join(job['criteria'])}",
        f"- Branch: {job['branch']} (base {job['base'][:12]})",
        "",
        "## Your task",
        STAGE_TASKS.get(_task(job), "").format(
            layer=job["stage"].partition(":")[2],
            review=review_path(job, agent).as_posix(),
            base=job["base"],
        ),
    ]
    lines += _brief_context(root, job, agent)
    path = job_dir(root, job["id"]) / f"brief-{agent}.md"
    path.write_text("\n".join(lines) + "\n")
    return path


def _task(job: dict) -> str:
    """Which of STAGE_TASKS the job's stage asks for."""
    if job["stage"] == "plan" and job.get("plan_review") == "revise":
        return "revise-plan"
    return _kind(job["stage"])


def _brief_context(root: Path, job: dict, agent: str) -> list[str]:
    """Findings to fix, gate flags, a person's answers and lessons, when there are any."""
    lines: list[str] = []
    if job["fix_inputs"] and job["stage"] in ("fix", "fix-tests"):
        findings = [f"- {_posix(p)}" for p in job["fix_inputs"]]
        lines += ["", "## Fix these findings", *findings]
    if job["flags"] and job["stage"] == "review":
        lines += ["", "## Gate flags to answer", *[f"- {f}" for f in job["flags"]]]
    if job["stage"] == "review" and job.get("reviewed_head"):
        lines += _since_last_review(job, agent)
    open_notes = [n for n in job["notes"] if not _spent(n)]
    if open_notes:
        lines += [
            "",
            "## Answers from a person",
            *[f"- ({note_stage(n)}) {note_text(n)}" for n in open_notes],
        ]
    found = lessons.for_agent(root, agent, tuple(job["layers"]))
    if found:
        lines += ["", "## Lessons from earlier jobs", *[f"- {text}" for text in found]]
    return lines


def _since_last_review(job: dict, reviewer: str) -> list[str]:
    """Round 2 on: read the fix, not the whole job again."""
    head, earlier = job["reviewed_head"], review_path(job, reviewer, job["review_round"] - 1)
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
    "fix-tests": "Fix the tests the gate or the reviewers found wrong or missing, "
    "then commit. Change only test files. Commit nothing if every test is right.",
    "build": "Implement the plan's tasks for the '{layer}' layer until that layer's tests "
    "pass, then commit. Never change tests.",
    "fix": "Fix every finding listed below, then commit. Never change tests.",
    "review": "Review the diff from {base} to HEAD against the spec and the standards, "
    "and write your findings to {review}. End the file with one line: "
    "'Verdict: pass', 'Verdict: fail' or 'Verdict: fail-tests'.",
}


# --------------------------------------------------------------------------- status


def list_jobs(root: Path) -> list[dict]:
    """Every job in this repo, newest first."""
    jobs_root = root / JOBS_DIR
    if not jobs_root.exists():
        return []
    jobs = [json.loads(p.read_text()) for p in jobs_root.glob("*/job.json")]
    return sorted(jobs, key=lambda j: j["events"][0]["at"] if j["events"] else "", reverse=True)
