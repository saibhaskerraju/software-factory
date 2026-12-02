# Stage 5: Initial Zoom Out Review

*   **Target:** `specs/calculator.md` (full file)
*   **Reviewers:** `egm-zoom-out` (zoom-out standard), `egm-inventive-catalyst`
    (REVIEW mode)
*   **GoldfishContext:** `CLAUDE.md`, `.claude/commands/build-from-spec.md`,
    `.claude/agents/{planner,tester,coder,reviewer}.md`
*   **Date:** 2026-12-02

Neither reviewer found a blocker. Both noted that the spec is still
`Status: Draft`. That is expected during review, but the pipeline will stop
at preflight until it says `Approved`.

## Verified by the main session

The inventive catalyst's main claim was re-run in Python 3.13. It holds:

| Input | Length | Result |
| --- | --- | --- |
| `1/(1-0.9-0.1)` | 13 chars | `-3.6e16` |
| `9999999` + `/(1-0.9-0.1)` × 16 | 199 chars | `8.06e271` |
| `9999999` + `/(1-0.9-0.1)` × 18 | 223 chars | `1.05e305` |

The spec's argument ("each character can grow the result by at most a factor
of 10, so results stay below about `1e200`") is false. Float cancellation
grows the result faster. That argument was written by the main session
during drafting, and it is wrong.

The conclusion probably still holds at 200 characters: the worst known case
is about `1e272`, below the float limit of `1.8e308`. But the safety margin
is much smaller than the spec says. A line of about 225 characters would
overflow. And nobody has shown that a denser pattern doesn't exist.

## Zoom-Out (`egm-zoom-out`)

The scope check passed. There is no existing `src/` or `tests/` code, so
nothing is being rebuilt. The two-module design and the rejections of `eval`,
`ast` and shunting-yard are sound.

### Major

1.  **The spec's real goal has no success test** (The Problem, lines 26–37;
    Verification Plan, lines 716–726).
    *   The stated purpose is to find where the pipeline breaks, but every
        verification step checks the calculator. A green pytest run would
        "pass" without anyone learning what the spec is for.
    *   **Fix:** define pipeline observations, and record them outside the
        spec (in the PR body or a run note), so agents don't treat them as
        build requirements:
        *   planner open questions raised (expected: 0);
        *   test-loop rounds used (out of 5);
        *   reviewer findings that flag deliberate behaviour as a bug;
        *   any human intervention.
2.  **Over-specifying defeats the experiment** (Detailed Implementation Plan,
    lines 609–714; How tests drive the loop, lines 454–468).
    *   Lines 611–613 say the parser internals are left to the planner. Lines
        655–664 then prescribe them anyway: recursive descent, `[0-9]` instead
        of `\d`, `float()` after matching, and the allowed imports.
    *   Lines 681–707 also script the test mechanics: `monkeypatch` on
        `sys.stdin`, `capsys` and `timeout=10`.
    *   The acceptance criteria already enforce each of these that matters.
        As written, the run measures whether agents copy instructions, not
        whether they can plan and test.
    *   **Fix:** keep the acceptance criteria, the public interface, the file
        list and the grammar. Delete the private-helper and test-mechanics
        bullets, except the requirement that the loop reads with `input()`.
        If you keep them on purpose, say in The Problem that this run only
        tests whether agents follow instructions.
3.  **Two different "Ctrl-C" outputs** (line 452 against AC15, lines
    274–277).
    *   The transcript table says `> \n`; AC15 says `\n`. Both are right for
        their own setup, but the explanation is 180 lines away.
    *   The transcript table also repeats AC10–AC14, which gives two sources
        of truth.
    *   **Fix:** delete the Output transcripts table, or drop or annotate its
        Ctrl-C row.
4.  **The same rules are stated four or five times.**
    *   Exact `quit` appears at lines 17, 82, 114, 265, 380 and 575.
    *   `-0.00` → `0.00` appears at lines 74, 226, 329 and 357.
    *   The 200-character limit appears in about eight places.
    *   "Constraints checked in review" restates CLAUDE.md.
    *   Each copy is a place a future edit can contradict.
    *   **Fix:** make the acceptance criteria and the Public interface the
        only binding source. Cut Goals to one-line pointers such as "see AC8".
        In Constraints, keep only the rules new to this feature: no
        `eval`/`exec`/`compile`/`ast`, and exactly four caught exception
        types.

### Nit

5.  **`CalculatorError` is an unused base class** (line 347). Nothing catches
    or tests it, and it invites an `except CalculatorError` that the review
    constraint would flag. **Fix:** remove it, or state where it is used.
6.  **The Alternatives section is long for a pipeline input** (lines
    470–585). **Fix:** keep A, B and G, which explain constraints the code
    must respect. Move the rest to `concepts_brief.md` or `design_draft.md`.
7.  **The pointer to `concepts_brief.md`** (line 129) names a file outside
    the CLAUDE.md layout that no agent reads. **Fix:** write "None." with no
    pointer.
8.  **`Status: Draft`** (line 4) must become `Approved` before the run.
9.  **The Ctrl-C-during-evaluation sentence** (lines 428–430) reads as a
    requirement with no acceptance criterion behind it. **Fix:** drop it, or
    mark it as reasoning only.

## Inventive Catalyst (`egm-inventive-catalyst`)

### Major

1.  **The length-limit safety argument is wrong, and keeping it safe depends
    on someone remembering to re-check it** (Goals, lines 86–99;
    Alternatives E and F, lines 527–544).
    *   **The false choice:** the spec frames it as either dead-code guards,
        or a written argument plus a manual "re-check if the limit changes"
        promise.
    *   **Why the argument fails:** float cancellation breaks the "factor of
        10 per character" rule; see the table above. The real margin is about
        36 orders of magnitude, not about 108.
    *   **Depth:** the depth claim is sound, but only prose enforces it.
    *   **Fix:** put the worst cases in tests, not runtime checks. Add an
        AC17, "worst-case inputs within `MAX_LINE_LENGTH`", with tests built
        from the constant:
        *   the deepest nesting that fits evaluates to `1.00`;
        *   the 199-character cancellation line gives a finite result, and
            `format_result` returns digits.

        This is valid behaviour, so it isn't dead code. If anyone raises the
        limit, the tests fail on their own. Also correct the growth argument
        in Goals: cite the cancellation example and state the real bound of
        about `1e272`.
    *   **Costs:**
        *   The test is only as strong as the hand-built worst case. A denser
            pattern could exist, so the example is a lower bound, not a
            proof.
        *   It adds two tests.
        *   The spec gets slightly longer.

### Nit

2.  **Alternative D's reasons don't stand up** (lines 512–525).
    *   The 4300-digit con can't happen within 200 characters.
    *   "It reverses the author's decision" restates the choice rather than
        giving a reason.
    *   Formatting is one `quantize` call.
    *   The real reason is in The Problem: float quirks are deliberate test
        material.
    *   **Fix:** remove the 4300-digit con, and lead with the scope reason.

### Checked, no false compromise

Both reviewers looked at these and found no false compromise; each is a
deliberate product choice or an already-resolved trade-off:

*   two error lines;
*   exit code 0 on Ctrl-C;
*   exact `quit`;
*   the calculator's own `DivisionByZeroError`;
*   parse before compute;
*   recursive descent over shunting-yard;
*   the one-way dependency between `cli.py` and `evaluator.py`.
