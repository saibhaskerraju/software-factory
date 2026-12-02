# Command-Line Calculator

*   **Author:** saibhaskerraju
*   **Status:** Approved
*   **Date:** 2026-12-02

--------------------------------------------------------------------------------

## Overview

This spec describes an interactive calculator that runs in a terminal.

*   **Starting it:** the user runs `python3 run_calculator.py` from the
    repository root. `python3 -m calculator` also works, either from inside
    `src/` or from the repository root with `PYTHONPATH=src`.
*   **Using it:** it shows the prompt `> ` and reads one line at a time. Each
    line is an arithmetic expression using `+`, `-`, `*`, `/` and
    parentheses.
*   **Output:** for each line it prints either the result, with exactly two
    decimal places, or one of two fixed error lines. Then it shows the
    prompt again.
*   **Stopping it:** it ends when the user types `quit`, at end of input, or
    on Ctrl-C.

The rules are stated in five places in this spec: Overview, Goals,
Non-Goals, the Technical Plan and the Acceptance Criteria. If they ever
disagree, the **Acceptance Criteria are authoritative**.

## The Problem

This repository runs features through a pipeline of agents: spec, then plan,
tests, code, review and pull request. The pipeline has never been run end to
end, so it is not known whether it fails, or where. Three kinds of failure
are possible:

*   the planner stops on open questions;
*   the tester and coder read the spec differently;
*   the reviewer flags intended behaviour as a bug.

Finding out needs a feature with concrete edge cases. It must also be small
enough that a failure points at the pipeline, not at the feature. A
calculator fits:

*   its behaviour fits in a short list of rules;
*   it has edge cases in operator precedence, number formats, float rounding
    and error handling;
*   its prompt loop tests how the tester handles input and output.

Three rules exist mainly as edge-case material for this test run, not
because a calculator needs them:

*   the two-decimal limit on typed numbers;
*   the ban on signs in front of numbers;
*   the exact-match `quit`.

Observations about the pipeline run are recorded in the pull request
description. Examples are open questions raised, test-loop rounds used, and
reviewer findings that flag intended behaviour. They are not build
requirements.

## Goals

Each goal points to the acceptance criteria that define it exactly.

*   **Run commands.** `python3 -m calculator` starts the calculator
    (AC16). So does `python3 run_calculator.py` from the repository root,
    with no `PYTHONPATH` set (AC17).
*   **Operators.** `+`, `-`, `*` and `/` with parentheses work with the usual
    precedence. Operators of the same level are done from left to right
    (AC1).
*   **Number input.** A number is one or more ASCII digits (`0`–`9`),
    optionally followed by `.` and one or two digits. A typed number is never
    negative (AC2–AC4).
*   **Result output.** The result is rounded once with `round(x, 2)` and
    printed with exactly two decimals. Results may be negative. `-0.00` is
    printed as `0.00` (AC8).
*   **Two error lines.** These are `Error: division by zero` and
    `Error: invalid input`. After either one, the prompt comes back (AC3–AC7,
    AC9, AC11).
*   **Blank lines.** A line that is empty, or holds only spaces and tabs,
    prints nothing (AC12).
*   **Exiting.** The program exits on `quit`, at end of input, or on Ctrl-C,
    always with exit code 0 (AC13–AC15).
*   **Bounded errors.** For any input line, `evaluate` raises only
    `InvalidInputError` or `DivisionByZeroError`. Any other exception is a
    bug and is not caught.
*   **Tests run from the root.** `python3 -m pytest -q` passes from the
    repository root.

### The line-length limit

A line longer than 200 characters is invalid input (AC9). Within that limit:

*   **Deep brackets are safe.** Brackets can nest at most 99 levels deep. A
    199-character line of nested brackets must evaluate normally, and AC9
    tests this.
*   **Overflow can't crash the program.** If a float overflows, Python
    returns `inf` instead of raising an error. So overflow could only cause
    wrong output, never a crash.
