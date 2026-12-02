# Command-Line Calculator

*   **Author:** saibhaskerraju
*   **Status:** Draft
*   **Date:** 2026-12-02

--------------------------------------------------------------------------------

## Overview

An interactive calculator that runs in a terminal. The user starts it with
`python3 -m calculator`, either from inside `src/` or with `PYTHONPATH=src`
from the repository root. It shows the prompt `> ` and reads one line at a
time. Each line is an arithmetic expression using `+`, `-`, `*`, `/` and
parentheses. The program prints the result with exactly two decimal places,
or prints one of two fixed error lines, and then shows the prompt again. It
ends when the user types `quit`, or at end of input or Ctrl-C.

This feature is the first one built by the repository's agent pipeline
(spec → plan → tests → code → review → pull request). It is a test run of
that pipeline. The calculator is kept small on purpose, so that the run shows
whether the planner, tester, coder and reviewer agents can build it from this
spec alone without guessing. CLAUDE.md forbids agents from guessing, so every
rule a test depends on is written down here.

## The Problem

The pipeline has never been run end to end, so nobody knows where it breaks.
Possible failure points include:

*   the planner stopping on open questions;
*   the tester and coder reading the spec differently;
*   the reviewer flagging deliberate behaviour as a bug.

A real feature with real edge cases is needed to find out. It must be small
enough that any failure points at the pipeline, not at the difficulty of the
feature.

A calculator fits this because it has several properties at once:

*   behaviour that is easy to state;
*   a few tricky areas: operator precedence, decimal rules, floating-point
    rounding, and error handling;
*   an interactive loop, which tests how the tester handles input and output.

The decimal and sign rules below are partly deliberate edge-case material for
the test run. For example, numbers have at most two decimals and minus signs
are not allowed in input. They are not limits a general calculator would need.

The solution is a small Python package made of four pieces:

1.  **A tokenizer** that splits a line into numbers, operators and brackets,
    and rejects anything else.
2.  **A parser** that checks the whole line against a fixed grammar and
    builds the calculation.
3.  **An evaluator** that computes the result.
4.  **A prompt loop** that reads lines, prints results or errors, and handles
    the ways to exit.

## Goals

*   **Run command.** `python3 -m calculator` starts the calculator. It works
    from `src/`, and from the repository root with `PYTHONPATH=src`.
*   **Operators.** `+`, `-`, `*` and `/` with parentheses. `*` and `/` are done
    before `+` and `-`. Operators of the same level are done from left to
    right, so `8 - 4 - 2` gives `2.00` and `8 / 4 / 2` gives `1.00`.
*   **Number input.** A number is one or more ASCII digits (`0`–`9`),
    optionally followed by a `.` and then one or two digits. A number can
    never be negative.
*   **Result output.** The result is rounded once, at the end, with Python's
    `round(x, 2)`. Exact halves round to the even digit, so `1/8` gives
    `0.12`. The result is printed with exactly two decimals, for example
    `4 / 2` gives `2.00`. Results may be negative, for example `2 - 5` gives
    `-3.00`. A result that would print as `-0.00` prints as `0.00`.
*   **Two error lines.** Both go to standard output, and the prompt comes back
    after each:
    *   `Error: division by zero` when a divisor works out to zero.
    *   `Error: invalid input` for everything else that is not a valid
        expression.
*   **Blank lines.** An empty line, or one of only spaces and tabs, prints
    nothing and shows the prompt again.
*   **Exiting.** Only the exact line `quit` ends the program. End of input
    (Ctrl-D) and Ctrl-C also end it. All three exit with code 0 and print no
    Python traceback. End of input and Ctrl-C first print one newline, so the
    shell prompt starts on a fresh line.
*   **No unexpected crashes.** No line of input can produce a traceback. A
    line longer than 200 characters is invalid input, and that one limit
    covers two crash risks:
    *   **Infinite results.** Each character can grow the result by at most
        a factor of 10, so any line within the limit stays below about
        `1e200`. Floats only become `inf` above about `1.8e308`, so `inf`
        and `nan` can't occur and need no check.
    *   **Deep nesting.** A 200-character line can nest brackets at most 99
        levels deep. A recursive parser handles that well below Python's
        default recursion limit of 1000. This was checked with a prototype
        under pytest. There is no separate bracket-depth limit.

    If the length limit is ever raised or removed, both points must be
    checked again.
