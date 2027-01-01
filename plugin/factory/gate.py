"""The gate: run the app's real checks and scan the diff. No agent involved."""

import hashlib
import os
import re
import signal
import subprocess
from dataclasses import dataclass, replace
from pathlib import Path

from factory import codeql, config, git, paths, pulls, record, slop
from factory import job as job_mod

HEAD_LINES, TAIL_LINES = 40, 80
# A source file a failed check blamed, with the position marker that tells a
# diagnostic apart from a file merely listed as it passed: `x.py:14:12` (ruff,
# ty, pytest, playwright), `x.ts(55,31)` (tsc), `x.py::test_y` (pytest).
BLAMED = re.compile(
    r"(?:^|[\s\"'(\[])([\w./-]+\.(?:py|pyi|ts|tsx|js|jsx|mjs|cjs))(?::\d+|\(\d+,\d+\)|::\w)",
    re.MULTILINE,
)
# pytest-cov and Vitest, when the tests cover too little of the code.
COVERAGE_GAP = re.compile(
    r"Required test coverage of \S+ not reached|Coverage for \w+ \(.*\) does not meet"
)
# Lines that say what failed, and the parts of them that change from run to run.
FAILURE_LINE = re.compile(r"\b(fail(ed|ure|s)?|error|exception)\b|[✗✘×]", re.IGNORECASE)
# Task names the task each command belongs to; a name with "_" first is a helper.
STEP = re.compile(r"^task: \[([a-z][\w:-]*)\]", re.MULTILINE)
# Digits inside a name (test_ac1, V002__x.sql) are kept: they tell failures apart.
VOLATILE = re.compile(r"0x[0-9a-f]+|\b[0-9a-f]{7,40}\b|(?<![A-Za-z_])\d+(\.\d+)?", re.IGNORECASE)


@dataclass(frozen=True)
class CheckResult:
    """One check command and how it ended."""

    command: str
    passed: bool
    excerpt: str
    log: Path
    identity: str = ""  # what failed, when the check can say it better than its log


def run_check(root: Path, command: str, log: Path, timeout: float = 1800) -> CheckResult:
    """Run one check through the shell, killed after timeout seconds.

    Its output goes straight to the log as it runs, so a watcher can follow it.
    """
    with (
        log.open("wb") as sink,
        subprocess.Popen(
            command,
            shell=True,
            cwd=root,
            stdout=sink,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        ) as process,
    ):
        timed_out = _wait(process, timeout)
    if timed_out:
        with log.open("a", encoding="utf-8") as sink:
            sink.write(f"\nfactory: killed after {timeout:g} seconds; raise check_timeout_minutes")
            sink.write(" in factory.json if the check needs longer\n")
    output = log.read_text(encoding="utf-8", errors="replace")
    return CheckResult(command, process.returncode == 0, _excerpt(output), log)


def _wait(process: subprocess.Popen, timeout: float) -> bool:
    """Wait for a check; kill it and return True if it outlives the timeout."""
    try:
        process.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        _kill_tree(process)
        process.wait()
        return True
    return False


def _kill_tree(process: subprocess.Popen) -> None:
    """Kill a check and everything it started, so a hung child cannot hold the gate."""
    if hasattr(os, "killpg"):
        os.killpg(process.pid, signal.SIGKILL)
        return
    subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)], check=False)


def _excerpt(output: str) -> str:
    lines = output.splitlines()
    if len(lines) <= HEAD_LINES + TAIL_LINES:
        return "\n".join(lines)
    skipped = len(lines) - HEAD_LINES - TAIL_LINES
    return "\n".join(
        [*lines[:HEAD_LINES], f"... {skipped} lines omitted ...", *lines[-TAIL_LINES:]]
    )


def tail(output: str) -> str:
    """The last lines of a log that ends at its error."""
    return "\n".join(output.splitlines()[-(HEAD_LINES + TAIL_LINES) :])


def reapproved_spec(job: dict) -> str:
    """This job's spec folder, once a person has reapproved the spec; else ''."""
    reapproved = any(event["event"] == "reapproved" for event in job["events"])
    return f"docs/specs/{job['id']}/" if reapproved else ""


def scan(root: Path, job: dict) -> list[slop.Finding]:
    """Slop findings for the job's diff, plus test edits after the test stage.

    A follow-up scans only what is new: the rest passed before, and finishing the
    job changed locked files itself.
    """
    base = job.get("scan_base") or job["base"]
    findings = slop.scan(
        git.diff(root, base),
        git.changed_files(root, base, "ACMR"),
        git.changed_files(root, base, "D"),
        reapproved_spec(job),
    )
    if job["tests_commit"]:
        findings += slop.tests_changed_after(git.changed_files(root, job["tests_commit"]))
    return findings


def _output(result: CheckResult) -> str:
    """A check's full output, or its excerpt when the log cannot be read."""
    try:
        return result.log.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return result.excerpt


def blamed_tests(results: list[CheckResult]) -> list[str]:
    """Test files that a failed check blamed by name and position.

    The template's own standards tests are never at fault: the code is.
    """
    found = set()
    for result in results:
        if not result.passed:
            found |= {path.lstrip("./") for path in BLAMED.findall(_output(result))}
    return sorted(p for p in found if paths.is_test_in_any_layer(p) and not paths.is_standard(p))


def steps(output: str) -> list[str]:
    """The tasks a check ran, in order: check, test, bruno, e2e."""
    return list(dict.fromkeys(STEP.findall(output)))


def coverage_gap(results: list[CheckResult]) -> bool:
    """True when a check failed because too little of the code is tested."""
    return any(not r.passed and COVERAGE_GAP.search(_output(r)) for r in results)


