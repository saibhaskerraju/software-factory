# Stage 7: Critic Review

*   **Target:** `specs/calculator.md`, FeatureRange (lines 1–608)
*   **Reviewers** (single pass, run directly):
    *   `egm-design`, using the feature-spec standard
    *   `egm-structural`, using the feature-spec standard
    *   `egm-style`
*   **GoldfishContext:** `CLAUDE.md`, `.claude/commands/build-from-spec.md`,
    `.claude/agents/*.md`
*   **Date:** 2026-12-02

Where the reviewers overlap, their findings are merged below. The tags in
brackets show who raised each one. Main-session notes are marked
*Main-session note*.

## Blocker

**C1. Alternatives give who decided, not why** [design B1, structural B1,
style 14]

Lines 478–585 have three problems:

*   Most "Reason for Rejection" lines say only "Rejected by author".
*   E, F, G and every item in I give no technical reason in that line.
*   B cites "all seven brainstorm reviewers" with no link.

**Fix:** rewrite each Reason line as a concrete trade-off taken from its
Cons, for example "E: dead code under the 200-character cap; no test can
reach it". Drop the reviewer-count history.

*Main-session note:* "Rejected by author" is not itself banned. The standard
forbids attributing a rejection to a *maintainer* without a link, and the
`egm-draft` skill asks for the `Rejected by author: <reason>` form. The
problem is that the `<reason>` part is missing or only restates the
decision. The fix stands: keep the author attribution if you like, but every
line needs a technical reason.

## Major

**C2. The "results are always finite" argument is wrong** [design M1;
already raised in Stage 5]

*   The design critic found a second cancellation pattern,
    `1/(1.1-1-0.1)`, which gives about `1.2e16` in 13 characters.
*   Their estimate of the worst 200-character line is about `1e265`. The
    main session measured `8.06e271` for the Stage 5 pattern.
*   **Fix:** replace the argument and state the real failure mode, which is
    that the program prints `inf` rather than crashing.

**C3. Nothing tests the deep-nesting claim** [design M2; Stage 5 catalyst]

*   The "no traceback" claim depends on how many stack frames the coder's
    parser uses for each level of brackets.
*   **Fix:** add an acceptance criterion: 99 `(`, then `1`, then 99 `)`
    gives `1.00`.

**C4. There is no Risks & Mitigations section** [design M3, structural M1]

*   Risks are scattered through Goals and Non-Functional Requirements.
*   **Fix:** add a table with three columns: risk, how it fails, and the
    mitigation. Cover overflow, recursion, the length limit being changed
    later, faked Ctrl-C in tests, the subprocess timeout, and the pipeline
    stopping because the spec is still a Draft.

**C5. The spec's real goal has no success measure** [design M4; Stage 5
zoom-out]

*   The spec says it exists to test the pipeline, but nothing says what to
    observe or record during the run.

**C6. "Constraints checked in review" sits under Acceptance Criteria**
[structural M2]

*   Every acceptance criterion must map to a test, but these constraints
    have no IDs and no tests.
*   **Fix:** move them to their own top-level section, outside the
    acceptance criteria.

**C7. The transcript table conflicts with the acceptance criteria**
[structural M3, style 3 and 12; Stages 5 and 6]

*   The Ctrl-C row shows `> \n`, while AC15 says `\n`.
*   Rows 2 and 3 differ slightly from AC11 and AC12.
*   The claim that a text stream was used to check the table cannot be true
    for the Ctrl-C row.
*   Line 442 says "Each block below", but what follows is a table.
*   **Fix:** delete the table and point to the acceptance criteria instead.

**C8. The Problem section describes a design that disagrees with
Components** [structural M4]

*   Lines 50–58 describe "four pieces". Line 303 says "two code modules".
*   **Fix:** move the description into the Technical Plan and map each
    piece to its module.

**C9. Alternatives H and I break the layout of A–G** [structural M5]

*   In H, the list of options and the Pros/Cons list render as one list.
*   I is a catch-all with no Pros/Cons/Reason structure.

**C10. "No line of input can produce a traceback" is stated too strongly**
[style 1]

*   It conflicts with the intended behaviour that a real bug crashes with a
    traceback.
*   **Fix:** state the contract as "for any input line, `evaluate` raises
    only `InvalidInputError` or `DivisionByZeroError`". Drop the "200
    characters or fewer" condition at line 356.

**C11. The prototype check gives no numbers** [style 2]

*   **Fix:** state it as "99 levels ≈ 300 frames, under the default limit
    of 1000; verified on Python 3.13 under pytest". Say it once.

**C12. "About 20 lines" is a pass/fail check with no exact threshold**
[style 4; Stage 6]

*   **Fix:** state a number and how lines are counted, or keep CLAUDE.md's
    wording as a guideline rather than a check.

## Nit

**C13. Untested rules** [design N1, N2; Stage 6]

*   **Blank lines:** the "only spaces and tabs count as blank" rule needs
    tests. `\r` and `\x0b` should give invalid input, and 300 spaces should
    print nothing.
*   **The `try` block:** state whether `print` is inside it. Ctrl-C while
    printing could otherwise give a traceback.

**C14. Wrong range** [design N3]

*   Line 166 says AC10–AC16 are tested through `main()`, but AC16 is a
    subprocess test. The range should be AC10–AC15.

**C15. Already covered later in the spec** [design N4, N5]

*   The subprocess environment and the pytest 7.0 minimum are already
    specified in the Detailed Implementation Plan (lines 700–702 and 726).
*   *Main-session note:* add a pointer from AC16 to those lines rather than
    repeating them.

**C16. Structure and formatting** [structural N1–N6]

*   Future Improvements should be its own top-level section.
*   Horizontal rules are used unevenly.
*   Heading names differ from the standard's.
*   The punctuation style in the Non-Goals lists is mixed.
*   AC3–AC7 use inline lists where tables would read better.
*   `concepts_brief.md` and CLAUDE.md are mentioned without links.

**C17. Wording** [style 5–11, 13, 15–19]

*   Informal phrases: "come for free", "awkward to catch", "tricky",
    "real … real", and "none critical".
*   "Partly deliberate" should name which rules are deliberate.
*   "Approved" is used inside a Draft spec.
*   **Fix:** add one sentence saying "Acceptance Criteria are authoritative
    where sections differ".

**C18. `Status: Draft`** [all three reviewers]

*   The pipeline stops at preflight until this says `Approved`.