*   **Tests.** `python3 -m pytest -q` passes from the repository root, using
    a root `pytest.ini` with `pythonpath = src`.

## Non-Goals

*   **Rejected when typed** (each produces `Error: invalid input`):
    *   unary minus (`-3`, `2 * -3`, `-(1)`) and unary plus (`+3`);
    *   more than two decimals (`2.500`), and numbers starting or ending with
        a dot (`.5`, `5.`);
    *   other operators: `**`, `%`, `//`;
    *   other number forms: scientific notation (`1e3`), underscores
        (`1_000`), hexadecimal (`0x10`), `inf`, `nan`, non-ASCII digits;
    *   a number directly next to a bracket (`2(3)`, `(2)(3)`), two numbers
        side by side (`2 3`), and empty brackets `()`;
    *   `QUIT`, ` quit`, `quit ` and any other form of `quit` that isn't the
        exact lowercase word.
*   **Not built:**
    *   variables, history, a help command, or a one-shot command-line mode;
    *   a startup message or hint before the first prompt;
    *   error messages that say which rule was broken. There are exactly two
        error lines.
    *   exact decimal arithmetic. Floats are used, and their rounding
        behaviour is accepted, for example `round(2.675, 2)` gives `2.67`.
    *   the `ty` type checker, which is deferred to a later change. CLAUDE.md
        still requires type hints on every function.
    *   a nonzero exit code for Ctrl-C. Exit code 0 is deliberate.

## Open Questions

*   None. All design questions were settled in `concepts_brief.md` or during
    drafting.

## Critical User Journeys (CUJs)

### CUJ 1: Calculate an expression

*   **Given**: the calculator is running and showing `> `.
*   **When**: the user types `2 + 3 * 4` and presses Enter.
*   **Then**: it prints `14.00` on its own line and shows `> ` again.

### CUJ 2: Recover from a mistake

*   **Given**: the calculator is running.
*   **When**: the user types `1 / (2 - 2)`, then `2 * -3`, then `(1 + 2`.
*   **Then**: it prints `Error: division by zero`, then
    `Error: invalid input` twice. It shows `> ` again after each, and the
    next valid expression works normally.

### CUJ 3: Leave the calculator

*   **Given**: the calculator is running.
*   **When**: the user types `quit`, or presses Ctrl-D at the prompt, or
    presses Ctrl-C at any time.
*   **Then**: the program ends with exit code 0 and no traceback. After
    Ctrl-D or Ctrl-C it first prints one newline, so the shell prompt starts
    on a fresh line.

## Acceptance Criteria

Each criterion has a stable ID, and each needs at least one test. IDs are
never renumbered, because tests cite them in their docstrings. In the tables,
**Output** is the text `format_result(evaluate(line))` returns, or the error
line the loop prints. The expected values were computed with Python 3.13.

The tester may check the arithmetic criteria (AC1–AC9) by calling `evaluate`
and `format_result` directly, and the loop criteria (AC10–AC16) through
`main()`. For error cases, the tester asserts the exception type when calling
`evaluate`, and the message line when going through `main()`.

### Arithmetic

**AC1: Precedence and associativity.** `*` and `/` are done before `+` and
`-`. Operators of the same level are done left to right. Brackets come first.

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
| `\t2 *\t3 ` (tab, 2, space, `*`, tab, 3, space) | `6.00` |

**AC3: Invalid numbers.** Each line gives `InvalidInputError` /
`Error: invalid input`.

`2.500`, `.5`, `5.`, `1e3`, `1_000`, `0x10`, `inf`, `nan`, `١٢` (Arabic-Indic
digits), `²`

**AC4: No signs in front of numbers or brackets.** Each line gives
`InvalidInputError` / `Error: invalid input`.

`-3`, `+3`, `2 * -3`, `2 * +3`, `-(1)`

**AC5: Malformed expressions.** Each line gives `InvalidInputError` /
`Error: invalid input`.

`2 3`, `2(3)`, `(2)(3)`, `()`, `(1 + 2`, `1 + 2)`, `2 +`, `* 2`, `2 ++ 3`,
`2 ** 3`, `7 % 2`, `7 // 2`, `abc`, `2 = 2`

