"""The job state machine. It is the only writer of job.json.

A job moves plan -> tests -> build:<layer>... -> gate -> review -> finish; a small
fix has no plan. Before the gate, a change only a person may decide on stops the job.
Failures insert fix stages; caps and repeated failures hand the job to a person.
Agents report back through the orchestrator; `checks` decides whether their
work lets a job move on, and `brief` writes what each agent reads.
"""

import json
import time
from datetime import UTC, datetime
from pathlib import Path

from factory import brief, checks, config, formatting, git, record, routing, screens, version
from factory import spec as spec_mod

SPECS_DIR = Path("docs/specs")
HOW_TO_ANSWER = " Approve it with "  # in a blocked reason, before its terminal commands
MAX_TEST_REPORTS = 2  # wrong tests a job's builders may report before a person decides


def load(root: Path, job_id: str) -> dict:
    """Read a job's state."""
    path = record.job_dir(root, job_id) / "job.json"
    if not path.exists():
        raise record.JobError(f"no job {job_id}; start it with: factoryctl start <spec>")
    return json.loads(path.read_text())


def save(root: Path, job: dict) -> None:
    """Write a job's state. Only this package calls it."""
    path = record.job_dir(root, job["id"]) / "job.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(job, indent=2) + "\n")


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _event(job: dict, event: str, detail: str = "") -> None:
    job["events"].append({"at": _now(), "stage": job["stage"], "event": event, "detail": detail})


# --------------------------------------------------------------------------- start


def start(root: Path, spec_path: Path) -> dict:
    """Validate an approved spec against the app and open a job on a new branch."""
    app = config.load(root)
    spec = spec_mod.load(spec_path)
    screens.check(spec_path)
    _check_spec_fits_app(root, spec, app)
    if (record.job_dir(root, spec.id) / "job.json").exists():
        raise record.JobError(f"job {spec.id} exists; continue it with: factoryctl next {spec.id}")
    if not git.is_clean(root):
        raise record.JobError("working tree has uncommitted changes; commit or stash them first")
    git.exclude(root, ".factory/")
    branch, base_branch = f"factory/{spec.id}", git.branch(root)
    git.run(root, "checkout", "-b", branch)
    job = _new_job(root, spec, branch)
    job["base_branch"] = base_branch
    _event(job, "started", f"layers={','.join(spec.layers)}")
    save(root, job)
    return job


def _new_job(root: Path, spec: spec_mod.Spec, branch: str) -> dict:
    """Initial state of a job: first stage, queue, counters and empty history."""
    stages = routing.stages(spec.layers, spec.type)
    head = git.head(root)
    return {
        "id": spec.id,
        "title": spec.title,
        "type": spec.type,
        "spec": spec.path.relative_to(root).as_posix(),
        "fingerprint": spec.fingerprint,
        "factory": version.current(),
        "layers": list(spec.layers),
        "criteria": list(spec.criteria),
        "reviewers": routing.reviewers(spec.layers),
        "branch": branch,
        "base": head,
        "base_branch": "",  # where the pull request goes; "" is the repo's default
        "stage": stages[0],
        "queue": stages[1:],
        "stage_start": head,
        "status": "running",
        "blocked_reason": None,
        "plan_review": None,  # "waiting" for a person, or "revise" while the plan is reworked
        "change_review": [],  # changes in the diff that wait for a person
        "approved_changes": [],
        "tests_commit": None,
        "gate_failures": 0,
        "last_gate_signature": None,
        "review_round": 1,
        "reviewed_head": None,
        "followups": 0,  # times the job was reopened from its pull request
        "answered": [],  # pull request comments already dealt with
        "fix_inputs": [],
        "flags": [],
        "notes": [],
        "events": [],
    }


def _check_spec_fits_app(root: Path, spec: spec_mod.Spec, app: config.AppConfig) -> None:
    expected = (root / SPECS_DIR / spec.id / "spec.md").resolve()
    if spec.path.resolve() != expected:
        raise record.JobError(f"the spec must live at {expected.relative_to(root.resolve())}")
    if spec.app != app.name:
        raise record.JobError(f"spec is for app '{spec.app}' but this repo is '{app.name}'")
    missing = set(spec.layers) - set(app.layers)
    if missing:
        raise record.JobError(
            f"spec needs layers this app does not have: {', '.join(sorted(missing))}. "
            "Adding a layer is a decision for a person, not the factory."
        )
    tracked = git.run(root, "ls-files", str(spec.path.resolve().relative_to(root.resolve())))
    if not tracked.strip():
        raise record.JobError("commit the approved spec before starting the job")


