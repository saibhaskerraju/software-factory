# Project rules

This repo is a software factory. Features are built by a fixed pipeline of
subagents (see `.claude/commands/build-from-spec.md`). These rules apply to
every agent and every change.

## Spec first
- Every feature starts from an **approved** spec in `specs/`. No spec, no code.
- A spec is approved only if it says so explicitly (e.g. `Status: Approved`).
  If it is a draft, stop and ask.
- Specs are written separately with the Elephant-Goldfish Model (egm plugin).
  Agents never write or rewrite specs. If a spec is ambiguous or wrong,
  report it — do not guess.
- Build exactly what the spec asks for. Nothing more.

## Language and dependencies
- Python 3 only.
- Standard library only. No third-party runtime dependencies.
- `pytest` is the one allowed dev dependency, for tests only.

## Code style
- Small functions that do one thing (aim for under ~20 lines).
- Type hints on every function signature and public attribute.
- Docstrings on public modules, classes and functions; keep them short.
- Clear names over comments. No dead code, no commented-out code.
- Fail loudly: raise specific exceptions, never swallow errors silently.

## Tests
- Tests use `pytest` and live in `tests/`, named `test_<module>.py`.
- Every acceptance criterion in the spec has at least one test.
- Tests are written before the implementation.
- Run with `python3 -m pytest -q`. The suite must be green before review.

## Layout
- `specs/` – approved specs (input, read-only for agents)
- `plans/` – implementation plans, one per feature: `plans/<feature>.md`
- `src/<package>/` – application code
- `tests/` – pytest tests

## Git
- One feature per branch and per pull request.
- The PR description links the spec and the plan.