**AC6: Division by zero.** A divisor that works out to zero gives
`DivisionByZeroError` / `Error: division by zero`.

`1 / 0`, `1 / 0.00`, `0 / 0`, `1 / (2 - 2)`, `5 / (0.1 - 0.1)`

**AC7: Invalid input wins over division by zero.** A line that is malformed
and also divides by zero gives `InvalidInputError` / `Error: invalid input`.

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

**AC9: Line length limit.** A line of up to 200 characters is evaluated. A
line of 201 or more characters gives `InvalidInputError` /
`Error: invalid input`, even if the expression is otherwise valid.

| Line | Output |
| --- | --- |
| 199 `0` characters followed by `1` (200 characters) | `1.00` |
| 200 `0` characters followed by `1` (201 characters) | `Error: invalid input` |

### Prompt loop

**AC10: Prompt and result lines.** Each line is read after the prompt `> `.
A result or error is printed on its own line, and the prompt appears again.
Standard input `2 + 3 * 4\nquit\n` gives standard output `> 14.00\n> ` and
exit code 0.

**AC11: Loop keeps going after errors.** Standard input
`1/0\n2*-3\n1+1\nquit\n` gives standard output
`> Error: division by zero\n> Error: invalid input\n> 2.00\n> `.

**AC12: Blank lines.** An empty line, or one of only spaces and tabs, prints
nothing and shows the prompt again. Standard input `\n   \n\t\n1+1\nquit\n`
gives standard output `> > > > 2.00\n> `.

**AC13: Exact `quit`.** The line `quit` ends the loop with exit code 0 and
prints nothing more. Each of these lines instead prints
`Error: invalid input` and the loop goes on: `QUIT`, `Quit`, ` quit`,
`quit `, `quit\r`, `exit`.

**AC14: End of input.** When standard input ends, `main()` prints one
newline and returns 0. Standard input `1+1\n` gives standard output
`> 2.00\n> \n`.

**AC15: Ctrl-C.** When `input()` raises `KeyboardInterrupt`, `main()`
prints one newline and returns 0, with no traceback. With `builtins.input`
replaced by a function that raises `KeyboardInterrupt`, standard output is
`\n`.

**AC16: Runs as a program.** Running
`[sys.executable, "-m", "calculator"]` as a separate process, with
`PYTHONPATH=src` and standard input `2 + 3 * 4\nquit\n`, exits with code 0,
prints `> 14.00\n> ` to standard output, and prints nothing to standard
error.

### Constraints checked in review

These are rules about how the code is written, not how it behaves. They have
no tests. The reviewer agent checks them against the diff.

*   No `eval`, `exec`, `compile` or `ast` anywhere in `src/calculator/`.
*   Standard library only in `src/`. `pytest` is used only in `tests/`.
*   No `except Exception`, `except BaseException` or bare `except:` in
    `src/calculator/`. The loop catches exactly `InvalidInputError`,
    `DivisionByZeroError`, `EOFError` and `KeyboardInterrupt`.
*   Every function has type hints. Public modules, classes and functions
    have short docstrings.
*   No function longer than about 20 lines.

## Technical Plan (Architecture)

### Components

The package has two code modules, plus the file that makes
`python3 -m calculator` work:

```text
             stdin                                  stdout
               |                                      ^
               v                                      |
  +---------------------------------------------------------------+
  | cli.py   main() -> int                                        |
  |   reads a line with input("> ")                               |
  |   "quit" -> exit 0      blank -> ask again                    |
  |   otherwise:                                                  |
  |     try evaluate(line) -> format_result(value) -> print       |
  |     except InvalidInputError     -> print invalid-input line  |
  |     except DivisionByZeroError   -> print division line       |
  |   EOFError / KeyboardInterrupt   -> print newline, exit 0     |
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

  __main__.py: calls cli.main() and exits with its return code
```

The modules depend on each other in one direction only: `cli.py` imports
from `evaluator.py`, and `evaluator.py` imports nothing from the package.
`evaluator.py` does no input or output, so most tests call it directly
without simulating a terminal.

### Public interface

Tests may import only these names. Everything else in the package is
private, so the planner and coder may name and arrange it freely.

`calculator.evaluator`:

*   `class CalculatorError(Exception)`: base class for the calculator's own
    errors.