*   **No overflow check is built.** The largest result found within 200
    characters is about `8.1e271`, from `9999999` followed by 16 copies of
    `/(1-0.9-0.1)`. That is below the float limit of about `1.8e308`.
    Because this is one known case, not a proof, nothing is tested for it.

If `MAX_LINE_LENGTH` is raised, both points must be checked again.

## Non-Goals

*   **Rejected when typed.** Each of these prints `Error: invalid input`:
    *   unary minus (`-3`, `2 * -3`, `-(1)`) and unary plus (`+3`);
    *   more than two decimals (`2.500`), and numbers that start or end with
        a dot (`.5`, `5.`);
    *   other operators: `**`, `%` and `//`;
    *   other number forms: `1e3`, `1_000`, `0x10`, `inf`, `nan`, and
        non-ASCII digits;
    *   a number next to a bracket (`2(3)`, `(2)(3)`), two numbers side by
        side (`2 3`), and empty brackets `()`;
    *   whitespace other than spaces and tabs, such as `\r` or a
        non-breaking space;
    *   any form of `quit` other than the exact lowercase word.
*   **Not built:**
    *   variables, history, a help command, or a one-shot command-line mode;
    *   a startup message before the first prompt;
    *   error messages that name the broken rule;
    *   exact decimal arithmetic. Floats are used, so `round(2.675, 2)`
        gives `2.67`;
    *   the `ty` type checker. It is deferred, and CLAUDE.md still requires
        type hints;
    *   an exit code other than 0 after Ctrl-C.

## Open Questions

*   None.

## Critical User Journeys (CUJs)

### CUJ 1: Calculate an expression

*   **Given**: the calculator is running and showing `> `.
*   **When**: the user types `2 + 3 * 4` and presses Enter.
*   **Then**: it prints `14.00` on its own line and shows `> ` again.

### CUJ 2: Recover from a mistake

*   **Given**: the calculator is running.
*   **When**: the user types `1 / (2 - 2)`, then `2 * -3`, then `(1 + 2`.
*   **Then**:
    *   it prints `Error: division by zero`;
    *   then it prints `Error: invalid input` twice;
    *   it shows `> ` again after each line, and the next valid expression
        works normally.

### CUJ 3: Leave the calculator

*   **Given**: the calculator is showing `> `.
*   **When**: the user types `quit`, presses Ctrl-D, or presses Ctrl-C.
*   **Then**:
    *   the program ends with exit code 0 and no traceback;
    *   after Ctrl-D or Ctrl-C, it first prints one newline.

## Acceptance Criteria

**Ground rules:**

*   **IDs.** Each criterion has a stable ID and needs at least one test.
    Tests cite these IDs in their docstrings.
*   **Names used.** The names used here, `evaluate`, `format_result`,
    `main`, `InvalidInputError` and `DivisionByZeroError`, are defined
    under Technical Plan → Public interface.
*   **Expected values.** These were computed with Python 3.13. Python's
    float rounding and formatting are the same in 3.10–3.13.

**How each group is tested:**

*   **AC1–AC9:** call `evaluate` and `format_result` directly. **Output** in
    the tables is `format_result(evaluate(line))`. For an error case, the
    test checks the exception type that `evaluate` raises.
*   **AC10–AC15:** call `main()`, with `sys.stdin` replaced by an
    `io.StringIO` holding the given input. The test compares standard output
    exactly.
*   **AC16 and AC17:** run the program as a separate process.

In this section, `\n`, `\t` and `\r` stand for a newline, a tab and a
carriage return.

### Arithmetic

**AC1: Precedence and associativity.** `*` and `/` are done before `+` and
`-`. Operators of the same level are done from left to right. Brackets come
first.

| Line | Output |
| --- | --- |
| `2 + 3 * 4` | `14.00` |
| `(2 + 3) * 4` | `20.00` |
| `8 - 4 - 2` | `2.00` |
| `8 / 4 / 2` | `1.00` |
| `2 * (3 + (4 - 1))` | `12.00` |
| `5` | `5.00` |
| `(5)` | `5.00` |

