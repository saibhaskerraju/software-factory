"""The gate: run the app's real checks and scan the diff. No agent involved."""

import hashlib
import subprocess
from dataclasses import dataclass
from pathlib import Path

from factory import config, git, slop
from factory import job as job_mod

HEAD_LINES, TAIL_LINES = 40, 80


@dataclass(frozen=True)
class CheckResult:
    """One check command and how it ended."""

    command: str
    passed: bool
    excerpt: str
    log: Path


def run_check(root: Path, command: str, log: Path) -> CheckResult:
    """Run one check through the shell; keep the full output in a log file."""
    result = subprocess.run(
        command,
        shell=True,
        cwd=root,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    output = result.stdout + result.stderr
    log.write_text(output)
    return CheckResult(command, result.returncode == 0, _excerpt(output), log)


def _excerpt(output: str) -> str:
    lines = output.splitlines()
    if len(lines) <= HEAD_LINES + TAIL_LINES:
        return "\n".join(lines)
    skipped = len(lines) - HEAD_LINES - TAIL_LINES
    return "\n".join(
        [*lines[:HEAD_LINES], f"... {skipped} lines omitted ...", *lines[-TAIL_LINES:]]
    )


def reapproved_spec(job: dict) -> str:
    """This job's spec folder, once a person has reapproved the spec; else ''."""
    reapproved = any(event["event"] == "reapproved" for event in job["events"])
    return f"docs/specs/{job['id']}/" if reapproved else ""


def scan(root: Path, job: dict) -> list[slop.Finding]:
    """Slop findings for the whole job diff, plus test edits after the test stage."""
    base = job["base"]
    findings = slop.scan(
        git.diff(root, base),
        git.changed_files(root, base, "ACMR"),
        git.changed_files(root, base, "D"),
        reapproved_spec(job),
    )
    if job["tests_commit"]:
        findings += slop.tests_changed_after(git.changed_files(root, job["tests_commit"]))
    return findings


def signature(results: list[CheckResult], blocks: list[slop.Finding]) -> str:
    """Identity of a failure, to detect a job that is not converging."""
    parts = [r.command for r in results if not r.passed]
    parts += [f"{f.rule}:{f.path}" for f in blocks]
    return hashlib.sha256("|".join(sorted(parts)).encode()).hexdigest()[:16]


def report(results: list[CheckResult], findings: list[slop.Finding]) -> str:
    """Markdown gate report for the builder, the reviewers and the PR."""
    lines = ["# Gate", ""]
    for r in results:
        lines += [f"## {'PASS' if r.passed else 'FAIL'}: `{r.command}`", f"Full log: {r.log}", ""]
        if not r.passed:
            lines += ["```", r.excerpt, "```", ""]
    blocks = [f for f in findings if f.severity == "block"]
    flags = [f for f in findings if f.severity == "flag"]
    if blocks:
        lines += [
            "## Blocking findings",
            *[f"- {f.rule}: {f.path}: {f.detail}" for f in blocks],
            "",
        ]
    if flags:
        lines += [
            "## Flags for reviewers and a person",
            *[f"- {f.rule}: {f.path}: {f.detail}" for f in flags],
            "",
        ]
    return "\n".join(lines)


def run(root: Path, job_id: str) -> dict:
    """Run the gate for a job at its gate stage and move the job on."""
    job = job_mod.load(root, job_id)
    if job["stage"] != "gate" or job["status"] != "running":
        raise job_mod.JobError(f"job is at '{job['stage']}' ({job['status']}), not at the gate")
    if not git.is_clean(root):
        raise job_mod.JobError("commit all work before the gate; the working tree is not clean")
    app = config.load(root)
    number = job["gate_failures"] + 1 + sum(1 for e in job["events"] if e["event"] == "gate-passed")
    folder = job_mod.job_dir(root, job_id) / f"gate-{number}"
    folder.mkdir(parents=True, exist_ok=True)
    results = [
        run_check(root, cmd, folder / f"check-{i}.log") for i, cmd in enumerate(app.checks, 1)
    ]
    findings = scan(root, job)
    report_path = folder / "gate.md"
    report_path.write_text(report(results, findings))
    blocks = [f for f in findings if f.severity == "block"]
    passed = all(r.passed for r in results) and not blocks
    return _record(root, job, app, passed, signature(results, blocks), findings, report_path)


def _record(
    root: Path,
    job: dict,
    app: config.AppConfig,
    passed: bool,
    sig: str,
    findings: list[slop.Finding],
    report_path: Path,
) -> dict:
    """Store the gate outcome: advance, send back to fix, or block."""
    relative = str(report_path.relative_to(root))
    job["flags"] = [f"{f.rule}: {f.path}" for f in findings if f.severity == "flag"]
    if passed:
        job_mod._event(job, "gate-passed", relative)
        job["last_gate_signature"], job["fix_inputs"] = None, []
        job_mod._advance(root, job)
        return {"passed": True, "report": relative, "job": job}
    job["gate_failures"] += 1
    job_mod._event(job, "gate-failed", relative)
    if sig == job["last_gate_signature"]:
        job_mod._block(job, f"gate failed the same way twice in a row; see {relative}")
    elif job["gate_failures"] >= app.max_gate_failures:
        job_mod._block(job, f"gate failed {job['gate_failures']} times; see {relative}")
    job["last_gate_signature"], job["fix_inputs"] = sig, [relative]
    if job["status"] == "blocked":
        job_mod.save(root, job)
    else:
        job_mod._goto(root, job, ["fix", "gate", *[s for s in job["queue"] if s != "gate"]])
    return {"passed": False, "report": relative, "job": job}