# ---------------------------------------------------------------------------- next


def next_action(root: Path, job_id: str) -> dict:
    """What the orchestrator must do now. Writes the brief for agent stages."""
    job = _check_fingerprint(root, load(root, job_id))
    if job["status"] == "blocked":
        return {"action": "human", "job": job_id, "reason": job["blocked_reason"]}
    if job["status"] == "done":
        return {
            "action": "done",
            "job": job_id,
            "pr_body": str(record.job_dir(root, job_id) / "pr.md"),
        }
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
    path = brief.write_brief(root, job, agent)
    return {
        "action": "agent",
        "job": job["id"],
        "stage": job["stage"],
        "agent": agent,
        "prompt": f"Factory job {job['id']}, stage {job['stage']}. "
        f"Read {path.relative_to(root).as_posix()} first and do exactly what it says.",
        "then": f"factoryctl complete {job['id']} {job['stage']}",
    }


def _review_action(root: Path, job: dict) -> dict:
    round_ = job["review_round"]
    outputs = {}
    for reviewer in job["reviewers"]:
        path = brief.write_brief(root, job, reviewer)
        outputs[reviewer] = {
            "prompt": f"Factory job {job['id']}, review round {round_}. "
            f"Read {path.relative_to(root).as_posix()} first and do exactly what it says.",
            "writes": str(record.review_path(job, reviewer).as_posix()),
        }
    return {
        "action": "review",
        "job": job["id"],
        "round": round_,
        "agents": outputs,
        "then": f"factoryctl complete {job['id']} review",
    }


# ------------------------------------------------------------------------ complete


def complete(root: Path, job_id: str, stage: str) -> dict:
    """Check an agent stage's output and advance; raise record.JobError if it is not done."""
    job = load(root, job_id)
    if job["status"] != "running":
        raise record.JobError(f"job is {job['status']}: {job['blocked_reason'] or ''}")
    if stage != job["stage"]:
        raise record.JobError(f"job is at stage '{job['stage']}', not '{stage}'")
    if stage == "review":
        return _complete_review(root, job)
    if not git.is_clean(root):
        raise record.JobError("commit the stage's work first; the working tree is not clean")
    checks.CHECKS[record.kind(stage)](root, job)
    needs_approval = stage == "plan" and _plan_needs_approval(root, job)
    undecided = _undecided_changes(root, job) if job["queue"][0] == "gate" else []
    if stage in ("tests", "fix-tests"):
        _format_tests(root, job)
        job["tests_commit"] = git.head(root)
    _event(job, "completed")
    _advance(root, job)
    if needs_approval:
        _wait_for_plan_approval(job, checks.plan_impact(root, job))
        save(root, job)
    elif undecided:
        _wait_for_change_approval(job, undecided)
        save(root, job)
    return job


def wrong_test(root: Path, job_id: str, report: str) -> dict:
    """A builder says a test contradicts the spec: the test-writer decides, then the stage reruns.

    After MAX_TEST_REPORTS a person decides, so the two agents cannot disagree forever.
    """
    job = load(root, job_id)
    if job["status"] != "running" or record.kind(job["stage"]) not in ("build", "fix"):
        raise record.JobError("only a running build or fix stage can report a wrong test")
    if not git.is_clean(root):
        raise record.JobError("commit the stage's work first; the working tree is not clean")
    checks.CHECKS[record.kind(job["stage"])](root, job)
    number = job.get("test_reports", 0) + 1
    if number > MAX_TEST_REPORTS:
        return block(root, job_id, f"a builder still finds a test wrong: {report}")
    path = record.job_dir(root, job_id) / f"wrong-test-{number}.md"
    path.write_text(f"# A builder reports a wrong test\n\n{report}\n", encoding="utf-8")
    job["test_reports"] = number
    job["fix_inputs"] = [*job["fix_inputs"], path.relative_to(root).as_posix()]
    _event(job, "wrong-test", report)
    _goto(root, job, ["fix-tests", job["stage"], *job["queue"]])
    return job


