# Consolidated Review Report: `specs/calculator.md`

*   **Mode:** consolidated report. All five stages ran in order without
    pausing. The spec was not edited between stages.
*   **Date:** 2026-12-02
*   **Context given to reviewers:** `CLAUDE.md`,
    `.claude/commands/build-from-spec.md` and `.claude/agents/*.md`. Stage 9
    also got `.claude/hooks/run-pytest.sh`, `.claude/settings.json` and
    `.gitignore`. `concepts_brief.md` was left out, as you asked.

**Stage reports:**

| Stage | Report | Reviewers |
| --- | --- | --- |
| 5 | [zoom_out_report.md](zoom_out_report.md) | zoom-out, inventive catalyst |
| 6 | [comprehension_report.md](comprehension_report.md) | comprehension |
| 7 | [critic_report.md](critic_report.md) | design, structural, style |
| 8 | [intermediate_zoom_out_report.md](intermediate_zoom_out_report.md) | zoom-out (scope check of the proposed fixes) |
| 9 | [implementation_readiness_report.md](implementation_readiness_report.md) | implementation readiness, codebase details, style |

**Failed reviewers:** none. All 11 reviewers ran.

## Summary

The design itself held up well:

*   no reviewer challenged the two-module split, the public interface, the
    parse-then-compute order, the error types or the acceptance-criteria
    values;
*   the codebase-details reviewer confirmed every factual claim about pytest,
    `input()`, `-m` and `.gitignore`.

The problems are in how the document is written, not in the design:

*   **One claim is false.** The argument that results can never be `inf`
    doesn't hold.
*   **Some rules have no test.** The whitespace rules and the deep-nesting
    limit could be broken without any test failing.
*   **The pipeline will trip.** Missing phases, unclear ownership of
    `pytest.ini`, and the pytest hook will cause friction.
*   **The text repeats itself.** The same rules are stated in up to six
    places.

Stage 8 showed that applying every proposed fix would make the spec longer
and more prescriptive. The plan below follows Stage 8: where possible, a
finding is fixed by **cutting** text. Applied this way, the spec ends up
shorter than it is now.

One finding corrects the main session's own work. The "each character grows
the result by at most a factor of 10" argument was written during drafting,
and it is false. Re-run here, it gives `8.06e271` from 199 characters.

## Action items

### 🔴 Blocker

| ID | Action | Owner |
| --- | --- | --- |
| A1 | Change `Status: Draft` to `Status: Approved`, but only after the 🟡 items are resolved. The pipeline stops at preflight until you do. | Author (agents must not do this) |

### 🟡 Major

**A2. Replace the false overflow argument** (Goals, lines 86–99; Alternative E)

*   Float overflow can't crash the program. It produces `inf`, which would
    then be printed as `inf`.
*   The known worst case within 200 characters is about `1e272`, below the
    float limit of `1.8e308`.
*   Say this in one sentence.
*   Delete the "factor of 10" argument and the prototype claims.
*   Don't add an overflow test. Any hand-built case is a lower bound, not a
    proof.

**A3. Add a deep-nesting row to AC9**

*   99 `(`, then `1`, then 99 `)` (199 characters) gives `1.00`.
*   This tests the real recursion limit, which depends on how the coder
    writes the parser.

**A4. Pin down whitespace**

*   Only `' '` and `'\t'` count as whitespace. The blank check is
    `line.strip(" \t") == ""`. Don't use `\s` or `isspace`.
*   Add these acceptance-criteria rows:
    *   `1+1\r` → invalid input;
    *   a lone `\r` → invalid input;
    *   `1 +1` (non-breaking space) → invalid input;
    *   300 spaces → prints nothing.

**A5. Make the build order workable**

*   The coder's first task creates all four `src/calculator/` files with
    stub bodies, so tests fail on assertions rather than on imports.
*   Add one sentence saying the pytest hook will report failures until the
    coder stage is finished.

