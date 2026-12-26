"""Run the factory on fixed specs and compare versions of it. Uses real tokens.

    python3 benchmarks/bench.py run [--case ID]... [--repeat N] [--ref GIT_REF]
    python3 benchmarks/bench.py report

Each run copies the sample app and the plugin to a new temporary folder, runs
`/factory:run` there without a person, then grades the result with tests that
the agents never saw. One line per run is added to results.jsonl.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(REPO / "plugin"))

from factory import gate, git, job, runs, version  # noqa: E402

CASES = HERE / "cases"
RESULTS = HERE / "results.jsonl"
CLAUDE = ("claude",)
TOOLS = "Agent Read Write Edit Grep Glob Bash"
# Stands in for GitHub's command, so a run ends as a real one does but leaves the machine alone.
FAKE_GH = """#!/bin/sh
case "$*" in
  *POST*) echo '{"html_url": "https://example.invalid/pull/1", "number": 1}' ;;
  api*) echo '[]' ;;
  *) echo https://example.invalid/pull/1 ;;
esac
"""


class BenchError(Exception):
    """The benchmark cannot run; the message says why."""


def case_ids() -> list[str]:
    """Every benchmark, in order."""
    return sorted(path.name for path in CASES.iterdir() if path.is_dir())


# ------------------------------------------------------------------------- set up


def copy_plugin(folder: Path, ref: str | None) -> Path:
    """The plugin as it is now, or as it was at a git ref.

    Always a copy: from the plugin's real folder an agent could find the hidden tests.
    """
    if ref is None:
        skip = shutil.ignore_patterns("__pycache__")
        return Path(shutil.copytree(REPO / "plugin", folder / "plugin", ignore=skip))
    archive = folder / "plugin.tar"
    git.run(REPO, "archive", "--output", str(archive), ref, "plugin")
    shutil.unpack_archive(archive, folder, filter="data")
    return folder / "plugin"


def make_app(folder: Path, case: str) -> Path:
    """A new repo holding the sample app and the case's approved spec, with a local remote."""
    app = Path(shutil.copytree(HERE / "app", folder / "library"))
    (app / "docs/specs" / case).mkdir(parents=True)
    shutil.copy(CASES / case / "spec.md", app / "docs/specs" / case)
    settings = {
        "checks": [f'"{sys.executable}" -m pytest -q -p no:cacheprovider backend/tests'],
        "approve_plan": False,
    }
    manifest = {"name": "library", "layers": ["api"], "specs": [], "factory": settings}
    (app / "factory.json").write_text(json.dumps(manifest, indent=2) + "\n")
    git.run(folder, "init", "-q", "--bare", "remote.git")
    git.run(app, "init", "-q", "-b", "main")
    for key, value in (("name", "Benchmark"), ("email", "benchmark@example.com")):
        git.run(app, "config", f"user.{key}", value)
    git.run(app, "add", "-A")
    git.run(app, "commit", "-qm", "init")
    git.run(app, "remote", "add", "origin", str(folder / "remote.git"))
    git.run(app, "push", "-q", "origin", "main")
    return app


# ---------------------------------------------------------------------------- run


def run_factory(app: Path, plugin: Path, case: str, minutes: float) -> None:
    """Run the job to its end, or until it stops for a person or runs out of time.

    Only the project's settings load, so your own plugins and hooks play no part.
    """
    folder = app.parent
    (folder / "bin").mkdir()
    (folder / "bin/gh").write_text(FAKE_GH)
    (folder / "bin/gh").chmod(0o755)
    command = [*CLAUDE, "-p", f"/factory:run docs/specs/{case}/spec.md"]
    command += ["--plugin-dir", str(plugin), "--setting-sources", "project"]
    command += ["--allowedTools", TOOLS, "--output-format", "json"]
    path = f"{folder / 'bin'}{os.pathsep}{os.environ['PATH']}"
    with (
        (folder / "claude.json").open("w") as out,
        (folder / "claude.log").open("w") as log,
        subprocess.Popen(
            command,
            cwd=app,
            env={**os.environ, "PATH": path},
            stdin=subprocess.DEVNULL,
            stdout=out,
            stderr=log,
            start_new_session=True,
        ) as process,
    ):
        _watch(process, app, time.monotonic() + minutes * 60)