**AC2: Valid numbers and spacing.** A number is ASCII digits, optionally
followed by `.` and one or two digits. Leading zeros are allowed. Spaces and
tabs between tokens, and at the start or end of the line, are allowed.

| Line | Output |
| --- | --- |
| `007` | `7.00` |
| `2.5` | `2.50` |
| `2.50` | `2.50` |
| `0.05` | `0.05` |
| `2+3` | `5.00` |
| `\t2 *\t3 ` | `6.00` |

**AC3: Invalid numbers.** Each line raises `InvalidInputError`:

`2.500`, `.5`, `5.`, `1e3`, `1_000`, `0x10`, `inf`, `nan`, `١٢` (Arabic-Indic
digits), `²`

**AC4: No signs in front of numbers or brackets.** Each line raises
`InvalidInputError`:

`-3`, `+3`, `2 * -3`, `2 * +3`, `-(1)`

**AC5: Malformed expressions and other whitespace.** Each line raises
`InvalidInputError`:

*   **Malformed:** `2 3`, `2(3)`, `(2)(3)`, `()`, `(1 + 2`, `1 + 2)`, `2 +`,
    `* 2`, `2 ++ 3`, `2 ** 3`, `7 % 2`, `7 // 2`, `abc`, `2 = 2`.
*   **Other whitespace:**
    *   `1+1\r`;
    *   `\r` on its own;
    *   `1`, then a non-breaking space (U+00A0), then `+1`.

**AC6: Division by zero.** A divisor that works out to zero, including
`-0.0`, raises `DivisionByZeroError`:

`1 / 0`, `1 / 0.00`, `0 / 0`, `1 / (2 - 2)`, `5 / (0.1 - 0.1)`,
`1 / ((0 - 1) * 0)`

**AC7: Invalid input wins over division by zero.** A line that is malformed
and also divides by zero raises `InvalidInputError`:

`1 / 0 +`, `(1 / 0`

**AC8: Rounding and display.** The result is rounded once with
`round(x, 2)` and shown with exactly two decimals. Exact halves round to the
even digit. Negative results keep their sign, but `-0.00` is shown as `0.00`.

| Line | Output | Why it is listed |
| --- | --- | --- |
| `4 / 2` | `2.00` | whole number shown with two decimals |
| `1 / 3` | `0.33` | rounds down |
| `2 / 3` | `0.67` | rounds up |
| `0.1 + 0.2` | `0.30` | float error hidden by rounding |
| `2 - 5` | `-3.00` | negative result allowed |
| `1 / 8` | `0.12` | exact half, rounds to even |
| `3 / 8` | `0.38` | exact half, rounds to even |
| `5.35 / 2` | `2.67` | 2.675 is stored as slightly less than 2.675 |
| `(0 - 1) / 300` | `0.00` | rounds to negative zero, shown as `0.00` |
| `(0 - 1) * 0` | `0.00` | exactly negative zero, shown as `0.00` |

Also, `format_result(-0.0)` returns `"0.00"`, and `format_result(2.0)`
returns `"2.00"`.

**AC9: Line length limit.** A line of up to 200 characters is evaluated. A
line of 201 or more characters raises `InvalidInputError`, even if the
expression is otherwise valid.

| Line | Output |
| --- | --- |
| 199 `0` characters followed by `1` (200 characters) | `1.00` |
| 99 `(`, then `1`, then 99 `)` (199 characters) | `1.00` |
| 200 `0` characters followed by `1` (201 characters) | `InvalidInputError` |

Through the loop: the input `"0" * 200 + "1\nquit\n"` gives standard output
`> Error: invalid input\n> `.

### Prompt loop

**AC10: Prompt and result lines.**

| Input | Standard output |
| --- | --- |
| `2 + 3 * 4\nquit\n` | `> 14.00\n> ` |

`main()` returns 0.

**AC11: The loop keeps going after errors.**

| Input | Standard output |
| --- | --- |
| `1/0\n2*-3\n1+1\nquit\n` | `> Error: division by zero\n> Error: invalid input\n> 2.00\n> ` |

