# Plan: calculator
Spec: specs/calculator.md

## Summary
An interactive terminal calculator. The `calculator` package has a
tokenizer, a recursive-descent parser and an evaluator for `+ - * /` and
brackets (`evaluator.py`), plus a `> ` prompt loop (`cli.py`). It can be
started with `python3 -m calculator` or with the root launcher
`python3 run_calculator.py`.

## Files
Nothing exists yet in `src/` or `tests/`, so there is nothing to reuse. Every
file below is new. These are exactly the files listed in the spec's Detailed
Implementation Plan. No other files are created or changed.

- `pytest.ini` – **tester stage only.** Holds exactly the two lines
  `[pytest]` and `pythonpath = src`. The coder must not create or change it.
- `src/calculator/__init__.py` – holds only the module docstring
  `"""Command-line four-function calculator."""`.
- `src/calculator/__main__.py` – a module docstring, then
  `from calculator.cli import main` at the top, then
  `raise SystemExit(main())` inside an `if __name__ == "__main__":` guard.
- `src/calculator/evaluator.py` – public: `InvalidInputError`,
  `DivisionByZeroError`, `MAX_LINE_LENGTH = 200`, `evaluate`,
  `format_result`. The tokenizer, parser and compute step are private. It
  imports nothing from the package and does no input or output.
- `src/calculator/cli.py` – public: `PROMPT`, `INVALID_INPUT_MESSAGE`,
  `DIVISION_BY_ZERO_MESSAGE`, `QUIT_COMMAND`, `main() -> int`. The prompt loop.
- `run_calculator.py` (repository root) – launcher. In this order: a module
  docstring; `import sys` and `from pathlib import Path`;
  `sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))`;
  `from calculator.cli import main`; then `raise SystemExit(main())` inside an
  `if __name__ == "__main__":` guard. Nothing else.
- `tests/test_evaluator.py` – AC1 to AC9 (the direct `evaluate` and
  `format_result` cases; not the AC9 loop example).
- `tests/test_cli.py` – the AC9 loop example, AC10 to AC15 (in-process
  `main()`), and AC16 (subprocess `-m calculator`).
- `tests/test_run_calculator.py` – AC17 (subprocess `run_calculator.py`).

## Acceptance criteria → tests
Every test imports the public names at the top of its file, and every test's
docstring starts with its criterion ID. "param" means
`pytest.mark.parametrize` over every row or item the spec lists for that
criterion.

