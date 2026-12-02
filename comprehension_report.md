# Stage 6: Comprehension Test

*   **Target:** `specs/calculator.md`. FeatureRange is lines 1–608 and
    DetailedRange is lines 609–728.
*   **Reviewer:** `egm-comprehension`, run directly with no document standard
    and no GoldfishContext. It read the spec only.
*   **Date:** 2026-12-02

## Paraphrase: FeatureRange (lines 1-608)

The document specifies a small interactive calculator that runs in a terminal (`python3 -m calculator`). It prints the prompt `> `, reads one line, and evaluates `+ - * /` with brackets using normal precedence, working left to right within a level. It prints the result as a float rounded once with `round(x, 2)` and shown to two decimals, with `-0.00` shown as `0.00`. If the line is bad it prints one of two fixed lines: `Error: division by zero`, or `Error: invalid input` for everything else. Input is deliberately strict: no unary signs, at most two decimals, ASCII digits only, at most 200 characters. That length cap is the stated reason why overflow and deep recursion cannot happen. Blank lines are ignored. Only the exact line `quit`, end of input, or Ctrl-C ends the program, always with exit code 0. EOF and Ctrl-C first print a newline.

The real purpose is a trial run of an agent pipeline (spec, plan, tests, code, review, PR). The feature is kept small so that any failure points at the pipeline. The design has two modules. `evaluator.py` is pure: it checks length, tokenizes, parses the whole line into a tree, then computes it, so "invalid" always beats "divide by zero". `cli.py` runs the loop and catches exactly four exception types. Tests drive the loop by replacing `sys.stdin` or `builtins.input`, plus one subprocess test. Alternatives rejected: `eval`, `ast`, shunting-yard, exact decimals, an inf/nan check, a nesting limit, reusing `ZeroDivisionError`, and other layouts.

## Paraphrase: DetailedRange (lines 609-728)

Seven files are created. `pytest.ini` (`pythonpath = src`) is written by the tester before any test. `__init__.py` holds only a docstring. `__main__.py` holds only `raise SystemExit(main())`. `evaluator.py` exposes the listed public names, with a private regex tokenizer that uses `[0-9]`, a recursive-descent parser and a tree evaluator. `cli.py` holds the constants and `main()`, reads only through `input(PROMPT)`, and may use helpers. `tests/test_evaluator.py` covers AC1-AC9 with parametrized cases. `tests/test_cli.py` covers AC10-AC16 with monkeypatch, capsys and one subprocess run, plus a 201-character line sent through `main()`. Nothing else changes. To verify: pytest passes with nothing skipped, a manual run works, every AC maps to a test, and minimum versions are Python 3.10 and pytest 7.0.

## Findings

Both paraphrases came easily and match what the spec intends, so no section
is a blocker.

### Blocker

None.

### Major

1.  **Names are used about 180 lines before they are defined** (lines
    159–167 and 197–222).
    *   The acceptance criteria rely on `format_result(evaluate(line))`,
        `main()`, `InvalidInputError` and `DivisionByZeroError`.
    *   These are only defined at lines 345–367.
    *   **Fix:** add a pointer at line 160 to Technical Plan → Public
        interface, or move Public interface before the acceptance criteria.
2.  **References to outside material are not linked** (lines 23, 129, 433,
    496 and 532).
    *   These are `concepts_brief.md`, "all seven brainstorm reviewers", and
        CLAUDE.md rules cited by name.
    *   **Fix:** give each file's path, say in one line what CLAUDE.md is,
        and drop "seven".

### Nit

3.  **"If the right-hand side of a `/` is `0.0`"** (line 400).
    *   "is" could be read as an identity or text test.
    *   `1 / ((0 - 1) * 0)` gives a divisor of `-0.0`.
    *   **Fix:** write "compares equal to `0.0` (including `-0.0`)", and add
        that case to AC6.
4.  **A line of 300 spaces is blank, not over-long, but no test covers it**
    (lines 383–385). **Fix:** add a 300-space line to AC12.
5.  **"about 20 lines" vs "under 20 lines"** (lines 297 and 677). **Fix:**
    pick one, for example "at most 20 lines, not counting the docstring".
6.  **"nothing else, for any string of 200 characters or fewer"** (lines
    355–356). This implies longer strings might raise something else.
    **Fix:** write "for any string".
7.  **"Imports allowed … No other module is required"** (lines 663–664).
    It is unclear whether other modules are forbidden or just unneeded.
    **Fix:** state which.
8.  **"two code modules, plus the file that makes `python3 -m calculator`
    work"** (lines 303–304) leaves out `__init__.py`.
9.  **It is unclear whether `print` is inside the `try`** (lines 428–430).
    CUJ 3 promises Ctrl-C "at any time" without a traceback. **Fix:** say
    the `try` also wraps the `print`, or narrow CUJ 3.
10. **`> \n` vs `\n` for Ctrl-C** (line 452 vs line 277). They look
    contradictory until lines 461–463. **Fix:** annotate the table row.
11. **"exit code 0" in AC10–AC13** (lines 254–265). These tests call
    `main()`, so what they actually check is the return value. **Fix:**
    write "`main()` returns 0".
12. **"Each character can grow the result by at most a factor of 10"**
    (lines 89–92) is stated with no reasoning behind it.

    *Main-session note:* the Stage 5 inventive catalyst showed this claim is
    false, not just unexplained. See `zoom_out_report.md`.
13. **"EGM" is not defined** (line 728).