def failure_fingerprint(output: str) -> str:
    """What a failed check says went wrong, without line numbers, timings or hashes.

    Only the lines naming a failure or a blamed file count, so a passing test
    that a fix added does not make the same failure look new.
    """
    lines = output.splitlines()
    picked = [line for line in lines if FAILURE_LINE.search(line) or BLAMED.search(line)]
    normal = {" ".join(VOLATILE.sub("#", line).split()) for line in picked or lines}
    return "\n".join(sorted(normal))


def signature(results: list[CheckResult], blocks: list[slop.Finding]) -> str:
    """Identity of a failure, to detect a job that is not converging."""
    parts = [
        f"{r.command}:{r.identity or failure_fingerprint(_output(r))}"
        for r in results
        if not r.passed
    ]
    parts += [f"{f.rule}:{f.path}" for f in blocks]
    return hashlib.sha256("|".join(sorted(parts)).encode()).hexdigest()[:16]


def scan_code(root: Path, folder: Path, targets: list[str], timeout: float) -> list[CheckResult]:
    """Scan each target with CodeQL, one after the other: a scan needs a lot of memory."""
    return [
        _scan_result(
            run_check(root, codeql.command(name), folder / f"check-codeql-{name}.log", timeout)
        )
        for name in targets
    ]


def _scan_result(result: CheckResult) -> CheckResult:
    """A failed scan reports its findings alone. With none, CodeQL itself failed."""
    found = [] if result.passed else codeql.findings(_output(result))
    if not found:
        return result
    return replace(result, excerpt=_excerpt("\n".join(found)), identity=codeql.identity(found))


def _broken(scans: list[CheckResult]) -> CheckResult | None:
    """The first scan that failed without a finding: nothing in the code can fix that."""
    return next((s for s in scans if not s.passed and not s.identity), None)


def _to_scan(root: Path, job: dict) -> tuple[list[str], list[slop.Finding]]:
    """The folders to scan with CodeQL, and a flag when the licence forbids it.

    Asked before the checks run, so a job that GitHub cannot answer for stops at once.
    """
    targets = codeql.folders(root, git.changed_files(root, job["base"]))
    if not targets or not pulls.is_private(root):
        return targets, []
    detail = "CodeQL is free for public repos only; make the repo public to scan it"
    where = f"{', '.join(targets)} (the repo is private)"
    return [], [slop.Finding("flag", "not-scanned-with-codeql", where, detail)]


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
        raise record.JobError(f"job is at '{job['stage']}' ({job['status']}), not at the gate")
    if not git.is_clean(root):
        raise record.JobError("commit all work before the gate; the working tree is not clean")
    app = config.load(root)
    targets, unscanned = _to_scan(root, job)
    number = 1 + sum(e["event"] in ("gate-passed", "gate-failed") for e in job["events"])
    folder = record.job_dir(root, job_id) / f"gate-{number}"
    folder.mkdir(parents=True, exist_ok=True)
    timeout = app.check_timeout_minutes * 60
    results = [
        run_check(root, cmd, folder / f"check-{i}.log", timeout)
        for i, cmd in enumerate(app.checks, 1)
    ]
    findings = scan(root, job) + unscanned
    blocks = [f for f in findings if f.severity == "block"]
    ready = all(r.passed for r in results) and not blocks
    scans = scan_code(root, folder, targets, timeout) if ready else []
    results += scans
    report_path = folder / "gate.md"
    report_path.write_text(report(results, findings), encoding="utf-8")
    if broken := _broken(scans):
        return _stop(root, job, broken, report_path)
    passed = all(r.passed for r in results) and not blocks
    sig = signature(results, blocks)
    return _record(root, job, app, results, passed, sig, findings, report_path)


def _stop(root: Path, job: dict, broken: CheckResult, report_path: Path) -> dict:
    """CodeQL itself failed: a person has to look. The gate runs again after they answer."""
    log = broken.log.relative_to(root).as_posix()
    job_mod._block(job, f"CodeQL could not run, so the code is not scanned; see {log}")
    job_mod.save(root, job)
    return {"passed": False, "report": report_path.relative_to(root).as_posix(), "job": job}


def _record(
    root: Path,
    job: dict,
    app: config.AppConfig,
    results: list[CheckResult],
    passed: bool,
    sig: str,
    findings: list[slop.Finding],
    report_path: Path,
) -> dict:
    """Store the gate outcome: advance, send back to fix, or block."""
    relative = report_path.relative_to(root).as_posix()
    job["flags"] = [f"{f.rule}: {f.path}" for f in findings if f.severity == "flag"]
    if passed:
        job_mod._event(job, "gate-passed", relative)
        job["last_gate_signature"], job["fix_inputs"] = None, []
        job["tested"] = {
            "commit": git.head(root),
            "checks": [{"command": r.command, "steps": steps(_output(r))} for r in results],
        }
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
        rest = [stage for stage in job["queue"] if stage != "gate"]
        job_mod._goto(root, job, [*fix_stages(results), "gate", *rest])
    return {"passed": False, "report": relative, "job": job}


def fix_stages(results: list[CheckResult]) -> list[str]:
    """The way back to the gate: a test-writer first when tests are wrong or missing.

    A builder may not change tests, so a failure located in one, or a coverage gap, has to reach the
    test-writer or the job deadlocks. Both stages run: a failing check usually
    blames app code as well.
    """
    return ["fix-tests", "fix"] if blamed_tests(results) or coverage_gap(results) else ["fix"]
