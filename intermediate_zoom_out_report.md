# Stage 8: Intermediate Zoom Out

*   **Target:** `specs/calculator.md` (full file). It has not been edited
    since Stage 5, because this is an uninterrupted run.
*   **Reviewer:** `egm-zoom-out`, using the zoom-out standard, run directly.
*   **Context:** GoldfishContext plus the reports from Stages 5, 6 and 7.
*   **Purpose:** check which of the fixes proposed in Stages 6 and 7 are worth
    adding, and which would bloat the spec or turn it into build
    requirements.
*   **Date:** 2026-12-02

**Overall:** if every fix from Stages 6 and 7 were applied, the spec would
get longer and more prescriptive. That is the wrong direction for input that
agents act on. About half of the critic's Major findings are better met by
deleting text than by adding it. There is no blocker at the scope level.

## Verified by the main session

Running this in Python 3.13 confirmed M1:

*   `1e308 * 10`, `1e308 / 0.1` and `1e308 + 1e308` each give `inf` without
    raising an error.
*   `round(inf, 2)` gives `inf`, and formatting it with `:.2f` gives `"inf"`.
*   `inf - inf` gives `nan`.

So overflow can only cause wrong output. It can never crash the program.

## Major

**M1. Overflow is a wrong-output risk, not a crash risk. Every earlier stage
missed this.**

The following all treat overflow as a possible crash, which it isn't:

*   Goals, lines 89–92;
*   Alternative E;
*   critic finding C2;
*   the overflow test proposed in Stage 5;
*   the overflow row in the proposed risks table (C4).

**Verdict:** adopt a reduced version of C2.

*   Replace the false "factor of 10 per character" argument with one true
    sentence: "Float overflow would print `inf`, not crash; the known worst
    case within 200 characters is about `1e272`."
*   Reject the cancellation-line test. It only pins one hand-made example,
    which is a lower bound, not a proof.
*   Shorten Alternative E's Cons to match.

**M2. Pipeline success measures (C5, Stage 5 #1).**

If these go into the spec as requirements, the planner will turn them into
tasks and the reviewer will check them. `build-from-spec.md` already records
the number of test-loop rounds and any remaining reviewer notes in the PR
body.

**Verdict:** adopt a reduced version. Add at most one sentence to The
Problem saying the observations are recorded outside the build. Keep the
list of observations outside the spec.

**M3. A Risks & Mitigations table (C4).**

Each proposed row is a non-risk, a duplicate, or a test detail:

*   Overflow is not a crash risk (M1).
*   Recursion is better handled by a test (M4).
*   "The length limit is changed later" is already covered by one sentence.
*   Faked Ctrl-C and the subprocess timeout are test details, which Stage 5
    #2 already says are over-specified.
*   "The spec is still Draft" is a process step, not a design risk.

**Verdict:** reject.

**M4. The deep-nesting claim (C3, C11).**

The claim depends on how many stack frames the coder's parser uses for each
level of brackets, so only a test can confirm it.

**Verdict:** adopt a reduced version.

*   Add one row to the AC9 table: 99 `(`, then `1`, then 99 `)` (199
    characters) gives `1.00`.
*   Delete both "checked with a prototype" sentences.
*   Reject C11's "≈300 frames" wording. It predicts details of code nobody
    has written yet.

**M5. Rewriting every Alternatives reason (C1, C9).**

Rewriting all of A–I would make the longest section that agents don't need
to follow even longer.

**Verdict:** adopt a reduced version, by cutting rather than rewriting.

*   Keep A, B and G, which explain rules the code must follow.
*   Keep E and F as one line each, so the reviewer doesn't "add" an `inf`
    check or a depth limit.
*   Delete C, D, H and I.

C1 is downgraded from Blocker, because missing reasons don't stop the
pipeline.

**M6. Over-specification (Stage 5 #2) was dropped by the critic, and some
critic fixes make it worse.**

*   Lines 655–664 and 681–707 still prescribe parser and test details.
*   C11 and C15 would add more of the same.

**Verdict:** adopt Stage 5 #2 as written. Also delete the list of allowed
imports (Stage 6 #7), because CLAUDE.md already says standard library only.

**M7. Earlier stages gave conflicting fixes. Resolve them as follows.**

*   **The `try` around `print`:** drop the "Ctrl-C during evaluation"
    sentence, and narrow CUJ 3 to "Ctrl-C at the prompt". Ctrl-C during a
    sub-millisecond evaluation can't be tested. Reject widening the `try` to
    cover `print`.
*   **"About 20 lines":** remove that bullet from the review constraints.
    Don't turn CLAUDE.md's "aim for" guideline into a pass/fail check.

## Nit

**Adopt:**

*   **C6:** move the constraints out of the acceptance criteria, and cut
    them to the rules this feature adds.
*   **C7:** delete the transcript table.
*   **C8:** delete lines 50–58 rather than moving them.
*   **C10:** state the traceback contract as a list of exception types.
*   **C14, Stage 6 #6 and #11:** wording fixes only.
*   **Stage 6 #3:** add an AC6 row, `1 / ((0 - 1) * 0)`. It guards against
    Python's own `ZeroDivisionError` escaping if the coder checks the
    divisor by identity rather than by value.
*   **C13:** add a 300-spaces row to AC12.
*   **Stage 6 #1:** add a one-line pointer to Public interface.
*   **C17:** add the sentence "Acceptance Criteria are authoritative where
    sections differ".
*   **C16:** link CLAUDE.md, and drop the `concepts_brief.md` pointer.

**Reject:**

*   **C13:** the `\x0b` test.
*   **Stage 6 #1:** moving the Public interface section.
*   **C16:** renaming headings, evening out horizontal rules, and turning
    AC3–AC7 into tables.

**Still open:**

*   **`CalculatorError` (Stage 5 #5):** the critic dropped this. Remove the
    class, or say what it is for.
*   **C18:** whether to mark the spec `Approved` is the author's decision.

**Net effect:** applied this way, the spec gets shorter. It gains three
table rows and about three sentences, and loses:

*   the transcript table;
*   Alternatives C, D, H and I;
*   the four-piece sketch in The Problem;
*   the false overflow argument;
*   the prototype claims;
*   the prescribed internals.