def _format_tests(root: Path, job: dict) -> None:
    """Format the stage's tests now: after this stage, nobody but a test-writer may."""
    changed = git.changed_files(root, job["stage_start"], "ACMR")
    if formatting.commit_formatted(root, changed):
        _event(job, "tests-formatted")


def _plan_needs_approval(root: Path, job: dict) -> bool:
    """True for a plan a person sent back; otherwise as the app's approve_plan says."""
    setting = config.load(root).approve_plan
    if setting == config.WHEN_IT_MATTERS:
        setting = bool(checks.plan_impact(root, job))
    return bool(setting) or job.get("plan_review") == "revise"


def _undecided_changes(root: Path, job: dict) -> list[str]:
    """Changes that need a person now. A feature in an app with approve_plan off has none."""
    if not record.is_fix(job) and config.load(root).approve_plan is False:
        return []
    return checks.unapproved_changes(root, job)


def _wait_for_plan_approval(job: dict, areas: list[str]) -> None:
    """A person reads the plan before any test is written."""
    changes = f" It changes: {', '.join(areas)}." if areas else ""
    job["plan_review"] = "waiting"
    _block(
        job,
        f"the plan is ready for you: read {record.plan_path(job['id']).as_posix()}."
        f"{changes}{HOW_TO_ANSWER}/factory:resume {job['id']} <notes>, send it back with "
        f"/factory:revise {job['id']} <what to change>, or reject it with "
        f"factoryctl abandon {job['id']} <reason>",
    )


def _wait_for_change_approval(job: dict, areas: list[str]) -> None:
    """A person decides on what no approved plan announced, before the gate runs."""
    job["change_review"] = areas
    why = "this is a small fix" if record.is_fix(job) else "the plan did not say so"
    _block(
        job,
        f"the job changes: {', '.join(areas)}, but {why}. Read the diff from {job['base'][:12]}."
        f"{HOW_TO_ANSWER}/factory:resume {job['id']} <notes>, or stop with "
        f"factoryctl abandon {job['id']} <reason> and write a new spec",
    )


def _complete_review(root: Path, job: dict) -> dict:
    verdicts = checks.read_verdicts(root, job)
    _event(job, "reviewed", json.dumps(verdicts))
    failed = [r for r, v in verdicts.items() if v != "pass"]
    if not failed:
        _advance(root, job)
        return job
    rounds = job["review_round"] - job.get("rounds_before", 0)
    if rounds >= config.load(root).max_review_rounds:
        _block(job, f"reviews still failing after {rounds} rounds: {', '.join(failed)}")
        save(root, job)
        return job
    job["fix_inputs"] = [record.review_path(job, r).as_posix() for r in failed]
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
        raise record.JobError(f"job is {job['status']}; a note would reach no agent")
    stage = (job["queue"] or [job["stage"]])[0] if job["status"] == "running" else job["stage"]
    job["notes"].append({"text": text, "stage": stage, "spent": False})
    _event(job, "noted", text)
    save(root, job)
    return job


def abandon(root: Path, job_id: str, reason: str) -> dict:
    """A person stops the job for good. Its branch and commits stay as they are."""
    job = load(root, job_id)
    if job["status"] in ("done", "abandoned"):
        raise record.JobError(f"job is already {job['status']}")
    job["status"], job["blocked_reason"] = "abandoned", reason
    _event(job, "abandoned", reason)
    save(root, job)
    return job


def resume(root: Path, job_id: str, note: str) -> dict:
    """A person answered; record the answer for the next agent and continue."""
    job = load(root, job_id)
    if job["status"] != "blocked":
        raise record.JobError("job is not blocked")
    job["status"], job["blocked_reason"] = "running", None
    approved_change = _approve_waiting(root, job)
    job["notes"].append({"text": note, "stage": job["stage"], "spent": False})
    if job["stage"] == "gate" and not approved_change:
        job["gate_failures"], job["last_gate_signature"] = 0, None
    _event(job, "resumed", note)
    save(root, job)
    return job


def _approve_waiting(root: Path, job: dict) -> bool:
    """Record what this answer approves; True if it was a change in the diff."""
    if job.get("plan_review") == "waiting":
        job["plan_review"] = None
        job["approved_changes"] = checks.plan_impact(root, job)
    waiting = job.get("change_review", [])
    job["approved_changes"] = [*job.get("approved_changes", []), *waiting]
    job["change_review"] = []
    return bool(waiting)