**AC12: Blank lines.** An empty line, or one that holds only spaces and tabs,
prints nothing. The blank check runs before the length check, so a line of
300 spaces is blank. A line holding only `\r` is not blank.

| Input | Standard output |
| --- | --- |
| `\n   \n\t\n1+1\nquit\n` | `> > > > 2.00\n> ` |
| 300 spaces, then `\nquit\n` | `> > ` |
| `\r\nquit\n` | `> Error: invalid input\n> ` |

**AC13: Exact `quit`.** The line `quit` ends the loop, `main()` returns 0,
and nothing more is printed.

None of these variants quits: `QUIT`, `Quit`, ` quit`, `quit `, `quit\r` and
`exit`. For each one, the input `f"{variant}\n1+1\nquit\n"` gives standard
output `> Error: invalid input\n> 2.00\n> `, and `main()` returns 0.

**AC14: End of input.** When standard input ends, `main()` prints one
newline and returns 0.

| Input | Standard output |
| --- | --- |
| `1+1\n` | `> 2.00\n> \n` |

**AC15: Ctrl-C.** If `input()` raises `KeyboardInterrupt`, `main()` prints
one newline and returns 0, with no traceback. The test replaces
`builtins.input` with a function that raises `KeyboardInterrupt`. Because the
real `input()` never runs, no prompt is printed, and standard output is
`\n`.

**AC16: Runs as a program.** The test runs
`[sys.executable, "-m", "calculator"]` as a separate process:

*   **Environment:** a copy of `os.environ`, with `PYTHONPATH` set to
    `str(Path(__file__).resolve().parents[1] / "src")`.
*   **Input:** `2 + 3 * 4\nquit\n`.
*   **Timeout:** 10 seconds.
*   **Expected:** exit code 0, standard output `> 14.00\n> `, and empty
    standard error.

**AC17: Runs from the repository root as a script.** The test runs
`[sys.executable, "run_calculator.py"]` as a separate process:

*   **Working directory:** `cwd` is the repository root,
    `str(Path(__file__).resolve().parents[1])`.
*   **Environment:** a copy of `os.environ` with `PYTHONPATH` removed, so
    the script has to find `src/` by itself.
*   **Input:** `2 + 3 * 4\nquit\n`.
*   **Timeout:** 10 seconds.
*   **Expected:** exit code 0, standard output `> 14.00\n> `, and empty
    standard error.

## Code Constraints

These two rules come from this design. They are checked by the reviewer
agent, not by tests. All other code rules come from CLAUDE.md.

*   No `eval`, `exec`, `compile` or `ast` anywhere in `src/calculator/`.
*   **Catching exceptions.**
    *   The loop catches exactly four exception types: `InvalidInputError`,
        `DivisionByZeroError`, `EOFError` and `KeyboardInterrupt`.
    *   There is no `except Exception`, `except BaseException` or bare
        `except:`.

## Technical Plan (Architecture)

### Components

The package has two code modules, `evaluator.py` and `cli.py`, plus
`__main__.py` and an `__init__.py` that holds only a docstring.

There is also one small launcher outside the package, `run_calculator.py`,
at the repository root:

*   It adds `src/` to Python's import path, based on the script's own
    location, so it works without `PYTHONPATH`.
*   Then it calls `cli.main()`.
*   It is the only Python file outside `src/` and `tests/`. This is a
    deliberate exception to the Layout section of CLAUDE.md, so that the
    calculator can be run as a plain script from the root.

