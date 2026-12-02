---
description: Build a feature from an approved spec - plan, test, code, review, then open a PR
argument-hint: <path to spec, e.g. specs/word-count.md>
---

Build the feature described in the spec at `$ARGUMENTS`, following `CLAUDE.md`.
Run each stage with the named subagent and wait for it to finish before the
next. Do not write the spec, and do not change it.

## 0. Preflight
- If `$ARGUMENTS` is empty or the file does not exist, stop and ask for a spec path.
- Read the spec. If it is not marked approved, stop and say so.
- Let `<feature>` be the spec filename without `.md`.
- Unless the session already requires a specific branch, create and switch to
  `feature/<feature>`.

## 1. Plan
Use the **planner** subagent with the spec path. It writes `plans/<feature>.md`.
If the plan has open questions that block the work, stop and show them to the user.

## 2. Tests
Use the **tester** subagent with the spec and plan paths. It writes failing
tests in `tests/`.

## 3. Code
Use the **coder** subagent with the spec and plan paths.

## 4. Test loop
Run `python3 -m pytest -q`.
- If anything fails, send the failure output back to the **coder** subagent
  and run pytest again.
- Repeat until green, at most 5 rounds. If still red after 5, stop and report
  the failing tests and what was tried.
- Tests must never be skipped, deleted or weakened to get green.

## 5. Review
Use the **reviewer** subagent with the spec and plan paths.

## 6. Fix
- If the reviewer lists issues, send the blocker and major ones to the
  **coder** subagent, then repeat step 4 (test loop).
- Run the **reviewer** once more. At most 2 review rounds; remaining minor
  issues go into the PR description.

## 7. Pull request
- Commit with a message like `feat(<feature>): <one-line summary>`.
- Push the branch.
- Open a PR against the default branch. Title: `feat: <feature>`. Body:
  - Spec: link to the spec; Plan: link to `plans/<feature>.md`
  - Summary of what was built
  - Acceptance criteria → tests table (from the plan)
  - Final pytest summary line
  - Any remaining reviewer notes

Finish by giving the user the PR link and the final pytest result.