*   `class InvalidInputError(CalculatorError)`: the line is not a valid
    expression.
*   `class DivisionByZeroError(CalculatorError)`: a divisor works out to
    zero.
*   `MAX_LINE_LENGTH: int = 200`.
*   `evaluate(text: str) -> float`: computes the unrounded result of one
    line. Raises `InvalidInputError` or `DivisionByZeroError`, and nothing
    else, for any string of 200 characters or fewer.
*   `format_result(value: float) -> str`: returns `f"{round(value, 2):.2f}"`.
    If that text is `-0.00`, it returns `0.00` instead.

`calculator.cli`:

*   `PROMPT: str = "> "`.
*   `INVALID_INPUT_MESSAGE: str = "Error: invalid input"`.
*   `DIVISION_BY_ZERO_MESSAGE: str = "Error: division by zero"`.
*   `QUIT_COMMAND: str = "quit"`.
*   `main() -> int`: runs the prompt loop and returns the exit code, which
    is always 0.

`DivisionByZeroError` is the calculator's own class. It does not reuse
Python's `ZeroDivisionError`. That way the loop can catch only errors the
calculator raised on purpose. A `ZeroDivisionError` from a bug elsewhere
still crashes with a traceback, so the bug can be seen.

### How one line is handled

`main()` repeats these steps until it returns:

1.  **Read.** Call `input(PROMPT)`. Python writes the prompt to standard
    output and returns the line without its trailing newline.
2.  **Quit.** If the line is exactly `quit`, return 0. Nothing is trimmed
    first, so `quit ` and `QUIT` go on to step 4 and fail there as invalid
    input.
3.  **Blank.** If the line is empty or holds only spaces and tabs, go back
    to step 1 without printing anything. This check comes before the length
    check, so 300 spaces also counts as a blank line.
4.  **Evaluate.** Call `evaluate(line)`, which:
    1.  raises `InvalidInputError` if the line has more than 200 characters;
    2.  splits the line into tokens:
        *   a number, matching `[0-9]+(\.[0-9]{1,2})?` with ASCII digits
            only;
        *   one of `+`, `-`, `*`, `/`, `(`, `)`;
        *   spaces and tabs, which are skipped.

        Any other character raises `InvalidInputError`. `2.500` splits
        into `2.50` then `0`; two numbers side by side then fail in the next
        step.
    3.  parses the whole token list into a tree, using the grammar below.
        If the tokens don't form exactly one complete expression, it raises
        `InvalidInputError`. No arithmetic is done in this step.
    4.  computes the tree. If the right-hand side of a `/` is `0.0`, it
        raises `DivisionByZeroError`.
5.  **Print.** Print `format_result(value)`, or the message for whichever
    error was raised, then go back to step 1.

Because the whole line is parsed before any arithmetic, a malformed line
always gives `Error: invalid input`, even if it also divides by zero. For
example, `1/0 +` is invalid input.

Grammar used in step 4.3. Tokens are already separated, so whitespace does
not appear:

```text
expr   = term   { ("+" | "-") term }
term   = factor { ("*" | "/") factor }
factor = NUMBER | "(" expr ")"
```

There is no rule for a sign in front of a factor, so `-3`, `+3`, `2*-3` and
`-(1)` all fail to parse.

### Error handling and exit

*   **What the loop catches.**
    *   `InvalidInputError` and `DivisionByZeroError`, which it prints as
        their message lines.
    *   `EOFError` and `KeyboardInterrupt`, which make it print one newline
        and return 0.
*   **Where the catch sits.** The `try` covers both reading and evaluating,
    so Ctrl-C while a line is being computed behaves the same as Ctrl-C at
    the prompt.
*   **What the loop does not catch.** It has no `except Exception` or bare
    `except`. Any other exception is a bug, and it crashes with a traceback.
    This is how the design meets CLAUDE.md's "fail loudly, never swallow
    errors" rule while still keeping the loop running.
*   **`__main__.py`.** It contains only `raise SystemExit(main())`, inside an
    `if __name__ == "__main__":` guard.

### Output transcripts

All output goes to standard output. Because `input()` prints the prompt
with no newline after it, results appear right after a prompt. Each block
below shows the exact standard input given and the exact standard output
produced. This was checked against Python 3.13 with standard input replaced
by a text stream.