```text
             stdin                                  stdout
               |                                      ^
               v                                      |
  +---------------------------------------------------------------+
  | cli.py   main() -> int                                        |
  |   reads a line with input("> ")                               |
  |   "quit" -> return 0      blank -> ask again                  |
  |   otherwise:                                                  |
  |     try evaluate(line) -> format_result(value) -> print       |
  |     except InvalidInputError     -> print invalid-input line  |
  |     except DivisionByZeroError   -> print division line       |
  |   EOFError / KeyboardInterrupt   -> print newline, return 0   |
  +---------------------------------------------------------------+
               |  text                       ^  float or exception
               v                             |
  +---------------------------------------------------------------+
  | evaluator.py                                                  |
  |   evaluate(text) -> float                                     |
  |     1. length check   (> 200 chars -> InvalidInputError)      |
  |     2. tokenize       (text -> list of tokens)                |
  |     3. parse          (tokens -> tree, whole line)            |
  |     4. compute        (tree -> float; /0 -> DivisionByZero)   |
  |   format_result(value) -> str   ("14.00", "-0.00" -> "0.00")  |
  +---------------------------------------------------------------+

  __main__.py: calls cli.main() and exits with its return value
```

The tokenizer, parser and computation are private parts of `evaluator.py`.
`cli.py` imports from `evaluator.py`; `evaluator.py` imports nothing from
the package and does no input or output.

### Public interface

Tests may import only these names. Everything else in the package is
private, so the planner and coder may name and arrange it freely.

`calculator.evaluator`:

*   `class InvalidInputError(Exception)`: the line is not a valid expression.
*   `class DivisionByZeroError(Exception)`: a divisor works out to zero.
*   `MAX_LINE_LENGTH: int = 200`.
*   `evaluate(text: str) -> float`:
    *   computes the unrounded result of one line;
    *   for any string, raises `InvalidInputError` or `DivisionByZeroError`
        and nothing else.
*   `format_result(value: float) -> str`:
    *   returns `f"{round(value, 2):.2f}"`;
    *   if that text is `-0.00`, returns `0.00` instead.

`calculator.cli`:

*   `PROMPT: str = "> "`.
*   `INVALID_INPUT_MESSAGE: str = "Error: invalid input"`.
*   `DIVISION_BY_ZERO_MESSAGE: str = "Error: division by zero"`.
*   `QUIT_COMMAND: str = "quit"`.
*   `main() -> int`:
    *   runs the prompt loop and returns 0;
    *   reads with `input(PROMPT)` and writes with `print()`;
    *   AC10–AC15 rely on both, so it must not read `sys.stdin` directly.

`DivisionByZeroError` is the calculator's own class, not Python's
`ZeroDivisionError`. That way the loop catches only errors the calculator
raised on purpose. A `ZeroDivisionError` caused by a bug still crashes with a
traceback, so the bug stays visible.

### How one line is handled

`main()` repeats these steps:

1.  **Read.** Call `input(PROMPT)`, which returns the line without its
    trailing newline.
2.  **Quit.** If the line equals `quit` exactly, return 0. Nothing is
    trimmed first.
3.  **Blank.** If `line.strip(" \t") == ""`, go back to step 1 and print
    nothing. Don't use `line.strip()` or `line.isspace()`, because they also
    treat `\r` and other characters as blank.
4.  **Evaluate.** Call `evaluate(line)`, which works in four steps:
    1.  **Length.** Raise `InvalidInputError` if the line has more than
        `MAX_LINE_LENGTH` characters.
    2.  **Tokens.** Split the line into tokens. A token is one of:
        *   a number matching `[0-9]+(\.[0-9]{1,2})?`, using ASCII digits
            only;
        *   one of `+`, `-`, `*`, `/`, `(`, `)`;
        *   a space or tab, which is skipped.

        Only those two whitespace characters are skipped; don't use `\s`
        or `isspace`. Any other character raises `InvalidInputError`. For
        example, `2.500` splits into `2.50` then `0`, and the next step
        rejects the two numbers side by side.
    3.  **Parse.** Build a tree from the whole token list using the grammar
        below, without doing any arithmetic. If the tokens don't form
        exactly one complete expression, raise `InvalidInputError`.
    4.  **Compute.** Work out the tree. If the right-hand side of a `/`
        equals `0.0` (which includes `-0.0`), raise `DivisionByZeroError`.
5.  **Print.** Print `format_result(value)`, or the message for the error
    raised. Then go back to step 1.