def _watch(process: subprocess.Popen, app: Path, deadline: float, poll: float = 1.0) -> None:
    """Wait for the session; stop it when nobody is there to answer, or at the deadline."""
    while process.poll() is None:
        if time.monotonic() > deadline or _status(app) == "blocked":
            gate._kill_tree(process)
            process.wait()
            return
        time.sleep(poll)


def _status(app: Path) -> str:
    """The job's status, or "not started"."""
    try:
        return next((found["status"] for found in job.list_jobs(app)), "not started")
    except ValueError:  # job.json is being written right now
        return "running"


# -------------------------------------------------------------------------- grade


def grade(app: Path, case: str) -> dict[str, int]:
    """Run the case's hidden tests on the app as the job left it."""
    hidden = app.parent / "hidden"
    shutil.copytree(CASES / case / "hidden", hidden)
    report = app.parent / "hidden.xml"
    command = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"]
    command += ["--rootdir", str(hidden), f"--junitxml={report}", str(hidden)]
    env = {**os.environ, "PYTHONPATH": str(app / "backend")}
    result = subprocess.run(
        command, cwd=hidden, env=env, capture_output=True, text=True, timeout=300, check=False
    )
    if not report.is_file():
        raise BenchError(f"the hidden tests of {case} did not run: {result.stdout}{result.stderr}")
    suite = next(ET.parse(report).getroot().iter("testsuite"))
    counts = {name: int(suite.get(name, 0)) for name in ("tests", "failures", "errors")}
    return {
        "passed": counts["tests"] - counts["failures"] - counts["errors"],
        "total": counts["tests"],
    }


def _cost(app: Path) -> float | None:
    """What the whole session cost in dollars; None when it was stopped early."""
    try:
        return json.loads((app.parent / "claude.json").read_text())["total_cost_usd"]
    except (ValueError, KeyError):
        return None


def result_of(app: Path, plugin: Path, case: str, ref: str | None) -> dict:
    """One line of results.jsonl: how the job ended, its grade, and what it took."""
    jobs = job.list_jobs(app)
    run = runs.build(app, jobs[0]) if jobs else {}
    status = run.get("status", "not started")
    hidden = grade(app, case)
    return {
        "at": datetime.now(UTC).isoformat(timespec="seconds"),
        "case": case,
        "ref": ref or f"working tree on {git.head(REPO)[:12]}",
        "build": version.build(plugin),
        "claude_code": _claude_version(),
        "status": "timed out" if status == "running" else status,
        "reason": jobs[0]["blocked_reason"] if jobs else None,
        "hidden": hidden,
        "solved": status == "done" and hidden["passed"] == hidden["total"],
        "cost_usd": _cost(app),
        **{key: run.get(key) for key in ("working_seconds", "gate_failures", "review_rounds")},
        "tokens": run.get("tokens"),
        "agents": run.get("agents", []),
        "not_measured": run.get("not_measured", []),
    }


def _claude_version() -> str:
    command = [*CLAUDE, "--version"]
    return subprocess.run(command, capture_output=True, text=True, check=False).stdout.strip()


def run_case(case: str, ref: str | None, minutes: float) -> dict:
    """Run and grade one case in its own folder, which stays for you to look at."""
    folder = Path(tempfile.mkdtemp(prefix=f"factory-bench-{case}-"))
    plugin = copy_plugin(folder, ref)
    app = make_app(folder, case)
    run_factory(app, plugin, case, minutes)
    return {**result_of(app, plugin, case, ref), "folder": str(folder)}


