"""py.sh finds a working Python 3.12+ under any of its usual names."""

import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest

PLUGIN = Path(__file__).resolve().parent.parent / "plugin"
pytestmark = pytest.mark.skipif(shutil.which("sh") is None, reason="needs sh")


def stub(folder: Path, name: str, body: str) -> None:
    path = folder / name
    path.write_text(f"#!/bin/sh\n{body}\n")
    path.chmod(path.stat().st_mode | stat.S_IEXEC)


def run_with_path(folder: Path) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "PATH": f"{folder}{os.pathsep}/usr/bin{os.pathsep}/bin"}
    return subprocess.run(
        ["sh", str(PLUGIN / "py.sh"), str(PLUGIN / "factoryctl.py"), "--help"],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def test_skips_a_python3_that_does_not_work(tmp_path: Path) -> None:
    stub(tmp_path, "python3", "echo 'Python was not found; install from the Store' >&2; exit 9")
    stub(tmp_path, "python", f'exec "{sys.executable}" "$@"')
    result = run_with_path(tmp_path)
    assert result.returncode == 0 and "factoryctl" in result.stdout


def test_says_what_to_install_when_no_python_works(tmp_path: Path) -> None:
    for name in ("python3", "python", "py", "uv"):
        stub(tmp_path, name, "exit 9")
    os.remove(tmp_path / "uv")
    result = run_with_path(tmp_path)
    assert result.returncode == 1 and "Python 3.12 or newer not found" in result.stderr