**A6. Fix how `pytest.ini` is described**

*   **Reason:** once `src/calculator/` exists, tests import it with no extra
    setup. That is why the file exists. It does not prevent "module not
    found" errors during the tester stage.
*   **Ownership:** the planner lists it as a task for the tester stage, and
    the coder must not change it.

**A7. Give AC13 and AC16 exact data**

*   **AC13:** for each variant, the input is `f"{variant}\n1+1\nquit\n"`.
    The expected output is `> Error: invalid input\n> 2.00\n> `, and
    `main()` returns 0.
*   **AC16:** find the source folder with
    `Path(__file__).resolve().parents[1] / "src"`.

**A8. Delete the Output transcripts table**

*   It repeats AC10–AC14 with small differences.
*   Its Ctrl-C row disagrees with AC15.

**A9. Cut over-specification**

*   Delete the private-helper bullets (lines 655–664): the parser style, the
    regex detail and the allowed-imports list.
*   Delete the test-mechanics bullets, except the requirement that the loop
    reads with `input()`.
*   The exact data from A4 and A7 goes into the acceptance criteria instead.
    Those are behaviour, so they belong there.

**A10. Shorten Alternatives Considered**

*   **Keep A, B and G.** Give each a technical reason, not just "rejected by
    author".
*   **Shrink E and F** to one line each.
*   **Delete C, D, H and I.** They are already recorded in the brief and the
    draft.

**A11. Move "Constraints checked in review" out of the acceptance criteria**

*   Put it under its own top-level heading.
*   Keep only the rules this feature adds:
    *   no `eval`, `exec`, `compile` or `ast`;
    *   catch exactly these four exception types.
*   Drop the bullets that repeat CLAUDE.md, including "about 20 lines".

**A12. Reword the traceback contract**

*   New wording: "For any input line, `evaluate` raises only
    `InvalidInputError` or `DivisionByZeroError`."
*   Drop the "200 characters or fewer" condition and the absolute "no
    traceback ever" heading.

**A13. Stop repeating rules**

*   Add one sentence: "Acceptance Criteria are authoritative where sections
    differ."
*   Shorten Goals to one-line pointers to the criteria.
*   Delete lines 50–58 from The Problem. They describe the solution and
    disagree with Components.

**A14. Record pipeline observations, but not in the spec**

*   Add one sentence to The Problem: "Pipeline observations are recorded in
    the PR body and are not build requirements."
*   Keep the actual list of observations outside the spec.

**A15. Fix "No other files change"**

*   It contradicts the planner writing `plans/calculator.md`.
*   New wording: "The planner also writes `plans/calculator.md`. No other
    files are created or changed."

### 🟢 Nit

| ID | Action |
| --- | --- |
| A16 | Remove `CalculatorError`, or say what uses it. Nothing catches or tests it. |
| A17 | Drop the "Ctrl-C during evaluation" sentence, and narrow CUJ 3 to "Ctrl-C at the prompt". |
| A18 | Add an AC6 row: `1 / ((0 - 1) * 0)` gives division by zero, because the divisor is `-0.0`. |
| A19 | Add a one-line pointer from the acceptance criteria to Public interface. |
| A20 | Wording: AC10–AC15 (not AC16) go through `main()`; write "`main()` returns 0" instead of "exit code 0"; make line 435 match lines 642–644. |
| A21 | Remove the `concepts_brief.md` pointer, link CLAUDE.md, and drop the "*Drafted with EGM*" footer. |
| A22 | Say who runs the manual check (you, before merging), or drop it. Note that the expected values hold from Python 3.10 to 3.13. |
| A23 | Wording: replace "come for free", "awkward to catch", "tricky", "fixes", "shapes" and "computes the tree". Make "Approved" inside a Draft read "accepted". |

### Rejected proposals

These were proposed by earlier stages and turned down at Stage 8:

*   **A Risks & Mitigations table.** Every proposed row was either not a
    real risk, a duplicate, or a test detail.
