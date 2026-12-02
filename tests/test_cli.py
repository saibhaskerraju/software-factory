"""Tests for calculator.cli: AC9 loop example, AC10 to AC15, and AC16."""

import builtins
import io
import os
import subprocess
import sys
from pathlib import Path

import pytest

from calculator.cli import main


def test_main_line_over_max_length_prints_invalid_input(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """AC9: a 201-character line through the loop prints the invalid-input line."""
    monkeypatch.setattr(sys, "stdin", io.StringIO("0" * 200 + "1\nquit\n"))
    result = main()
    out = capsys.readouterr().out
    assert out == "> Error: invalid input\n> "
    assert result == 0


def test_main_valid_expression_prints_prompt_and_result(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """AC10: a valid expression prints the prompt and result; main returns 0."""
    monkeypatch.setattr(sys, "stdin", io.StringIO("2 + 3 * 4\nquit\n"))
    result = main()
    out = capsys.readouterr().out
    assert out == "> 14.00\n> "
    assert result == 0


def test_main_after_errors_keeps_looping(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """AC11: the loop keeps going after each error line."""
    monkeypatch.setattr(sys, "stdin", io.StringIO("1/0\n2*-3\n1+1\nquit\n"))
    result = main()
    out = capsys.readouterr().out
    assert out == (
        "> Error: division by zero\n> Error: invalid input\n> 2.00\n> "
    )
    assert result == 0


def test_main_blank_lines_print_nothing(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """AC12: empty and space/tab-only lines print nothing."""
    monkeypatch.setattr(sys, "stdin", io.StringIO("\n   \n\t\n1+1\nquit\n"))
    result = main()
    out = capsys.readouterr().out
    assert out == "> > > > 2.00\n> "
    assert result == 0


def test_main_long_blank_line_prints_nothing(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """AC12: a 300-space line is blank (blank check runs before length check)."""
    monkeypatch.setattr(sys, "stdin", io.StringIO(" " * 300 + "\nquit\n"))
    result = main()
    out = capsys.readouterr().out
    assert out == "> > "
    assert result == 0


def test_main_carriage_return_line_prints_invalid_input(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """AC12: a line holding only a carriage return is not blank."""
    monkeypatch.setattr(sys, "stdin", io.StringIO("\r\nquit\n"))
    result = main()
    out = capsys.readouterr().out
    assert out == "> Error: invalid input\n> "
    assert result == 0


def test_main_exact_quit_stops_loop(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """AC13: quit ends the loop, returns 0, and nothing more is printed."""
    monkeypatch.setattr(sys, "stdin", io.StringIO("quit\n1+1\n"))
    result = main()
    out = capsys.readouterr().out
    assert out == "> "
    assert result == 0


@pytest.mark.parametrize("variant", ["QUIT", "Quit", " quit", "quit ", "quit\r", "exit"])
def test_main_quit_variant_does_not_quit(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    variant: str,
) -> None:
    """AC13: any variant other than the exact word quit does not quit."""
    monkeypatch.setattr(sys, "stdin", io.StringIO(f"{variant}\n1+1\nquit\n"))
    result = main()
    out = capsys.readouterr().out
    assert out == "> Error: invalid input\n> 2.00\n> "
    assert result == 0


def test_main_end_of_input_prints_newline_and_returns_zero(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """AC14: at end of input, main prints one newline and returns 0."""
    monkeypatch.setattr(sys, "stdin", io.StringIO("1+1\n"))
    result = main()
    out = capsys.readouterr().out
    assert out == "> 2.00\n> \n"
    assert result == 0


def test_main_keyboard_interrupt_prints_newline_and_returns_zero(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """AC15: KeyboardInterrupt from input prints one newline and returns 0."""

    def raiser(prompt: str = "") -> str:
        raise KeyboardInterrupt

    monkeypatch.setattr(builtins, "input", raiser)
    result = main()
    assert capsys.readouterr().out == "\n"
    assert result == 0


def test_module_run_as_program_prints_result() -> None:
    """AC16: python -m calculator runs the loop as a separate process."""
    env = os.environ.copy()
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1] / "src")
    completed = subprocess.run(
        [sys.executable, "-m", "calculator"],
        input="2 + 3 * 4\nquit\n",
        capture_output=True,
        text=True,
        timeout=10,
        env=env,
    )
    assert completed.returncode == 0
    assert completed.stdout == "> 14.00\n> "
    assert completed.stderr == ""
