# Command-Line Calculator

* **Author:** saibhaskerraju
* **Date:** 2026-12-02

## Overview

A small interactive calculator that runs in a terminal. The user starts it with
`python3 -m calculator` (from `src/`, or with `PYTHONPATH=src` from the repo
root). It shows a prompt and reads one line at a time. Each line is an
arithmetic expression using `+ - * /` and parentheses, with the usual rules:
`*` and `/` are done before `+` and `-`, and operators of the same level are
done left to right. The program prints the result with exactly two decimal
places, or prints an error line and asks again. It stops when the user types
`quit`.

The main purpose is not the calculator itself. It is a **test run of this
repo's agent pipeline** (spec → plan → tests → code → review → PR). The
calculator is small, so most of the value is in seeing whether the planner,
tester, coder and reviewer agents can build it from a spec without guessing.
CLAUDE.md forbids agents from guessing, so every rule a test depends on has to
be written down.

Decisions the author has already made:

- Python 3 standard library only. `pytest` is the only dev dependency.
- Layout follows CLAUDE.md: package in `src/calculator/`, tests in `tests/`,
  plus a root `pytest.ini` with `pythonpath = src`. The original request was
  `python calculator.py`; it was replaced by this layout so that no CLAUDE.md
  rule has to be overridden.
- `eval()` is not used.
- Numbers typed by the user are never negative. A `-` with nothing to its left
  is invalid, so `-3`, `2 * -3` and `-(1)` are rejected.
- A number has at most two digits after the decimal point. `2.500` is
  rejected (three digits, even though the last is zero). `.5` and `5.` are
  rejected.
- Results may be negative: `2 - 5` prints `-3.00`.
- The result is rounded once, at the end, with Python's `round(x, 2)`, and is
  always shown with two decimals: `4 / 2` prints `2.00`.
- A result that would show as `-0.00` is shown as `0.00`.
- Division by zero and invalid input each print their own line starting with
  `Error:`, and the prompt comes back.
- Only the exact line `quit` (lowercase, no spaces around it) ends the
  program. `QUIT`, ` quit` and `quit ` are invalid input.
- End of input (Ctrl-D) and Ctrl-C end the program quietly, with no Python
  traceback.

## Analysis

Seven independent reviewers (design, codebase details, zoom-out,
comprehension, implementation readiness, structure, inventive catalyst) read
the concept. None of them was given this conversation. Their findings
overlap heavily, which is a strong signal. Grouped by theme, most important
first. Number facts below were checked by running Python 3.13 in this repo.

### 1. The exact console output is not defined (all 7 reviewers: blocker)

The tester agent writes tests that compare exact output. Today it would have
to invent:

- **The prompt text.** Python's `input("> ")` writes the prompt to standard
  output. When input is piped in or faked in a test, the prompt is not
  followed by a newline. So for the input lines `1+2` and `quit`, the captured
  output is `> 3.00\n> `, not `3.00\n`. The spec must give the prompt
  literally, and tests must expect it in the output.
- **The result line.** Just `3.00`, or something like `= 3.00`?
- **Which stream errors go to.** Standard output or standard error? Tests
  check the two separately.
- **The two error messages.** "Starts with `Error:`" lets a test check the
  prefix. But a test can't prove the two errors are different, or that the
  right one was printed, unless the wording is fixed. Leaving the wording open
  means the planner or tester writes it, and agents may not write spec
  content. Every reviewer recommended fixing two exact strings, for example
  `Error: division by zero` and `Error: invalid input`.
- **What happens on exit.** Does `quit`, end of input or Ctrl-C print anything,
  such as a newline so the shell prompt starts on a fresh line? What exit
  code is returned: 0 for all three, or 130 for Ctrl-C as shells usually do?

Recommended fix: an "Input and output" section with one short worked
transcript per case (success, each error, `quit`, end of input, Ctrl-C). Each
gives the input lines, the exact standard output, the exact standard error and
the exit code.