*   **Renaming headings and evening out horizontal rules.** This is churn
    that adds nothing.
*   **"≈300 frames" wording.** It predicts how code nobody has written yet
    will behave.
*   **A `\x0b` test row.** It tests the same rule as the `\r` row.
*   **An overflow test using a cancellation line.** It only proves one
    example, not the general case.
*   **Fixing the parse tree's shape in the spec.** It is private, and the
    grammar already constrains it.
*   **An exact line limit for functions.** CLAUDE.md says "aim for", so a
    pass/fail check would be stricter than the house rule.

## Conflicts between stages, and how they were resolved

| Topic | Positions | Resolution |
| --- | --- | --- |
| Exact test data vs. over-specification | Stage 9 asks for more exact test data; Stages 5 and 8 ask for fewer prescribed test details. | Put exact *inputs and outputs* in the acceptance criteria (A4, A7). Remove *how-to-test* details from the plan (A9). |
| The `try` around `print` | Stages 6 and 7 say widen the `try`; Stages 5 and 8 say drop the sentence. | Drop it, and narrow CUJ 3 (A17). |
| Imports list | Stages 6 and 9 say make it explicit; Stage 8 says delete it. | Delete it (A9). CLAUDE.md already requires the standard library only, and the review constraint covers `eval` and `ast`. |
| "Rejected by author" | Stage 7 calls it a Blocker. | The standard only forbids unlinked rejections attributed to a *maintainer*, and `egm-draft` asks for the "author" form. The real gap is missing technical reasons, so it is a Major (A10). |
| Overflow | Stages 5 and 7 treat it as a crash to guard against. | Overflow can't crash; it prints `inf`. Checked here. State it, don't test it (A2). |

## Traceability matrix

Each raw finding maps to one action. "Rejected" means Stage 8 turned the
finding down.

| Raw finding | Action |
| --- | --- |
| S5-Z1, S7-C5, S8-M2 | A14 |
| S5-Z2, S8-M6, S6-#7, S9-ST-M3, S9-IR-N6, S9-CD-N5 | A9 |
| S5-Z3, S6-#10, S7-C7, S9-ST (row 5) | A8 |
| S5-Z4, S7-C17, S8 nits | A13 |
| S5-Z5 | A16 |
| S5-Z6, S7-C1, S7-C9, S8-M5, S5-IC2 | A10 |
| S5-Z7, S6-#2, S7-C16 (links) | A21 |
| S5-Z8, S7-C18, S9-IR-B, S9-CD-B | A1 |
| S5-Z9, S6-#9, S7-C13 (`try`), S8-M7 | A17 |
| S5-IC1, S6-#12, S7-C2, S8-M1 | A2 |
| S5-IC1 (depth), S7-C3, S7-C11, S8-M4 | A3 |
| S6-#1 | A19 |
| S6-#3 | A18 |
| S6-#4, S7-C13 (blank lines), S9-IR-M3, S9-CD-M2 | A4 |
| S6-#5, S7-C12, S9-IR-N8 | A11 (bullet dropped) |
| S6-#6, S7-C10 | A12 |
| S6-#8, S7-C8 | A13 |
| S6-#11, S7-C14, S9-CD-N3 | A20 |
| S6-#13, S9-ST-N17 | A21 |
| S7-C4, S8-M3 | Rejected |
| S7-C6, S8 nits | A11 |
| S7-C15, S9-CD-N4, S9-IR-M4 | A7 |
| S9-IR-M2, S9-CD-N6, S9-CD-N7 | A5 |
| S9-CD-M1, S9-ST-M1, S9-IR-N5 | A6 |
| S9-ST-M2 | A15 |
| S9-ST-M4 | A7 |
| S9-IR-N7 | Rejected |
| S9-IR-N9, S9-IR-N10 | A22 |
| S9-ST-N5–N16, S7 wording | A23 |