| Standard input | Standard output | Exit code |
| --- | --- | --- |
| `2 + 3 * 4\nquit\n` | `> 14.00\n> ` | 0 |
| `1/0\n2*-3\nquit\n` | `> Error: division by zero\n> Error: invalid input\n> ` | 0 |
| `\n   \n1+1\nquit\n` | `> > > 2.00\n> ` | 0 |
| `1+1\n` then end of input | `> 2.00\n> \n` | 0 |
| Ctrl-C at the first prompt | `> \n` | 0 |

### How tests drive the loop

*   **Normal runs and end of input.** Tests replace `sys.stdin` with an
    `io.StringIO` holding the input lines, using `monkeypatch.setattr`, and
    read standard output with `capsys`. The real `input()` then prints the
    prompt and reads from the replaced stream. At the end of the stream it
    raises `EOFError`, which is the same path as Ctrl-D.
*   **Ctrl-C.** Tests replace `builtins.input` with a function that raises
    `KeyboardInterrupt`. Because the real `input()` is not called, no prompt
    is printed, and the expected output is just `\n`.
*   **Running the program for real.** One end-to-end test starts a separate
    process with `subprocess.run([sys.executable, "-m", "calculator"], ...)`.
    It passes the input, a timeout, and `PYTHONPATH=src` in the
    environment. The root `pytest.ini` setting `pythonpath = src` only
    applies inside pytest's own process, not to a child process.

## Alternatives Considered

### Alternative A: Python's `eval()`

*   **Pros**: One line of code. Precedence and brackets come for free.
*   **Cons**: It runs any Python the user types. For example,
    `__import__('os').system('rm -rf ~')` would run. It also accepts `**`,
    `%`, `1e3` and every other Python form this spec rejects.
*   **Reason for Rejection**: Rejected by author: running arbitrary code from
    user input is not acceptable in any form.

### Alternative B: `ast.parse` with a list of allowed node types

*   **Pros**: No hand-written parser. Python's own parser handles
    precedence and brackets. Running is safe as long as only number and
    arithmetic nodes are allowed.
*   **Cons**:
    *   It turns each number into its value and throws away the text the
        user typed. So `2.5`, `2.50` and `2.500` look the same, and so do
        `.5`, `5.`, `1_000`, `1e3`, `0x10` and `1j`. The two-decimal rule and
        the "no `.5` or `5.`" rule are rules about the text, so a separate
        scanner over the raw line would be needed anyway. That is most of a
        tokenizer.
    *   It accepts many Python-only forms that each need blocking:
        comparisons, `1 if 2 else 3`, comments, `**`, `//`, `%`.
    *   Its error types and nesting limits differ between Python versions.
*   **Reason for Rejection**: Rejected by author, after all seven brainstorm
    reviewers recommended against it. It would need a tokenizer anyway, plus
    a node allow-list. The hand-written tokenizer and parser do the whole job
    with one set of rules.

### Alternative C: Shunting-yard parser

*   **Pros**: No recursion at all, so nesting depth can never crash it.
*   **Cons**: Mistakes such as `2 3`, `()` and `(1)(2)` are awkward to catch.
    The algorithm only tracks operators and operands, not whether the input
    follows a grammar. The grammar would also not be written anywhere in the
    code.
*   **Reason for Rejection**: Rejected by author. The 200-character limit
    already keeps recursion depth safe (see Goals), so shunting-yard's one
    advantage doesn't matter here.

### Alternative D: Exact arithmetic with `fractions.Fraction` or `decimal`

*   **Pros**:
    *   Results are exact. `round(2.675, 2)` would give `2.68`.
    *   Rounding halves up, as taught in school, becomes possible.
    *   Negative zero can't occur.
*   **Cons**:
    *   It reverses the author's decision to use `round()` on floats.
    *   It needs its own formatting code.
    *   Very long inputs make very large integers. Python refuses to turn an
        integer of more than 4300 digits into text.
*   **Reason for Rejection**: Rejected by author. Floats are enough for this
    test run, and their rounding is pinned down by worked examples in the
    acceptance criteria.

### Alternative E: A separate check for `inf` and `nan` results

