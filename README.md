# software-factory

A Claude Code plugin that turns an **approved spec** into a **reviewed pull
request** for a Next.js / FastAPI / Postgres app. Every app starts from the
[`saibhaskerraju/fullstack`](https://github.com/saibhaskerraju/fullstack)
template, so agents extend known code and standards instead of inventing them.

The rule that holds it together: **code decides, agents recommend.** A small
standard-library Python program, `factoryctl`, owns the job state, checks every
stage's output, runs the gate and decides what comes next. Agents do the
creative work and never move the job on themselves.

## Flow

```
 EGM spec ─► approve ─► /factory:new ─► /factory:run ──────────────────────────────► PR ─► you merge
 (egm)       (you)      app repo from   plan ─► tests ─► build:db ─► build:api ─► build:web
                        the template                                        │
                                        ┌──────────── fix ◄── fail ── gate ◄┘
                                        └──────────────────────────► gate ─► review ─► finish
                                                                    ▲          │
                                                                    └── fix ◄──┘ fail
```

| Stage | Who | Checked by `factoryctl` before the job moves on |
|-------|-----|-------------------------------------------------|
| plan | `planner` | `docs/plans/<id>.md` exists, maps every AC, has `## Tasks` |
| tests | `test-writer` | only test files changed; every AC named by a test |
| build:db / api / web | `builder`, once per layer | no test changed since the test stage |
| gate | `factoryctl gate` (no agent) | the app's checks (`task verify`) pass; the diff scan finds no shortcuts |
| review | `code-reviewer`, `security-reviewer` (db/api), `ui-reviewer` (web), in parallel | each writes findings ending in `Verdict: pass/fail/fail-tests` |
| fix / fix-tests | `builder` / `test-writer` | as above, then back through the gate |
| finish | `factoryctl finish` | records the spec in `factory.json`, writes the PR body |
| retro | `retro`, only if the job needed fixes or a person | records lessons fed into later briefs |

The orchestrator (`/factory:run`) only relays: it asks `factoryctl next`,
delegates to the named agent with the prompt it is given, and reports.

### What stops bad work

- **Approval is a fingerprint.** Only `status: approved` specs start, and the
  spec's hash is stored. Editing it mid-job blocks the job until
  `factoryctl reapprove`.
- **Layers are explicit.** The spec's `layers: [db, api, web]` must be a subset
  of the app's `factory.json` layers. Stages and reviewers follow from them.
- **Tests come first and stay put.** The test-writer may only change tests; the
  builder may never change them. Enforced three times: a PreToolUse hook, the
  stage check and the gate.
- **The gate scan** blocks added `noqa`, `type: ignore`, `eslint-disable`,
  `@ts-ignore`, `nosec`, `except: pass`, skipped/focused tests, deleted tests,
  and any change to locked paths (`azure-mcp/`, telemetry, `docs/specs/`,
  `factory.json`, `.env.local`). Changes to CI, compose, Dockerfiles, Taskfile
  and `CLAUDE.md` pass but are flagged for reviewers and listed in the PR.
- **Loops end.** The same gate failure twice in a row, too many gate failures
  (default 5) or too many review rounds (default 3) hand the job to a person.
- **You merge.** The factory opens the PR; it never merges.

## Install

Requires Claude Code, Python 3.12+ (or [uv](https://docs.astral.sh/uv/), which
fetches it), git, the GitHub CLI (`gh`), Docker and [Task](https://taskfile.dev)
for the app's checks. On Windows, Claude Code runs the factory's commands in Git
Bash, which comes with Git for Windows; work from PowerShell as usual.

```bash
claude plugin marketplace add saibhaskerraju/software-factory
```

```bash
claude plugin install factory@software-factory
```

Plugin commands are namespaced: `/factory:spec`, `/factory:new`, `/factory:run`,
`/factory:status`, `/factory:resume`. Install the `egm` plugin as well.

## Use

Run steps 1–4 in one Claude Code session: in this repo for a new app, or in the
app's repo for a new feature of an existing app.

1. **Shape the idea with EGM**: `/egm:egm-brainstorm <your idea>` (questions and
   challenges, writes `concepts_brief.md`), then `/egm:egm-draft` (the design doc,
   section by section), then `/egm:egm-review <design doc>` and
   `/egm:egm-resolve` until no blocking findings are left.
2. **Turn it into a factory spec**: `/factory:spec <design doc>`. It asks only for
   what the design does not state (app name, layers), writes the spec in the
   factory's format with numbered criteria AC1..ACn, files it as a draft in
   `inbox/<app>/<id>/spec.md` (new app) or `docs/specs/<id>/spec.md` (existing
   app), and moves the EGM files into an `egm/` folder beside it. Optionally run
   `/egm:egm-review` and `/egm:egm-resolve` once more on the spec itself.
3. **Approve it yourself**: read it, make sure "Open questions" is empty, set
   `status: approved` and commit. Claude is blocked from writing that line, and
   the factory refuses specs that are not approved or still have open questions.
4. **New app only**: in a session in this repo, run
   `/factory:new inbox/<app>/<id>/spec.md`. It creates a private repo from the
   template, keeps only the spec's layers, commits the spec to
   `docs/specs/<id>/` and pushes.
5. **Build**: in a Claude Code session in the app repo, run
   `/factory:run docs/specs/<id>/spec.md`. Watch, or leave it.
6. **When it stops for you**, it says why and where to look. Answer with
   `/factory:resume <id> <answer>`, then `/factory:run <id>`.
7. **Review and merge the PR.** Check everything under "Needs a person before merge".

Job state lives in the app repo under `.factory/jobs/<id>/` (git-ignored
locally): `job.json`, the briefs each agent read, gate reports with full logs,
and review files. Plans (`docs/plans/`) and lessons
(`docs/factory/lessons.json`) are committed with the work.

### Per-app settings

Optional, in the app's `factory.json`:

```json
"factory": {
  "checks": ["task verify"],
  "max_gate_failures": 5,
  "max_review_rounds": 3
}
```

## Layout

| Path | Purpose |
|------|---------|
| `.claude-plugin/marketplace.json` | Marketplace listing this repo's plugin |
| `plugin/.claude-plugin/plugin.json` | The `factory` plugin |
| `plugin/factory/` | `factoryctl` package: `spec`, `spec_store` (files spec drafts), `job` (state machine), `gate`, `slop` (diff scan), `paths`, `routing`, `finish`, `new`, `lessons`, `guard`, `cli` |
| `plugin/factoryctl.py`, `plugin/guard.py` | Entry points for the skills and the hook |
| `plugin/py.sh` | Finds Python 3.12+ on any OS (`python3`, `python`, `py`, or uv) and runs an entry point |
| `plugin/agents/` | planner, test-writer, builder, code/security/ui reviewers, retro |
| `plugin/skills/` | `spec`, `new`, `run`, `status`, `resume` |
| `plugin/hooks/hooks.json` | PreToolUse guard on Read/Edit/Write |
| `plugin/templates/spec.md` | The spec template |
| `inbox/` | Approved specs for apps that do not exist yet |
| `tests/` | pytest suite for the factory itself |

## Develop the factory

```bash
python3 -m pytest -q
```

`factoryctl` can be run by hand from an app repo:

```bash
sh /path/to/software-factory/plugin/py.sh /path/to/software-factory/plugin/factoryctl.py status
```
