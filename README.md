# software-factory

An experiment in running a **software factory** with Claude Code cloud sessions.
You write and approve a spec, and a fixed pipeline of Claude Code subagents
plans, tests, codes, reviews and opens a pull request.

Specs are written with Google's **Elephant-Goldfish Model (EGM)**, through the
`egm` Claude Code plugin. The "elephant" holds the full context and drafts the
spec. Fresh-context "goldfish" reviewers read it cold and flag gaps, ambiguity
and scope creep. This repo covers what happens *after* a spec is approved; it
has no spec-writing command of its own.

No application is built yet. This repo is the factory, not a product.

## Pipeline

```
EGM spec ─► approve ─► plan ─► test ─► code ─► pytest loop ─► review ─► fix ─► PR
 (egm)      (human)  planner  tester  coder     (until green)  reviewer  coder
```

| Stage | Who | Output |
|-------|-----|--------|
| Spec | You, with the `egm` plugin (brainstorm → draft → review → resolve) | `specs/<feature>.md` |
| Approve | You | `Status: Approved` in the spec |
| Plan | `planner` agent | `plans/<feature>.md`: tasks + criterion → test map |
| Test | `tester` agent | failing pytest tests in `tests/` |
| Code | `coder` agent | implementation in `src/`, nothing beyond the spec |
| Test loop | `/build-from-spec` | `pytest` re-run until green (max 5 rounds) |
| Review | `reviewer` agent | issues list against the spec and `CLAUDE.md` |
| Fix | `coder` agent | blocker/major issues fixed, suite still green |
| PR | `/build-from-spec` | pull request linking the spec and plan |

## What's in the repo

| Path | Purpose |
|------|---------|
| `CLAUDE.md` | Project rules: Python 3, standard library only, pytest, small typed functions, spec first |
| `.claude/agents/planner.md` | Turns an approved spec into `plans/<feature>.md` |
| `.claude/agents/tester.md` | Writes pytest tests from the spec's acceptance criteria |
| `.claude/agents/coder.md` | Implements the plan, nothing beyond the spec |
| `.claude/agents/reviewer.md` | Reviews the diff against the spec and `CLAUDE.md` (read-only) |
| `.claude/commands/build-from-spec.md` | The `/build-from-spec` pipeline command |
| `.claude/settings.json` | `PostToolUse` hook: runs pytest after every Edit/Write |
| `.claude/hooks/run-pytest.sh` | The hook script: quiet, exits 0 when no tests exist |
| `specs/` | Approved specs (input) |
| `plans/` | Generated plans |

## Writing a spec with EGM

Run these in one Claude Code session with the `egm` plugin installed. In Claude
Code every EGM command takes the `/egm:` prefix. That session is the
"elephant": it keeps the context from one step to the next.

| # | Command | What it does | Why |
|---|---------|--------------|-----|
| 1 | `/egm:egm-brainstorm <idea>` | Asks you clarifying questions, has fresh goldfish reviewers challenge the idea, and writes `concepts_brief.md`. | Settles the problem, scope and trade-offs before any spec text exists, while changing direction is still cheap. |
| 2 | `/egm:egm-draft` | Turns the brief into a design doc section by section, pausing for your feedback after each one. | You shape every section yourself, so the spec says what you mean. Save the result as `specs/<feature>.md`, not EGM's default `docs/designs/`. |
| 3 | `/egm:egm-review specs/<feature>.md` | Fresh-context reviewers check the spec in five stages: zoom out, comprehension, design critique, a second zoom out, and implementation readiness. | The goldfish see only the spec, as the factory's agents will. Anything they can't understand or build from, `planner` and `coder` can't either. |
| 4 | `/egm:egm-resolve` | Walks you through the review findings, applies the fixes you accept, and argues back where the design is already right. | Expect a lot of review feedback: you decide what to change and what to ignore. Repeat steps 3–4 until no blocking findings are left. |

Then make sure the spec is ready for the factory:

- It has **numbered acceptance criteria** (`AC1`, `AC2`, …). `planner` maps
  each one to a test, and `tester` writes tests only for what they say.
- It respects `CLAUDE.md`: Python 3, standard library only.
- You have read it yourself and added **`Status: Approved`** near the top.
  The EGM steps never set this line: approval is a human decision, and the
  factory refuses any spec without it.

Two other EGM commands are useful here:

- `/egm:egm-lite`: a faster flow for small changes, such as revising an
  existing spec or a bug fix, instead of steps 1–4.
- `/egm:egm-drift-report specs/`: run now and then after features merge. It
  reports where the code and the specs have drifted apart, and you decide
  which one to fix.

## How to use it

1. **Write a spec** with EGM, as described in
   [Writing a spec with EGM](#writing-a-spec-with-egm), and save it as
   `specs/<feature>.md`.
2. **Approve it.** Review the spec yourself and add `Status: Approved` near
   the top. The pipeline refuses unapproved specs.
3. **Commit and push** the spec.
4. **Start a Claude Code cloud session** on this repo (claude.ai/code) and run:
   ```
   /build-from-spec specs/<feature>.md
   ```
5. **Review the PR** it opens. It links the spec and plan, maps each acceptance
   criterion to its tests, and lists any remaining reviewer notes.

You can also run a single stage by asking for that agent directly, for example
"use the reviewer agent on specs/word-count.md".

## Pytest hook

After every `Edit` or `Write`, `.claude/hooks/run-pytest.sh` runs
`python3 -m pytest -q`:

- no test files yet, or pytest not installed → exits 0 silently
- all tests pass (or none collected) → exits 0 silently
- failures → prints the last 30 lines to stderr and exits 2, so Claude sees
  the failure straight away

## Requirements

- Python 3
- `pytest` (`pip install pytest`), the only dependency, used for tests
- Claude Code, with the `egm` plugin for writing specs