| # | Criterion (from spec) | Test name |
|---|-----------------------|-----------|
| AC1 | Precedence and associativity (7 table rows) | `test_evaluator.py::test_evaluate_precedence_and_associativity_gives_expected_output` (param) |
| AC2 | Valid numbers and spacing (6 table rows) | `test_evaluator.py::test_evaluate_valid_number_and_spacing_gives_expected_output` (param) |
| AC3 | Invalid numbers (10 items) raise `InvalidInputError` | `test_evaluator.py::test_evaluate_invalid_number_raises_invalid_input` (param) |
| AC4 | Signs in front of numbers or brackets (5 items) raise `InvalidInputError` | `test_evaluator.py::test_evaluate_signed_operand_raises_invalid_input` (param) |
| AC5 | Malformed expressions (14 items) raise `InvalidInputError` | `test_evaluator.py::test_evaluate_malformed_expression_raises_invalid_input` (param) |
| AC5 | Other whitespace (`1+1\r`, `\r`, `1 +1`) raises `InvalidInputError` | `test_evaluator.py::test_evaluate_other_whitespace_raises_invalid_input` (param) |
| AC6 | Zero divisor, including `-0.0` (6 items), raises `DivisionByZeroError` | `test_evaluator.py::test_evaluate_zero_divisor_raises_division_by_zero` (param) |
| AC7 | Malformed line that also divides by zero (2 items) raises `InvalidInputError` | `test_evaluator.py::test_evaluate_malformed_line_with_zero_divisor_raises_invalid_input` (param) |
| AC8 | Rounding and display (10 table rows) | `test_evaluator.py::test_evaluate_rounding_and_display_gives_expected_output` (param) |
| AC8 | `format_result(-0.0)` returns `"0.00"` | `test_evaluator.py::test_format_result_negative_zero_returns_positive_zero_text` |
| AC8 | `format_result(2.0)` returns `"2.00"` | `test_evaluator.py::test_format_result_whole_number_returns_two_decimals` |
| AC9 | 200-character line (`"0" * 199 + "1"`) gives `1.00` | `test_evaluator.py::test_evaluate_line_at_max_length_gives_expected_output` |
| AC9 | 99 `(` + `1` + 99 `)` (199 characters) gives `1.00` | `test_evaluator.py::test_evaluate_deeply_nested_brackets_gives_expected_output` |
| AC9 | 201-character line (`"0" * 200 + "1"`) raises `InvalidInputError` | `test_evaluator.py::test_evaluate_line_over_max_length_raises_invalid_input` |
| AC9 | Loop: `"0" * 200 + "1\nquit\n"` gives `> Error: invalid input\n> ` | `test_cli.py::test_main_line_over_max_length_prints_invalid_input` |
| AC10 | `2 + 3 * 4\nquit\n` gives `> 14.00\n> `, and `main()` returns 0 | `test_cli.py::test_main_valid_expression_prints_prompt_and_result` |
| AC11 | `1/0\n2*-3\n1+1\nquit\n` gives three outputs, and the loop keeps going | `test_cli.py::test_main_after_errors_keeps_looping` |
| AC12 | `\n   \n\t\n1+1\nquit\n` gives `> > > > 2.00\n> ` | `test_cli.py::test_main_blank_lines_print_nothing` |
| AC12 | 300 spaces then `\nquit\n` gives `> > ` (blank check before length check) | `test_cli.py::test_main_long_blank_line_prints_nothing` |
| AC12 | `\r\nquit\n` gives `> Error: invalid input\n> ` | `test_cli.py::test_main_carriage_return_line_prints_invalid_input` |
| AC13 | `quit` ends the loop, `main()` returns 0, nothing more is printed (for example `quit\n1+1\n` gives `> `) | `test_cli.py::test_main_exact_quit_stops_loop` |
| AC13 | `QUIT`, `Quit`, ` quit`, `quit `, `quit\r`, `exit` do not quit: `f"{variant}\n1+1\nquit\n"` gives `> Error: invalid input\n> 2.00\n> `, returns 0 | `test_cli.py::test_main_quit_variant_does_not_quit` (param) |
| AC14 | `1+1\n` (end of input) gives `> 2.00\n> \n`, returns 0 | `test_cli.py::test_main_end_of_input_prints_newline_and_returns_zero` |
| AC15 | `builtins.input` raising `KeyboardInterrupt` gives `\n`, returns 0 | `test_cli.py::test_main_keyboard_interrupt_prints_newline_and_returns_zero` |
| AC16 | `[sys.executable, "-m", "calculator"]` with `PYTHONPATH=<repo>/src`, input `2 + 3 * 4\nquit\n`, timeout 10 s: exit 0, stdout `> 14.00\n> `, empty stderr | `test_cli.py::test_module_run_as_program_prints_result` |
| AC17 | `[sys.executable, "run_calculator.py"]`, `cwd` set to the repo root, `PYTHONPATH` removed, same input and timeout: exit 0, stdout `> 14.00\n> `, empty stderr | `test_run_calculator.py::test_run_calculator_script_from_root_prints_result` |

Notes for the tester:
- AC1, AC2 and AC8 assert `format_result(evaluate(line)) == output`.
- AC3 to AC7, and the AC9 error row, use `pytest.raises` with the exact
  exception type.
- AC9 to AC14 use `monkeypatch.setattr(sys, "stdin", io.StringIO(...))` and
  `capsys`, and compare `capsys.readouterr().out` exactly.
- AC15 uses `monkeypatch.setattr(builtins, "input", raiser)`, where `raiser`
  raises `KeyboardInterrupt`.
- AC16 and AC17 use `subprocess.run(..., input=..., capture_output=True,
  text=True, timeout=10)`, with environments built as the spec describes.
  AC16 uses `str(Path(__file__).resolve().parents[1] / "src")`. AC17 uses
  `cwd=str(Path(__file__).resolve().parents[1])`.

## Tasks
Tasks are in pipeline order. T1 to T4 belong to the **tester stage**. T5 to
T11 belong to the **coder stage**; the coder ticks each one after running
`python3 -m pytest -q`. Until the coder stage ends, the pytest hook reports
failures after every edit. That is expected and is not a reason to stop.

### Tester stage
- [ ] T1: Create `pytest.ini` at the repository root with exactly
  `[pytest]` and `pythonpath = src`. (The tester owns this file; the coder
  must not create or change it.)
- [ ] T2: Write `tests/test_evaluator.py` with the AC1 to AC9 tests from the
  table.
- [ ] T3: Write `tests/test_cli.py` with the AC9 loop test and the AC10 to
  AC16 tests from the table.
- [ ] T4: Write `tests/test_run_calculator.py` with the AC17 test. Run
  pytest and confirm that every test file fails only with
  `ModuleNotFoundError: calculator`, because `src/calculator/` does not exist
  yet.