def run_all(cases: list[str], ref: str | None, minutes: float, parallel: int) -> int:
    """Run the cases, saving each result as it arrives; returns how many could not run."""
    broken = 0
    with ThreadPoolExecutor(parallel) as pool:
        started = {pool.submit(run_case, case, ref, minutes): case for case in cases}
        for future in as_completed(started):
            try:
                result = future.result()
            except Exception as error:  # the other runs cost tokens; keep their results
                broken += 1
                print(f"{started[future]}: could not run ({type(error).__name__}: {error})")
                continue
            print(f"{summary(result)}\n  {result.pop('folder')}", flush=True)
            with RESULTS.open("a", encoding="utf-8") as log:
                log.write(json.dumps(result) + "\n")
    return broken


def summary(result: dict) -> str:
    """One result as a line for the terminal."""
    hidden = result["hidden"]
    verdict = "solved" if result["solved"] else "NOT solved"
    reason = f" ({result['reason']})" if result["reason"] else ""
    return (
        f"{result['case']}: {verdict}, {result['status']}{reason}, "
        f"hidden tests {hidden['passed']}/{hidden['total']}, cost {_money(result['cost_usd'])}"
    )


# ------------------------------------------------------------------------- report


def load_results() -> list[dict]:
    """Every saved result, oldest first."""
    if not RESULTS.is_file():
        return []
    return [json.loads(line) for line in RESULTS.read_text(encoding="utf-8").splitlines()]


def report(results: list[dict]) -> str:
    """A row per case and factory build, builds in the order they were first run."""
    builds = list(dict.fromkeys(r["build"] for r in results))
    lines = [
        "| Case | Build | From | Solved | Hidden tests | Cost | Time | Gate failures | Reviews |"
    ]
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for case in sorted({r["case"] for r in results}):
        for build in builds:
            group = [r for r in results if (r["case"], r["build"]) == (case, build)]
            if group:
                lines.append(_row(case, build, group))
    return "\n".join(lines)


def _row(case: str, build: str, group: list[dict]) -> str:
    solved = f"{sum(r['solved'] for r in group)}/{len(group)}"
    passed = sum(r["hidden"]["passed"] for r in group)
    total = sum(r["hidden"]["total"] for r in group)
    seconds = _mean([r["working_seconds"] for r in group])
    cells = [
        case,
        build,
        group[-1]["ref"],
        solved,
        f"{passed}/{total}",
        _money(_mean([r["cost_usd"] for r in group])),
        "unknown" if seconds is None else runs.duration(round(seconds)),
        _number(_mean([r["gate_failures"] for r in group])),
        _number(_mean([r["review_rounds"] for r in group])),
    ]
    return f"| {' | '.join(cells)} |"


def _mean(values: list[float | None]) -> float | None:
    known = [value for value in values if value is not None]
    return sum(known) / len(known) if known else None


def _money(value: float | None) -> str:
    return "unknown" if value is None else f"${value:.2f}"


def _number(value: float | None) -> str:
    return "unknown" if value is None else f"{value:.1f}"


# --------------------------------------------------------------------------- main


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="bench.py", description=(__doc__ or "").splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="run cases and save the results")
    run.add_argument("--case", action="append", choices=case_ids(), help="default: all")
    run.add_argument("--repeat", type=int, default=1, help="runs per case")
    run.add_argument("--ref", help="git ref of the factory to run; default: your working tree")
    run.add_argument("--minutes", type=float, default=30, help="time limit per run")
    run.add_argument("--parallel", type=int, default=2, help="runs at the same time")
    sub.add_parser("report", help="compare the saved results")
    return parser


def main(argv: list[str]) -> int:
    """Entry point."""
    args = _parser().parse_args(argv)
    if args.command == "report":
        print(report(load_results()))
        return 0
    cases = (args.case or case_ids()) * args.repeat
    return 1 if run_all(cases, args.ref, args.minutes, args.parallel) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