The whole line is parsed before any arithmetic, so a malformed line always
gives `Error: invalid input`, even when it also divides by zero (AC7).

```text
expr   = term   { ("+" | "-") term }
term   = factor { ("*" | "/") factor }
factor = NUMBER | "(" expr ")"
```

The grammar has no rule for a sign in front of a factor, so `-3`, `+3`,
`2*-3` and `-(1)` all fail to parse.

### Error handling and exit

*   **What the loop catches:**
    *   `InvalidInputError` and `DivisionByZeroError`, which it prints as
        their message lines;
    *   `EOFError` and `KeyboardInterrupt`, after which it prints one
        newline and returns 0.
*   **What it does not catch:** any other exception is a bug. It crashes with
    a traceback; see Code Constraints. This keeps the program running for
    expected errors without hiding real ones, as CLAUDE.md requires.
*   **`__main__.py`** holds four things:
    *   a module docstring;
    *   `from calculator.cli import main` at the top;
    *   an `if __name__ == "__main__":` guard;
    *   `raise SystemExit(main())` inside that guard.

## Alternatives Considered

### Alternative A: Python's `eval()`

*   **Pros:**
    *   It is one line of code.
    *   Python handles precedence and brackets.
*   **Cons:**
    *   It runs any Python the user types, for example
        `__import__('os').system(...)`.
    *   It accepts `**`, `%`, `1e3` and every other form this spec rejects.
*   **Reason for Rejection**: Rejected by author. Running user input as code
    is a security hole, and the accepted syntax can't be narrowed to this
    spec's grammar.

### Alternative B: `ast.parse` with a list of allowed node types

*   **Pros:**
    *   No parser to write, because Python handles precedence and brackets.
    *   It is safe as long as only number and arithmetic nodes are allowed.
*   **Cons:**
    *   **It loses the number text.** Each number becomes its value, so
        `2.5`, `2.50` and `2.500` look the same, and so do `.5`, `5.`,
        `1_000` and `1e3`. The two-decimal rule is about the text, so a
        separate scanner over the raw line would still be needed.
    *   **It accepts too much.** Python-only forms such as comparisons and
        `1 if 2 else 3` each need blocking.
    *   **It isn't stable.** Its errors and nesting limits differ between
        Python versions.
*   **Reason for Rejection**: Rejected by author. It needs a tokenizer
    anyway, plus an allow-list. A hand-written tokenizer and parser cover
    the whole grammar with one set of rules.

### Alternative C: Reuse Python's `ZeroDivisionError`

*   **Pros:**
    *   It is one less class.
    *   Float division already raises it.
*   **Cons:** if the loop catches `ZeroDivisionError`, it also catches one
    caused by a bug anywhere in the code, and reports it as
    `Error: division by zero`.
*   **Reason for Rejection**: Rejected by author. Catching it would hide bugs
    as ordinary errors, against CLAUDE.md's "fail loudly" rule.

### Alternative D: A check for `inf` and `nan` results

*   **Reason for Rejection**: Rejected by author. Within the 200-character
    limit, no input is known to overflow (see The line-length limit), and
    overflow prints `inf` rather than crashing. The check would be code no
    test can reach.

### Alternative E: A root launcher named `calculator.py`

*   **Pros**: `python calculator.py` matches the original request.
*   **Cons**: a root `calculator.py` has the same name as the `calculator`
    package, so it hides the package.
    *   A test in a scratch copy showed that `python3 -m calculator`, run
        from the repository root with `PYTHONPATH=src`, ran the root file
        instead of the package. That breaks AC16.
    *   Inside the root script, `import calculator` also finds the script
        itself first, not the package.
*   **Reason for Rejection**: Rejected by author in favour of
    `run_calculator.py`, which has no clash with the package name.

### Alternative F: A 50-level limit on bracket nesting

*   **Reason for Rejection**: Rejected by author. The 200-character limit
    already caps nesting at 99 levels, and AC9 tests that depth. A second
    limit adds a rule and a test for no gain.