*   **Pros**: It guards against overflow if the length limit ever changes.
*   **Cons**: With the 200-character limit, no input can produce `inf` or
    `nan`; the arithmetic is in Goals. The check would be dead code, which
    CLAUDE.md forbids, and no test could reach it, which breaks the rule that
    every acceptance criterion has a test.
*   **Reason for Rejection**: Rejected by author during drafting.

### Alternative F: A 50-level limit on bracket nesting

*   **Pros**: It protects against deep recursion even if the length limit
    changes. Its behaviour can be tested.
*   **Cons**: The 200-character limit already caps nesting at 99 levels,
    which a recursive parser handles. This was checked with a prototype under
    pytest. The limit would add one more rule, check and test for no
    practical gain.
*   **Reason for Rejection**: Rejected by author during drafting.

### Alternative G: Reuse Python's `ZeroDivisionError`

*   **Pros**: One less class. Python's float division raises it already.
*   **Cons**: If the loop catches `ZeroDivisionError`, it also catches one
    raised by a bug anywhere in the code path, and hides it as
    `Error: division by zero`. That is the kind of silent swallowing
    CLAUDE.md forbids.
*   **Reason for Rejection**: Decided during drafting, as part of the
    Technical Plan the author approved. The calculator raises its own
    `DivisionByZeroError`.

### Alternative H: Layout outside CLAUDE.md's convention

Two layouts were considered:

*   a single root `calculator.py`, run as `python calculator.py` (the
    original request);
*   a `calculator/` folder with its own `src/` and `tests/`.

*   **Pros**: The first matches the original run command. The second keeps
    the feature in one folder.
*   **Cons**: Both break the Layout section of CLAUDE.md, which says
    `src/<package>/` and `tests/` at the root. The reviewer agent checks code
    against CLAUDE.md, so it would flag either one.
*   **Reason for Rejection**: Rejected by author in favour of
    `src/calculator/` and root `tests/`.

### Alternative I: Other choices the author rejected during brainstorming

*   **Accepting `quit` in any case or with spaces around it.** Rejected by
    author: only the exact lowercase `quit` is accepted.
*   **A startup hint such as "Type quit to exit".** Rejected by author: the
    program prints nothing before the first prompt.
*   **Exit code 130 after Ctrl-C (the usual shell convention).** Rejected by
    author: all exits use code 0.
*   **A third error message for over-long lines.** Rejected by author: they
    get `Error: invalid input`.
*   **Adding the `ty` type checker now.** Rejected by author for this
    change. CLAUDE.md allows only `pytest` as a dev dependency, and the
    pipeline does not run `ty`. Deferred to a later change.

--------------------------------------------------------------------------------

## Non-Functional Requirements

*   **Security**: user input is never run as code. No `eval`, `exec`,
    `compile` or `ast`; see Constraints checked in review.
*   **Performance**: none critical. The 200-character limit bounds the work
    done for each line.
*   **Rollout and rollback**: none. This is a new package with no users, no
    stored data and no other code depending on it. To roll back, revert or
    don't merge the single pull request.

### Future Improvements

*   **`ty` type checking**: add it as a dev dependency and a pipeline step.
    This needs a CLAUDE.md change first.
*   **Usage note in README.md**: the README currently says "No application
    is built yet". This spec does not change the README. Updating it after
    the pull request merges is a separate change.

--------------------------------------------------------------------------------

## Detailed Implementation Plan

This section fixes which files exist and what each one holds. Task order,
and the internals of the tokenizer and parser, are left to the planner
agent, which writes them to `plans/calculator.md`.

### Target Files to Create/Modify

#### 1. `pytest.ini` (Create, at the repository root)

*   **Type / Scope**: Test configuration.
*   **Owner**: the tester stage creates it, before writing any test, so that
    a test can only fail for a real reason, not "module not found".
*   **Proposed Changes**: Exactly these two lines:

    ```ini
    [pytest]
    pythonpath = src
    ```

    This lets `python3 -m pytest -q` from the repository root import
    `calculator` from `src/`. The `pythonpath` option needs pytest 7.0 or
    later.

#### 2. `src/calculator/__init__.py` (Create)

*   **Type / Scope**: Package marker.
*   **Proposed Changes**: A one-line module docstring describing the package.
    No imports and no code.

#### 3. `src/calculator/__main__.py` (Create)