def keep_tests(root: Path, job_id: str, reason: str) -> dict:
    """A person accepts the test changes that blocked a builder; the job carries on from them."""
    job = load(root, job_id)
    if job["status"] != "blocked" or record.kind(job["stage"]) not in ("build", "fix"):
        raise record.JobError(
            "no builder is blocked; tests are only kept while a build or fix stage is blocked"
        )
    if not git.is_clean(root):
        raise record.JobError("commit or undo the open changes first; only commits are kept")
    kept = checks.changed_tests(root, job) if job["tests_commit"] else []
    if not kept:
        raise record.JobError("no test changed since the test stage; use factoryctl resume")
    job.update(status="running", blocked_reason=None, tests_commit=git.head(root))
    text = f"{reason} (Accepted as they are now: {', '.join(kept)}. Do not change them.)"
    job["notes"].append({"text": text, "stage": job["stage"], "spent": False})
    _event(job, "tests-kept", ", ".join(kept))
    save(root, job)
    return job


def revise(root: Path, job_id: str, changes: str) -> dict:
    """A person read the plan and wants changes: the planner reworks it, then they read it again."""
    job = load(root, job_id)
    if job["status"] != "blocked" or job.get("plan_review") != "waiting":
        raise record.JobError(
            "no plan is waiting for approval; answer a block with: factoryctl resume"
        )
    if not changes.strip():
        raise record.JobError("say what to change in the plan")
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
    """Accept an edited spec: validate it again and restart from the first stage."""
    job = load(root, job_id)
    spec = spec_mod.load(root / job["spec"])
    screens.check(root / job["spec"])
    if not git.is_clean(root):
        raise record.JobError("commit the edited spec first")
    job.update(
        fingerprint=spec.fingerprint,
        type=spec.type,
        criteria=list(spec.criteria),
        status="running",
        blocked_reason=None,
        plan_review=None,
        change_review=[],
        approved_changes=[],
        tests_commit=None,
    )
    _event(job, "reapproved")
    _goto(root, job, routing.stages(tuple(job["layers"]), spec.type))
    return job


# ---------------------------------------------------------------------- follow-up


def rebuild(root: Path, spec_path: Path, base: str, base_branch: str, earlier: dict | None) -> dict:
    """A finished job made again from its branch, when its own files are gone.

    ``earlier`` is its committed run record, which knows the comments it dealt with.
    """
    spec = spec_mod.load(spec_path)
    git.exclude(root, ".factory/")
    known = earlier or {}
    job = _new_job(root, spec, git.branch(root))
    job.update(
        base=base,
        base_branch=base_branch,
        stage="finish",
        queue=[],
        status="done",
        review_round=max(known.get("review_rounds", 0), 1),
        followups=known.get("followups", 0),
        answered=known.get("answered", []),
        earlier_run=earlier,
    )
    _event(job, "rebuilt")
    save(root, job)
    return job


def follow_up(root: Path, job: dict, inputs: Path, stages: list[str], answered: list[str]) -> dict:
    """Reopen a finished job for what came back on its pull request.

    What the branch holds now is settled, also what a person pushed to it: tests,
    the diff scan and approvals only look at changes from here on.
    """
    head = git.head(root)
    settled = checks.unapproved_changes(root, job)
    job.update(
        status="running",
        followups=job.get("followups", 0) + 1,
        followup_input=inputs.as_posix(),
        fix_inputs=[inputs.as_posix()],
        answered=[*job.get("answered", []), *answered],
        approved_changes=[*job.get("approved_changes", []), *settled],
        gate_failures=0,
        last_gate_signature=None,
        flags=[],
        rounds_before=job["review_round"],
        review_round=job["review_round"] + 1,
        reviewed_head=head,
        tests_commit=head,
        scan_base=head,
    )
    _event(job, "followed-up", inputs.as_posix())
    _goto(root, job, stages)
    return job


# --------------------------------------------------------------------------- status


def list_jobs(root: Path) -> list[dict]:
    """Every job in this repo, newest first."""
    jobs_root = root / record.JOBS_DIR
    if not jobs_root.exists():
        return []
    jobs = [json.loads(p.read_text()) for p in jobs_root.glob("*/job.json")]
    return sorted(jobs, key=lambda j: j["events"][0]["at"] if j["events"] else "", reverse=True)
