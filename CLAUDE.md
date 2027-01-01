# Project rules

This repo is the **factory**, a Claude Code plugin in `plugin/`. It builds apps
in other repositories; it never builds an app here. See `README.md` for the flow.

## Principles
- Code decides, agents recommend. Every decision that can be made by a program
  (stage order, whether a stage's output is acceptable, gate pass/fail, loop
  limits) lives in `plugin/factory/`, not in a prompt.
- `job.json` is written only by `plugin/factory/job.py` and `gate.py`/`finish.py`
  through it.
- The template repo `saibhaskerraju/fullstack` is the source of app standards.
  Agent prompts point at the app's `CLAUDE.md` files rather than restating them.
- `azure-mcp/` and the telemetry code always stay in every app.

## Language and dependencies
- Python 3.12+, standard library only at runtime: the plugin runs wherever
  Claude Code runs, with no install step.
- `pytest` is the one dev dependency. Lint with `ruff`, type-check with `ty`.

## Code style
- Small functions that do one thing (aim for under ~20 lines).
- Type hints on every function signature; short docstrings on public ones.
- Fail loudly with specific exceptions; `factoryctl` turns them into
  `{"error": ...}` with exit code 1. Messages say what to do next.
- No dead or commented-out code.

## Tests
- `tests/test_<module>.py`, run with `python3 -m pytest -q`; must be green.
- Job, gate and CLI tests drive real temporary git repos (see `tests/conftest.py`).

## Pull requests
Follow `.github/pull_request_template.md`. Then add a `## Tests` section: each check you ran
(`pytest`, `ruff`, `ty`, `claude plugin validate`) and its real result, and "not run" for the
rest. Never ask the user to fill it in.

## Changing agents and skills
- Agents live in `plugin/agents/`, skills in `plugin/skills/<name>/SKILL.md`.
- Run `claude plugin validate .` and `claude plugin validate plugin` after changing
  manifests, agents or skills.
- Raise `version` in `plugin/.claude-plugin/plugin.json` and `pyproject.toml` with every
  change under `plugin/`: `claude plugin update` skips a version it already has.
- A rule an agent breaks repeatedly belongs in the gate or the guard, not in a
  longer prompt.