*   **Type / Scope**: Entry point for `python3 -m calculator`.
*   **Proposed Changes**: A module docstring, `from calculator.cli import
    main`, and `raise SystemExit(main())` inside an
    `if __name__ == "__main__":` guard. No other logic, so nothing in it
    needs its own unit test. AC16 covers it end to end.

#### 4. `src/calculator/evaluator.py` (Create)

*   **Type / Scope**: Pure logic. No input or output.
*   **Proposed Changes**:
    *   Public names, exactly as listed under Technical Plan → Public
        interface: `CalculatorError`, `InvalidInputError`,
        `DivisionByZeroError`, `MAX_LINE_LENGTH`, `evaluate`,
        `format_result`.
    *   Private helpers, for which names and shapes are the planner's choice:
        *   a tokenizer that matches the number pattern with explicit
            `[0-9]` (not `\d`);
        *   a recursive-descent parser with one function per grammar rule,
            which builds a tree before any arithmetic;
        *   a function that computes the tree.
    *   Number tokens are converted with `float()` only after they have
        matched the number pattern.
    *   Imports allowed: `re`, `dataclasses` and `typing`, as needed. No
        other module is required.

#### 5. `src/calculator/cli.py` (Create)

*   **Type / Scope**: The prompt loop.
*   **Proposed Changes**:
    *   The constants `PROMPT`, `INVALID_INPUT_MESSAGE`,
        `DIVISION_BY_ZERO_MESSAGE` and `QUIT_COMMAND`.
    *   `main() -> int`, following Technical Plan → How one line is handled
        and Error handling and exit.
    *   It prints with `print()` and reads with `input(PROMPT)`. It does not
        read `sys.stdin` directly, because the tests in AC10–AC15 rely on
        `input()`.
    *   Helper functions are allowed so that each function stays under 20
        lines. For example, one helper could handle a single line and return
        the text to print, or `None`.

#### 6. `tests/test_evaluator.py` (Create)

*   **Type / Scope**: Unit tests.
*   **Proposed Changes**:
    *   Covers AC1–AC9 by calling `evaluate` and `format_result` directly.
    *   Uses `pytest.mark.parametrize` over the table rows.
    *   Error cases use `pytest.raises(InvalidInputError)` or
        `pytest.raises(DivisionByZeroError)`.
    *   AC8 also includes direct `format_result` checks: `format_result(-0.0)`
        returns `"0.00"`, and `format_result(2.0)` returns `"2.00"`.

#### 7. `tests/test_cli.py` (Create)

*   **Type / Scope**: Loop and end-to-end tests.
*   **Proposed Changes**:
    *   **AC10–AC14**: replace `sys.stdin` with `io.StringIO` using
        `monkeypatch`, call `main()`, then assert the return value and the
        exact `capsys` standard output.
    *   **AC13**: also check the error message for each rejected `quit`
        variant. At least one case should show the loop keeps going after it.
    *   **AC15**: replace `builtins.input` with a function that raises
        `KeyboardInterrupt`.
    *   **AC16**: one `subprocess.run` test with `input=`, `timeout=10`,
        `capture_output=True`, `text=True`, and an environment that copies
        `os.environ` and sets `PYTHONPATH` to the absolute path of `src/`.
    *   **AC9**: one test sends a 201-character line through `main()`, so the
        length limit is also checked through the real loop.

No other files change.

*   `specs/calculator.md` is this document.
*   `plans/calculator.md` is written by the planner agent.
*   `README.md`, `CLAUDE.md`, `.gitignore` and `.claude/` are not changed.
    `.gitignore` already ignores `__pycache__/` and `.pytest_cache/`.

### Verification Plan

*   **Build**: none. This is pure Python with no build step.
*   **Unit and loop tests**: `python3 -m pytest -q` from the repository root.
    It must report every test passing, with none skipped.
*   **Manual check**: `cd src && python3 -m calculator`. Type `2 + 3 * 4`,
    expect `14.00`, then type `quit`.
*   **Static analysis**: none in this change. `ty` is deferred.
*   **Test coverage**: no percentage target. Every criterion AC1–AC16 must
    map to at least one test in the plan's criterion → test table.
*   **Minimum versions**: Python 3.10, pytest 7.0.

*Drafted with EGM*
