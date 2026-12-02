"""Tests for the root launcher run_calculator.py: AC17."""

import os
import subprocess
import sys
from pathlib import Path


def test_run_calculator_script_from_root_prints_result() -> None:
    """AC17: run_calculator.py runs from the repo root without PYTHONPATH."""
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    completed = subprocess.run(
        [sys.executable, "run_calculator.py"],
        cwd=str(Path(__file__).resolve().parents[1]),
        input="2 + 3 * 4\nquit\n",
        capture_output=True,
        text=True,
        timeout=10,
        env=env,
    )
    assert completed.returncode == 0
    assert completed.stdout == "> 14.00\n> "
    assert completed.stderr == ""
