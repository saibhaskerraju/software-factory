"""The benchmarks are sound, and the runner grades and reports them. Spends no tokens."""

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

import bench
from conftest import git
from factory import spec, version

CASES = bench.case_ids()


@pytest.mark.parametrize("case", CASES)
def test_hidden_tests_fail_before_and_pass_with_the_solution(tmp_path: Path, case: str) -> None:
    for name, solve in (("before", False), ("after", True)):
        (tmp_path / name).mkdir()
        app = bench.make_app(tmp_path / name, case)
        if solve:
            git(app, "apply", str(bench.CASES / case / "solution.patch"))
        result = bench.grade(app, case)
        assert result["total"] > 0 and (result["passed"] == result["total"]) is solve


@pytest.mark.parametrize("case", CASES)
def test_spec_is_ready_and_every_criterion_has_a_hidden_test(case: str) -> None:
    path = bench.CASES / case / "spec.md"
    found = spec.load(path)
    assert (found.id, found.app) == (case, "library")
    if found.type == "feature":
        spec.check_quality_needs(path)
    hidden = (bench.CASES / case / "hidden/test_hidden.py").read_text()
    assert set(re.findall(r"def test_(ac\d+)_", hidden)) == {ac.lower() for ac in found.criteria}


def test_the_sample_app_passes_its_own_checks(tmp_path: Path) -> None:
    app = bench.make_app(tmp_path, CASES[0])
    check = json.loads((app / "factory.json").read_text())["factory"]["checks"][0]
    assert subprocess.run(check, shell=True, cwd=app, check=False).returncode == 0
    assert git(app, "status", "--porcelain") == ""


def test_copies_the_plugin_of_now_or_of_a_ref(tmp_path: Path) -> None:
    now = bench.copy_plugin(tmp_path / "now", None)
    assert version.build(now) == version.build()
    (tmp_path / "ref").mkdir()
    old = bench.copy_plugin(tmp_path / "ref", "HEAD")
    assert (old / ".claude-plugin/plugin.json").is_file()


def fake_claude(folder: Path, ending: str) -> tuple[str, ...]:
    """A stand-in for claude: it starts the job, ends it as told, then hangs or reports a cost."""
    script = folder / "claude.py"
    script.write_text(
        f"""import json, sys, time
from pathlib import Path
sys.path.insert(0, {str(bench.REPO / "plugin")!r})
from factory import job
if "--version" in sys.argv:
    sys.exit(print("9.9.9"))
root = Path.cwd()
state = job.start(root, root / sys.argv[2].split()[1])
if {ending!r} == "blocked":
    job.block(root, state["id"], "what now?")
    time.sleep(60)
job.save(root, {{**state, "status": "done"}})
print(json.dumps({{"total_cost_usd": 1.5}}))
"""
    )
    return (sys.executable, str(script))


@pytest.mark.parametrize(("ending", "cost"), [("done", 1.5), ("blocked", None)])
def test_a_run_is_graded_and_saved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, ending: str, cost: float | None
) -> None:
    monkeypatch.setattr(bench, "CLAUDE", fake_claude(tmp_path, ending))
    monkeypatch.setattr(bench, "RESULTS", tmp_path / "results.jsonl")
    monkeypatch.setattr(bench.tempfile, "tempdir", str(tmp_path))
    assert bench.main(["run", "--case", CASES[0]]) == 0
    (result,) = bench.load_results()
    assert (result["status"], result["cost_usd"], result["claude_code"]) == (ending, cost, "9.9.9")
    assert result["solved"] is False and result["hidden"]["passed"] < result["hidden"]["total"]
    assert result["build"] == version.build()


def test_one_broken_run_does_not_lose_the_others(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def run_case(case: str, ref: str | None, minutes: float) -> dict:
        if case == CASES[0]:
            raise bench.BenchError("no disk")
        return {**saved(case, "b1", True), "reason": None, "folder": "x"}

    monkeypatch.setattr(bench, "run_case", run_case)
    monkeypatch.setattr(bench, "RESULTS", tmp_path / "results.jsonl")
    assert bench.run_all(CASES[:2], None, 1, 2) == 1
    assert [r["case"] for r in bench.load_results()] == [CASES[1]]
    assert "no disk" in capsys.readouterr().out


def saved(case: str, build: str, solved: bool, cost: float | None = 2.0) -> dict:
    return {
        "case": case,
        "build": build,
        "ref": f"ref-{build}",
        "status": "done",
        "solved": solved,
        "hidden": {"passed": 5 if solved else 3, "total": 5},
        "cost_usd": cost,
        "working_seconds": 90,
        "gate_failures": 1,
        "review_rounds": 1,
    }


def test_report_compares_builds_case_by_case() -> None:
    results = [
        saved("0001-a", "new", True, 4.0),
        saved("0001-a", "old", True),
        saved("0001-a", "old", False, None),
    ]
    rows = bench.report(results).splitlines()[2:]
    assert rows == [
        "| 0001-a | new | ref-new | 1/1 | 5/5 | $4.00 | 1m 30s | 1.0 | 1.0 |",
        "| 0001-a | old | ref-old | 1/2 | 8/10 | $2.00 | 1m 30s | 1.0 | 1.0 |",
    ]
