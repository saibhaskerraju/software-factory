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
| Spec | You, with the `egm` plugin | `specs/<feature>.md` |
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

## How to use it

1. **Write a spec** with the `egm` plugin and save it as `specs/<feature>.md`.
   Include numbered acceptance criteria (`AC1`, `AC2`, …).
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
