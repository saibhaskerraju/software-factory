# Stage 9: Implementation Readiness Test

*   **Target:** `specs/calculator.md`, DetailedRange (lines 609–728).
    Reviewers could also read lines 1–608 for reference.
*   **Reviewers** (single pass, run directly):
    *   `egm-implementation-readiness`, using the implementation-readiness
        standard;
    *   `egm-codebase-details`, using the implementation-readiness standard;
    *   `egm-style`.
*   **GoldfishContext:** `CLAUDE.md`, `.claude/commands/build-from-spec.md`,
    `.claude/agents/*.md`, `.claude/hooks/run-pytest.sh`,
    `.claude/settings.json` and `.gitignore`.
*   **Date:** 2026-12-02

**Verdict:** not ready. The only blocker is the status line. Inside the plan,
two gaps leave a decision to the implementer, and two let wrong behaviour
pass every test.

The tags in brackets show which reviewer raised each finding:

*   **IR** is `egm-implementation-readiness`;
*   **CD** is `egm-codebase-details`;
*   **ST** is `egm-style`.

## Blocker

**R1. `Status: Draft`** (line 4, outside the range) [IR, CD]

*   Step 0 of `build-from-spec.md`, step 2 of `planner.md`, and CLAUDE.md
    all stop the pipeline when a spec is not approved.
*   **Fix:** the author sets `Status: Approved` after fixing the spec.

## Major

**R2. Whitespace handling is not pinned down in the code plan** [IR M3,
CD M2]

*   The plan doesn't stop the common shortcuts:
    *   `line.strip() == ""` or `line.isspace()` for the blank check;
    *   `\s` or `str.isspace` in the tokenizer.
*   These shortcuts treat `\r`, `\f`, `\v` and the non-breaking space as
    whitespace. A line such as `1+1\r` would then print `2.00`, and a lone
    `\r` would count as blank.
*   No acceptance-criteria row catches this. `quit\r` fails anyway, because
    its letters are invalid.
*   **Fix:**
    *   The blank check is `line.strip(" \t") == ""`.
    *   The tokenizer skips only `" "` and `"\t"`.
    *   Add rows to the acceptance criteria: `1+1\r` → invalid input, a lone
        `\r` → invalid input, and `1 +1` → invalid input.

**R3. No phasing: import errors hide progress** [IR M2, CD N7, CD N6]

*   **Collection errors.** If tests import the modules at the top of the
    file, pytest refuses to run any test until both `evaluator.py` and
    `cli.py` exist. So the coder can't see the evaluator tests go green
    first.
*   **The pytest hook.** It returns exit code 2 after every edit while any
    test fails. Failing is the tester's expected state, so the tester or
    coder may misread it as an error.
*   **Fix:**
    *   The coder's first task creates all four `src/calculator/` files,
        with the public names in place and `NotImplementedError` in the
        function bodies. From then on, tests fail on assertions, not on
        imports.
    *   Add one sentence: hook failures are expected until the coder stage
        is finished.

**R4. Who owns `pytest.ini`, and why it exists** [CD M1, ST M1, IR N5]

*   **The stated reason is wrong.** Lines 620–621 say `pytest.ini` stops
    "module not found" errors. It can't do that at the tester stage, because
    `src/calculator/` doesn't exist yet. Tester step 4 expects exactly that
    import error.
*   **Ownership is unclear.** `tester.md` only covers files in `tests/`, and
    the coder works through every planned task, so it might also create or
    overwrite `pytest.ini`.
*   **Fix:**
    *   Correct the reason: once `src/calculator/` exists, tests import it
        with no path setup.
    *   The planner lists `pytest.ini` under Files, as a task for the tester
        stage.
    *   The coder does not create or change `pytest.ini`.

**R5. The loop tests in AC10–AC16 lack exact data** [IR M4, ST M4]

*   AC13 says at least one case "should show the loop keeps going", but
    doesn't say which.
*   The way the AC16 test finds `src/` is left open.
*   **Fix:**
    *   **AC13:** for each variant, the input is
        `f"{variant}\n1+1\nquit\n"`. The expected output is
        `"> Error: invalid input\n> 2.00\n> "`, and `main()` returns 0.
    *   **AC16:** use `Path(__file__).resolve().parents[1] / "src"`.
    *   **AC9 loop test:** pin the exact input and expected output.

**R6. "No other files change" contradicts `plans/calculator.md`** [ST M2]

*   **Fix:** write "The planner also writes `plans/calculator.md`. No other
    files are created or changed."

**R7. The imports rule is unclear** [ST M3, IR N6, CD N5]

*   It reads as both an allow-list and a hint.
*   Nothing is said about imports for `cli.py` or for the tests.

## Nit

*   **R8.** Line 435 says `__main__.py` holds "only `raise SystemExit`",
    but lines 642–644 also add a docstring and an import. [CD N3]
*   **R9.** The tree shape and token type are left to the planner. That's
    low risk, but technically leaves the planner a decision. [IR N7]
*   **R10.** "Under 20 lines" (line 678) doesn't match "about 20 lines"
    (line 297). [IR N8]
*   **R11.** No agent owns the manual check. Assign it to the human before
    merge, or drop it, since AC16 covers the same thing. [IR N9]
*   **R12.** The minimum is Python 3.10, but the expected values were
    computed on 3.13. Rounding is the same across these versions, so say so.
    [IR N10]
*   **R13.** Wording [ST N5–N17]:
    *   "fixes" should be "specifies";
    *   the "Create/Modify" heading should be "Files to Create";
    *   the pytest 7.0 minimum is stated twice;
    *   the `__init__.py` docstring text isn't given;
    *   "shapes" is vague;
    *   "computes the tree" should be "evaluates the tree and returns a
        float";
    *   the "For example, one helper could…" sentence should be dropped;
    *   "the table rows" doesn't say which table;
    *   the AC9 bullet should come first;
    *   "pure Python with no build step" should just be "none";
    *   the "*Drafted with EGM*" footer should go.

## Checked and found accurate [CD]

*   **pytest.** The `pythonpath` option needs pytest 7.0 or later, and the
    hook runs from the repository root.
*   **Running with `-m`.** `python3 -m calculator` from `src/` puts that
    folder on Python's import path. The `if __name__ == "__main__":` guard
    is true when the package runs with `-m`.
*   **`input()` in tests.** With replaced input and output streams,
    `input()` writes the prompt to standard output. A monkeypatched
    `builtins.input` reaches the bare `input` call in `cli.py`.
*   **Subprocess prompt.** The prompt is flushed when standard input is a
    pipe, so the AC16 output is right.
*   **Negative zero.** `f"{round(-0.0, 2):.2f}"` gives `-0.00`, so the
    `format_result(-0.0)` check is meaningful.
*   **Recursion depth.** 99 nesting levels stay well under the recursion
    limit.
*   **`.gitignore`.** It already covers `__pycache__/` and
    `.pytest_cache/`, and it matches none of the planned paths.
*   **Pipeline files.** The planner template has the criteria-to-tests table
    the spec refers to. The reviewer's diff command will show untracked new
    files.