### Coder stage
- [x] T5: Skeleton. Create all four `src/calculator/` files at once:
  - `__init__.py`: the docstring only.
  - `__main__.py`: its final content.
  - `evaluator.py`: `InvalidInputError(Exception)`,
    `DivisionByZeroError(Exception)` and `MAX_LINE_LENGTH: int = 200`, plus
    `evaluate(text: str) -> float` and `format_result(value: float) -> str`
    with bodies that `raise NotImplementedError`.
  - `cli.py`: `PROMPT`, `INVALID_INPUT_MESSAGE`, `DIVISION_BY_ZERO_MESSAGE`
    and `QUIT_COMMAND` with their spec values, plus `main() -> int` with a
    body that raises `NotImplementedError`.

  Check: every test is collected and fails on an assertion or on
  `NotImplementedError`, not on an import error.
- [x] T6: `format_result`. Return `f"{round(value, 2):.2f}"`, but return
  `"0.00"` if that text is `"-0.00"`. Check: the two direct AC8
  `format_result` tests pass.
- [x] T7: Private tokenizer `_tokenize(text: str) -> list[str]`. At each
  position:
  - match `[0-9]+(?:\.[0-9]{1,2})?` (an explicit ASCII class, not `\d`) as a
    number token;
  - match one of `+ - * / ( )` as an operator token;
  - skip a space or a tab (only `" "` and `"\t"`, never `\s` or `isspace`);
  - raise `InvalidInputError` for any other character.

  Because the regex is greedy, `2.500` becomes `2.50`, `0`, and `5.` becomes
  `5`, `.`, which fails on the dot. Pinned by AC3 and AC5 (the other
  whitespace cases) once T9 is done.
- [x] T8: Private recursive-descent parser that turns the tokens into a tree
  for the grammar `expr = term {("+"|"-") term}`,
  `term = factor {("*"|"/") factor}`, `factor = NUMBER | "(" expr ")"`.
  - Use a small frozen dataclass `_BinaryOp(op, left, right)`. A leaf is the
    number as a `float`.
  - Left associativity comes from folding each loop iteration into the left
    operand.
  - Raise `InvalidInputError` in these cases: an unexpected token, running
    out of tokens (check the bounds before every read, so no `IndexError` can
    escape), a missing `)`, or tokens left over after the top-level `expr`.
  - Do no arithmetic here.
  - Recursion depth for 99 nested brackets is about 300 frames, well below
    Python's default limit, so no special handling is needed.
- [x] T9: Private `_compute(node) -> float` and the public `evaluate`.
  - `_compute` evaluates the tree recursively. For `/`, if the right value
    `== 0.0` (this also catches `-0.0`), raise `DivisionByZeroError`.
  - `evaluate`: raise `InvalidInputError` if `len(text) > MAX_LINE_LENGTH`,
    then tokenize, then parse the whole line, then compute.
  - Check: AC1 to AC9 in `test_evaluator.py` pass. That includes AC7, which
    holds because parsing finishes before any compute step.
- [x] T10: `cli.main`. Loop:
  - `line = input(PROMPT)`. Call the builtin through its global name each
    time so that AC15's `monkeypatch` of `builtins.input` takes effect.
  - If `line == QUIT_COMMAND`, return 0. Do not trim first.
  - If `line.strip(" \t") == ""`, continue.
  - Otherwise `print(format_result(evaluate(line)))`, with
    `except InvalidInputError` printing `INVALID_INPUT_MESSAGE` and
    `except DivisionByZeroError` printing `DIVISION_BY_ZERO_MESSAGE`.
  - Wrap the loop in `except (EOFError, KeyboardInterrupt)`, which does
    `print()` and returns 0.
  - Catch exactly these four types: no `except Exception`, no
    `except BaseException`, no bare `except:`.
  - Keep the functions small, for example a `_handle_line(line: str) -> None`
    helper.
  - Check: AC9 (loop) and AC10 to AC16 in `test_cli.py` pass.
- [x] T11: Create `run_calculator.py` at the repository root, with exactly
  the content and order listed under Files. Check: AC17 passes and the full
  `python3 -m pytest -q` run is green with nothing skipped.

Constraints that apply to every coder task:
- No `eval`, `exec`, `compile` or `ast` anywhere in `src/calculator/`.
- Type hints on every signature and public constant, and short docstrings
  on public items.
- Standard library only (`re`, `dataclasses`).

## Open questions
None. The spec states that it has no open questions, and nothing found while
planning blocks the work.