### 2. The input grammar has holes (6 of 7 reviewers: blocker or major)

These inputs have no defined result:

- **Spaces.** Are `2+3` and `2 + 3` both valid? Are tabs allowed? Are spaces
  at the start or end of an expression allowed? If ` 2+3 ` works but ` quit`
  is an error, that is a deliberate difference and must be written down, or
  the reviewer will report it as a bug.
- **Empty or blank line.** Is it an error, or does the prompt just come back
  (as in Python's own interactive prompt)?
- **Unary plus.** Only unary minus is banned. `+3` and `2 * +3` aren't covered.
- **Odd forms.** Leading zeros (`007`, `00.50`); two numbers side by side
  (`2 3`); empty brackets `()`; a number next to a bracket (`2(3)`,
  `(2)(3)`); unbalanced brackets; doubled operators (`2++3`); and the excluded
  operators `**`, `%`, `//`. "Out of scope" doesn't say whether these must be
  rejected.
- **Non-ASCII digits.** Python's `float()` accepts `"١٢"` (Arabic-Indic digits)
  and returns `12.0`, and `"²".isdigit()` is `True`. Both were checked here. A
  coder who checks numbers with these functions would accept them. Python
  regular expressions' `\d` also matches them unless told otherwise. The spec
  should say "digits are ASCII 0–9 only".
- **Python-only number forms.** `float()` also accepts `1_000`, `1e3`, `inf`
  and `nan`.

Recommended fix (raised by four reviewers on their own): put a short grammar
in the spec and say that any line that doesn't match it is invalid input. For
example:

```
line    = ws expr ws
expr    = term   { ws ("+" | "-") ws term }
term    = factor { ws ("*" | "/") ws factor }
factor  = number | "(" ws expr ws ")"
number  = digit { digit } [ "." digit [ digit ] ]
digit   = "0" | "1" | ... | "9"      (ASCII only)
ws      = { " " | TAB }
```

Because there is no rule for a sign in front of a number, unary minus and
unary plus are both rejected without any extra code. All the odd forms above
fail to match. Leading zeros match, which is the simplest choice; the spec
should say whether that is intended.

### 3. How to evaluate the expression (all 7 reviewers agree)

The question was left open: a hand-written parser, or Python's `ast` module
with a list of allowed node types.

Every reviewer recommends the **hand-written parser** and rejects `ast`:

- `ast.parse` turns each number into its value and throws away the text the
  user typed. `2.5`, `2.50` and `2.500` all become the same value, and so do
  `.5`, `5.`, `1_000`, `1e3`, `0x10` and `1j`. The "at most two decimals" and
  "no `.5` or `5.`" rules are rules about the *text*, so they can't be checked
  from the `ast` result. You would need a separate scanner over the raw text
  first, which is most of a tokenizer anyway, so `ast` saves nothing.
- `ast` accepts a lot of Python that would each need blocking: `**`, `//`,
  `%`, comparisons, `1 if 2 else 3`, comments. Each gap is a likely reviewer
  finding.
- Its error types and limits differ between Python versions.

The hand-written version has two parts:

1. **Tokenizer:** splits the line into numbers, operators and brackets, using
   one regular expression with ASCII digits only.
2. **Recursive-descent parser:** one small function per precedence level
   (expression, term, factor).

It is roughly 50–80 lines, every function stays under 20 lines as CLAUDE.md
asks, and each grammar rule maps to one test.

The spec should record this choice and why `ast` was rejected. The project's
spec standard requires rejected options to be written down.

### 4. Which error wins, and the error-handling rule in CLAUDE.md (5 of 7: major)

- **Which error wins.** `1/0 +` both divides by zero and is malformed. A
  parser that calculates while it reads reports division by zero. One that
  reads the whole line first reports invalid input. Recommended rule: check
  the whole line first, so a malformed line is always "invalid input".
  Division by zero then means a divisor that *works out* to zero, including
  `1/(2-2)`, `1/0.00` and `0/0`.
- **Conflict with "fail loudly".** CLAUDE.md says "raise specific exceptions,
  never swallow errors silently". The loop has to catch errors and keep
  going, and catch Ctrl-C and end of input to exit quietly. Unless the spec
  says this is intended, the reviewer agent is likely to flag it. Recommended
  rule:
  - the evaluator raises two specific exception types;
  - only the loop turns those two into `Error:` lines;
  - the loop catches `EOFError` and `KeyboardInterrupt` by name;
  - any other exception still crashes with a traceback, so real bugs stay
    visible;
  - a catch-all `except Exception` is forbidden.

### 5. Floating-point results that break "always two decimals" (6 of 7: blocker or major)

The concept accepted one float quirk (`round(2.675, 2)` gives `2.67`). The
reviewers found more, all checked here:

- **Ties round to even, not up.** `round(1/8, 2)` gives `0.12`, not `0.13`.
  `round(3/8, 2)` gives `0.38`. Two-decimal inputs make these easy to hit. A
  tester using school rounding will write the wrong expected value.
- **Negative zero after rounding.** The exact value `-0.0` is rare, but a small
  negative result is common. `(0-1)/300` is about `-0.0033`, and both
  `round()` and formatting show it as `-0.00`. The rule must apply to the
  *displayed* text: "if it would print `-0.00`, print `0.00`".
- **Infinity.** Number literals have no length limit. `float("9"*400)` is
  `inf`, and formatting it with two decimals prints `inf`, not a two-decimal
  number. Two huge literals multiplied together also give `inf`, and
  `inf - inf` gives `nan`. The spec says nothing about this case.
- **Very deep brackets.** A recursive-descent parser uses about three Python
  stack frames per bracket level. A few hundred nested `(` reach Python's
  recursion limit and raise `RecursionError`, which is a traceback the concept
  promises never to show.

The spec needs a rule for each. Simple options: a non-finite result is
invalid input (or a third error); limit line length and bracket depth and
report going over as invalid input; and state the rounding rule with `1/8 →
0.12` and `5.35 / 2 → 2.67` as worked examples.

**Inventive alternative (one reviewer):** compute with the standard library's
`fractions.Fraction` instead of floats. All four operations are then exact,
and `inf`, `nan` and negative zero can't occur. The `2.675` quirk goes away,
and rounding becomes one integer step you control, half-up or half-even, your
choice. The cost: it reverses your "use `round()`" decision, and very long
inputs make very large integers. Python refuses to turn an integer over 4300
digits into text, so a line-length limit is still needed. This is an option,
not a recommendation everyone made. The other six reviewers worked within the
float decision.

### 6. Test seam and file layout (5 of 7: major)

If every test drives the full prompt loop, every arithmetic test depends on
the prompt text and the loop. Reviewers recommend the spec name a small public
surface and nothing deeper:

- a pure function that turns one line of text into a result or raises one of
  the two errors;
- a formatting function, from number to two-decimal text;
- a loop function, `main() -> int`, in a named module, with a one-line
  `src/calculator/__main__.py` that only calls it. This avoids an awkward
  `test___main__.py` and stops the loop from starting when a test imports
  the module.

Tests can then fake input by replacing `input` (or by passing a read
function) and raise `EOFError` or `KeyboardInterrupt` without starting a real
process. At most one end-to-end test should run `python3 -m calculator` as a
separate process. Such a test must set `PYTHONPATH=src` itself, because
`pytest.ini`'s `pythonpath` only affects pytest's own process. It must also
pass its input and a timeout.

### 7. Pipeline friction this test run will hit (4 of 7: major, process)

These are not spec defects. They will affect what this test run tells you.

- **The pytest hook during the tester stage.** `.claude/hooks/run-pytest.sh`
  runs the whole suite after every file edit and reports failure while any
  test fails. The tester's job is to write failing tests, so every one of its
  writes gets a failure report. This is expected noise, but it can push the
  tester to "fix" things. Decide whether to accept the noise or change the
  hook for this run.
- **Who creates `pytest.ini`.** The planner writes only `plans/`, the tester
  only `tests/`, the coder only `src/`. Nobody is assigned the root
  `pytest.ini`. Without it, the tester's first run fails with "module not
  found". That looks the same as "not implemented yet", so the tester can't
  tell its tests fail for the right reason. `pythonpath` needs pytest 7.0 or
  later.
- **Branch name.** This session is on `add-calculator`. The build command
  creates `feature/<spec name>` unless the session requires a branch. Choose
  the spec filename, for example `specs/calculator.md`, with this in mind.
- **Reviewer diff.** One reviewer noted that the reviewer agent works out its
  diff from `origin/main` or `origin/HEAD`. If those refs are missing locally,
  it may review an empty or partial diff. This is worth checking before the
  run.

### 8. Smaller points

- Use `python3`, not `python`, to match CLAUDE.md. On some Linux systems
  `python` doesn't exist.
- Ctrl-C during calculation is effectively the same as at the prompt. One
  sentence, "Ctrl-C at any time exits quietly", covers both.
- `quit\r`, from a file with Windows line endings, is invalid under the exact
  `quit` rule. Say so or call it out of scope.
- Very large results print every digit and lose precision past about 16
  significant digits. Accept this explicitly so the reviewer doesn't flag it.
- Leaving `ty` out doesn't remove CLAUDE.md's rule that every function has
  type hints.
- Zoom-out questioned the two-decimal *input* limit as arbitrary, because it
  rejects `0.125`. It is acceptable as deliberate edge-case material for a
  pipeline test, but the spec should say that is why it exists.
- Comprehension suggested error messages that name the rule broken, for
  example "negative numbers are not supported". That conflicts with fixing
  two exact strings. It's a trade-off for you, not a defect.

### Ideal final result

One pure function: a strict tokenizer, then a small parser, then evaluation,
then two-decimal formatting. It can only ever produce three outcomes: a
two-decimal result, `Error: invalid input`, or `Error: division by zero`. That
holds because of how it is built, not because a catch-all hides failures.
Around it sits a loop of about ten lines that handles the prompt, `quit`, end
of input and Ctrl-C. Every rule in the spec maps to a numbered acceptance
criterion with concrete input and expected output, so the tester and coder
never have to guess.

## Goals vs. Non-Goals

* **In-Scope Goals:**
  * Interactive prompt loop run with `python3 -m calculator`.
  * `+ - * /` and parentheses, normal precedence, left to right within a
    level.
  * Non-negative number literals with at most two decimals, ASCII digits only.
  * Two-decimal output using Python `round()` rules (ties to even), with
    `-0.00` shown as `0.00`.
  * Two distinct, fixed `Error:` messages: division by zero and invalid input.
  * Exact `quit`. End of input and Ctrl-C exit quietly.
  * A blank line, or one of only spaces and tabs, shows the prompt again,
    with no error.
  * Root `pytest.ini` so `python3 -m pytest -q` works from the repo root.
* **Out-of-Scope Non-Goals (rejected as invalid input where typed):**
  * Unary minus and unary plus.
  * `**`, `%`, `//`, scientific notation (`1e3`), `_` in numbers, hex, `inf`,
    `nan`.
  * Implicit multiplication (`2(3)`).
* **Out-of-Scope Non-Goals (not built):**
  * Variables, history, help command, one-shot command-line mode.
  * A startup hint such as "Type quit to exit". The program prints nothing
    before the first prompt.
  * The `ty` type checker (deferred to a later change).

## Alternatives Weighed

* **`eval()`.** Rejected by author: it runs any Python the user types, for
  example `__import__('os').system(...)`.
* **`ast.parse` with a list of allowed nodes.** Rejected by all seven
  reviewers and confirmed by the author. It throws away the number text the
  decimal rules depend on, accepts many Python-only forms that each need
  blocking, and its errors vary by Python version.
* **Shunting-yard parser.** Raised by one reviewer. It needs no recursion, but
  it handles mistakes like `2 3`, `()` and `(1)(2)` awkwardly. Not
  recommended.
* **Root `calculator.py` run as `python calculator.py`.** Rejected by author:
  it breaks CLAUDE.md's `src/<package>/` layout.
* **A `calculator/` folder holding its own `src/` and `tests/`.** Rejected by
  author: it conflicts with CLAUDE.md's Layout section and would get flagged
  by the reviewer agent.
* **`decimal` with half-up rounding.** Rejected by author in favour of
  `round()`.
* **`fractions.Fraction` exact arithmetic.** Proposed by one reviewer.
  Rejected by author: keep floats with `round()`, and accept ties-to-even
  rounding, with `inf`/`nan` handled by the limits in decision 7.
* **Adding `ty` now.** Rejected by author: CLAUDE.md allows only `pytest` as a
  dev dependency, and the pipeline doesn't run it. Deferred.
* **Accepting `quit` in any case, or with spaces around it.** Rejected by
  author: only the exact lowercase `quit` is accepted.

## Key Decisions & Staging for Next Steps

**Settled:** everything listed under Overview, plus all eleven decisions
below. The author accepted every review recommendation, chose silent
re-prompt for item 5, and chose floats with `round()` for item 8.

1. Evaluation approach: a hand-written tokenizer plus recursive-descent
   parser; `ast` rejected.
2. Exact strings: prompt `> `; result line is just the number (for example
   `14.00`); errors `Error: division by zero` and `Error: invalid input`. All
   output goes to standard output.
3. Exit: `quit`, end of input and Ctrl-C all exit with code 0. End of input
   and Ctrl-C print one newline so the shell prompt starts on a fresh line.
   Exit code 0 for Ctrl-C is deliberate, not the shell convention of 130.
4. Grammar: as in Analysis §2. Spaces and tabs are allowed anywhere between
   tokens and at the start and end of an expression; only the `quit` check is
   exact. Leading zeros allowed.
5. Blank line, or a line of only spaces and tabs: no output; the prompt is
   shown again. This is not an error.
6. The whole line is checked before calculating; a malformed line is always
   invalid input.
7. Line length is capped at 200 characters; a longer line is invalid input.
   The author accepts that a correct but over-long expression gets
   `Error: invalid input`; there is no third error message.

   *Revised during drafting:* the brief first also made `inf`/`nan` results
   invalid input and capped bracket depth at 50. Both were dropped, for two
   reasons:
   *   **`inf` and `nan` can't occur.** Within 200 characters, results stay
       below about `1e200`, so the check would be dead code with no
       reachable test.
   *   **Nesting is already safe.** 200 characters allow at most 99 nested
       levels, which a recursive parser handles. This was checked under
       pytest.

   See `design_draft.md`, Alternatives E and F.
8. Arithmetic: floats, with the result rounded once by `round(x, 2)` (ties
   to even). The spec gives worked examples, including `1/8 → 0.12`,
   `3/8 → 0.38` and `5.35 / 2 → 2.67`. A result that would show as `-0.00`
   is shown as `0.00`, for example `(0-1)/300 → 0.00`.
9. Exception design: two specific exception types. Only the loop converts
   them. No catch-all.
10. File boundary: `src/calculator/__init__.py`, `__main__.py` (calls
    `main()`), one module for evaluation and formatting, one module for the
    loop; `tests/test_<module>.py` for each; root `pytest.ini`. Minimum
    Python 3.10, minimum pytest 7.0.
11. Pipeline: the spec file is `specs/calculator.md`. The build uses the
    session's required branch, `add-calculator`, not `feature/calculator`.
    The pytest hook's failure reports during the tester stage are accepted
    as expected noise. The tester stage creates the root `pytest.ini`.

**For `/egm-draft`:** turn every rule into a numbered acceptance criterion
(AC1, AC2, …) with an input → expected output table. Add Alternatives
Considered and Risks sections. Mark the spec `Status: Draft` until the author
approves it.