## Non-Functional Requirements

*   **Security**: user input is never run as code (see Code Constraints).
*   **Performance**: there are no performance requirements. The
    200-character limit bounds the work done for each line.
*   **Rollout and rollback**: none needed. This is a new package with no
    users and no stored data. To roll back, revert the single pull request.

## Future Improvements

*   **`ty` type checking**: add it as a dev dependency and a pipeline step.
    This needs a CLAUDE.md change first.
*   **A usage note in README.md**: the README says "No application is built
    yet". Updating it after this pull request merges is a separate change.

## Detailed Implementation Plan

This section specifies which files exist and what each one holds. The planner
agent decides the task order and the private internals, and writes them to
`plans/calculator.md`.

**Build order rule:**

*   The coder's first task creates all four `src/calculator/` files, with
    every public name and constant in place.
*   In that task, `evaluate`, `format_result` and `main` raise
    `NotImplementedError`.
*   Tests import the public names at the top of each test file.
*   From then on, tests can be collected, and they fail on assertions instead
    of import errors.

**Expected pytest failures:** the pytest hook reports failures after every
edit until the coder stage is finished. That is expected, not a reason to
stop.

### Files to Create

#### 1. `pytest.ini` (repository root)

*   **Owner**: the tester stage.
    *   The planner lists it under Files, as a task for the tester stage.
    *   The coder does not create or change it.
*   **Content**: exactly these two lines.

    ```ini
    [pytest]
    pythonpath = src
    ```

*   **Why**: once `src/calculator/` exists, tests run with
    `python3 -m pytest -q` from the repository root can import it, with no
    other path setup.
    *   During the tester stage, tests still fail with "module not found",
        because `src/calculator/` doesn't exist yet. That is expected.

#### 2. `src/calculator/__init__.py`

*   **Content**: only the module docstring
    `"""Command-line four-function calculator."""`.

#### 3. `src/calculator/__main__.py`

*   **Content**: as described under Technical Plan → Error handling and exit.
*   **Tests**: none of its own; AC16 covers it.

#### 4. `src/calculator/evaluator.py`

*   **Public names**: exactly those listed under Technical Plan → Public
    interface.
*   **Behaviour**: as described under Technical Plan → How one line is
    handled.

#### 5. `src/calculator/cli.py`

*   **Public names**: the four constants and `main()`, as listed under
    Technical Plan → Public interface.
*   **Behaviour**: as described under Technical Plan → How one line is
    handled, and Error handling and exit.

#### 6. `tests/test_evaluator.py`

*   **Covers**: AC1–AC9, using the example rows in their tables and lists.
    This file does not cover the AC9 loop example.

#### 7. `tests/test_cli.py`

*   **Covers**: the AC9 loop example, AC10–AC15, and AC16.

#### 8. `run_calculator.py` (repository root)

*   **Content**, in this order:
    1.  a module docstring;
    2.  `import sys` and `from pathlib import Path`;
    3.  `sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))`;
    4.  `from calculator.cli import main`;
    5.  `raise SystemExit(main())` inside an `if __name__ == "__main__":`
        guard.
*   **Why the order matters**: the import of `calculator.cli` must come after
    the path line, so it can find the package.
*   **Other content**: none.
*   **Tests**: AC17 covers it.

#### 9. `tests/test_run_calculator.py`

*   **Covers**: AC17.

The planner also writes `plans/calculator.md`. No other files are created or
changed.

### Verification Plan

*   **Tests**: run `python3 -m pytest -q` from the repository root. Every
    test must pass, and none may be skipped.
*   **Criteria coverage**: each of AC1–AC17 maps to at least one test in the
    plan's criterion → test table.
*   **Manual check**: done by the author before merging.
    1.  From the repository root, run `python3 run_calculator.py`.
    2.  Type `2 + 3 * 4` and check that it prints `14.00`.
    3.  Type `quit`.
*   **Minimum versions**: Python 3.10 and pytest 7.0. pytest 7.0 is the first
    version with the `pythonpath` setting.
