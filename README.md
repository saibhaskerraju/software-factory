# software-factory

A Claude Code plugin that turns an **approved spec** into a **reviewed pull
request** for a Next.js / FastAPI / Postgres app. Every app starts from the
[`saibhaskerraju/fullstack`](https://github.com/saibhaskerraju/fullstack)
template, so agents extend known code and standards instead of inventing them.

The rule that holds it together: **code decides, agents recommend.** A small
standard-library Python program, `factoryctl`, owns the job state, checks every
stage's output, runs the gate and decides what comes next. Agents do the
creative work and never move the job on themselves.

![The factory floor: an approved spec enters at the dock and moves along a belt through 1 plan (planner, opus), 2 tests (test-writer, sonnet) and 3 to 5 build:db, build:api and build:web (builder, sonnet), then turns and passes 6 the gate (factoryctl, no model), 7 review (three reviewers: code and UI on sonnet, security on opus) and 8 finish (factoryctl) to a waiting truck, the pull request. A failed gate or review sends the job to the fix bay (fix-tests and fix) and back through the gate. The guard hook checks every tool call, locked paths such as azure-mcp and docs/specs never change, retro records lessons after a job that needed fixes or a person, and you approve the spec, answer blocks and merge the pull request.](docs/diagrams/factory-floor.svg)

## Flow

The picture shows every command you type, in order, and what the job does after
step 7. The steps are explained under [Use](#use).

![From idea to pull request. Before the job, in a Claude Code session: 1, /egm:egm-brainstorm <idea> writes concepts_brief.md; 2, /egm:egm-draft writes the design doc; 3, /egm:egm-review <doc> and /egm:egm-resolve until no blocking findings are left; 4, /factory:spec <design doc> writes spec.md with status: draft; 5, you set status: approved and commit (Claude can't write that line); 6, for a new app only, /factory:new inbox/<app>/<id>/spec.md creates the repo with docs/specs/<id>/. 7, /factory:run docs/specs/<id>/spec.md, in the app repo, starts the job at plan, then tests, build:db, build:api, build:web, gate, review and finish, which runs git push and gh pr create to open the pull request; 8, you review and merge it. After fixes or a person, finish also runs retro. When a check or scan fails at the gate, or a reviewer fails, the job goes to fix (first to fix-tests if a test is at fault) and back through the gate. The job stops for you when an agent replies BLOCKED or its work is refused twice, when the gate fails the same way twice or 5 times, when reviews still fail after 3 rounds, or when the spec changes after approval; answer with /factory:resume <id> <answer>, then /factory:run <id>. /factory:status lists the jobs at any time.](docs/diagrams/job-flow.svg)

| Stage | Who | Checked by `factoryctl` before the job moves on |
|-------|-----|-------------------------------------------------|
| plan | `planner` | `docs/plans/<id>.md` exists, maps every AC, has `## Tasks` |
| tests | `test-writer` | only test files changed; every AC named by a test this job added |
| build:db / api / web | `builder`, once per layer | no test changed since the test stage; no file of another layer changed |
| gate | `factoryctl gate` (no agent) | the app's checks (`task verify`) pass; the diff scan finds no shortcuts |
| review | `code-reviewer`, `security-reviewer` (db/api), `ui-reviewer` (web), in parallel | each writes findings whose last line is `Verdict: pass/fail/fail-tests` |
| fix / fix-tests | `builder` / `test-writer` | as above, then back through the gate |
| finish | `factoryctl finish` | records the spec in `factory.json`, writes the PR body |
| retro | `retro`, only if the job needed fixes or a person | records lessons fed into later briefs |

The orchestrator (`/factory:run`) only relays: it asks `factoryctl next`,
delegates to the named agent with the prompt it is given, and reports.

### Models and tokens

Each model is set where it runs, so a job costs the same whatever model your
session uses:

| Where | Model | Why |
|-------|-------|-----|
| `/factory:run`, `/factory:new` | sonnet | they relay; `factoryctl` makes every decision |
| `/factory:status`, `/factory:resume`, `/factory:board` | haiku | they run one command |
| `/factory:spec` | your session's | it writes the spec; mistakes there cost the most |
| `planner`, `security-reviewer` | opus | one plan per job; security misses are the expensive ones |
| `test-writer`, `builder`, `code-reviewer`, `ui-reviewer` | sonnet | the checks and the gate catch what they miss |
| `retro` | haiku | it reads reports and runs `factoryctl lesson` |

Three more things keep the token count down:

- `factoryctl` prints one line of JSON, and a job as a short summary (id,
  stage, queue, status, blocked reason, counters, branch). `factoryctl show <id>`
  prints the whole record.
- From review round 2, each reviewer's brief has "Since your last review": the
  reviewer reads the fix (`git diff <reviewed>..HEAD`) and its own last findings,
  not the whole job again.
- Agents point at the app's `CLAUDE.md` files instead of repeating them.

![Who decides what: you approve the spec in the app repo and start /factory:run. The orchestrator asks factoryctl next and complete; factoryctl writes job.json and the brief to the job state, which the stage agents read. Every tool call an agent makes passes the guard hook, which can deny it; agents commit to the app repo. factoryctl checks each stage's output in the app repo and runs the app checks.](docs/diagrams/architecture.svg)

One build stage, call by call: what the orchestrator, `factoryctl`, the builder
and the guard hook say to each other, and where a step is refused.

![One build stage: the orchestrator runs factoryctl next, which writes the builder's brief and returns the agent and prompt. The builder's every Edit, Write or Bash call goes to the guard hook, which allows it or refuses with exit 2. The builder commits and replies DONE. The orchestrator runs factoryctl complete, which reads the files changed since the tests were written: with no test changed the job moves to the next stage, otherwise the step is refused with an error.](docs/diagrams/one-stage.svg)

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
  `@ts-ignore`, `nosec`, coverage exclusions (`pragma: no cover`, `istanbul
  ignore`), empty error handlers (`except: pass`, `catch {}`, also across two
  lines), skipped/focused tests, deleted tests, anything shaped like a real
  credential (private keys, AWS, GitHub, Slack and API secret keys) in any file,
  and any change to locked paths (`azure-mcp/`, telemetry, `docs/specs/`,
  `factory.json`, `.env.local`). Changes to CI, compose, Dockerfiles, Taskfile
  and `CLAUDE.md` pass but are flagged for reviewers and listed in the PR.
- **Loops end.** The same gate failure twice in a row (the same failing lines,
  ignoring line numbers and timings), too many gate failures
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
`/factory:status`, `/factory:resume`, `/factory:board`. Install the `egm` plugin as well.

## Use

Run steps 1–5 in one Claude Code session: in this repo for a new app, or in the
app's repo for a new feature of an existing app. The numbers match the picture
under [Flow](#flow).

1. **Shape the idea**: `/egm:egm-brainstorm <your idea>` asks questions, challenges
   the idea and writes `concepts_brief.md`.
2. **Write the design**: `/egm:egm-draft` writes the design doc, section by section.
3. **Review it**: `/egm:egm-review <design doc>`, then `/egm:egm-resolve`. Repeat
   until no blocking findings are left.
4. **Make the factory spec**: `/factory:spec <design doc>`. It asks only for
   what the design does not state (app name, layers), writes the spec in the
   factory's format with numbered criteria AC1..ACn, files it as a draft in
   `inbox/<app>/<id>/spec.md` (new app) or `docs/specs/<id>/spec.md` (existing
   app), and moves the EGM files into an `egm/` folder beside it. Optionally run
   `/egm:egm-review` and `/egm:egm-resolve` once more on the spec itself.
5. **Approve it yourself**: read it, make sure "Open questions" is empty, set
   `status: approved` and commit. Claude is blocked from writing that line, and
   the factory refuses specs that are not approved or still have open questions.
6. **New app only**: in a session in this repo, run
   `/factory:new inbox/<app>/<id>/spec.md`. It creates a private repo from the
   template, keeps only the spec's layers, commits the spec to
   `docs/specs/<id>/` and pushes. For an existing app, skip this step.
7. **Build**: in a Claude Code session in the app repo, run
   `/factory:run docs/specs/<id>/spec.md`. It ends by pushing the branch and
   opening the pull request (`git push`, `gh pr create`). Watch, or leave it.
   When it stops for you, it says why and where to look. Answer on the
   [live board](#live-board), and the run carries on by itself; or answer with
   `/factory:resume <id> <answer>`, then `/factory:run <id>`. `/factory:status`
   lists the jobs and what each one waits for.
8. **Review and merge the PR.** Check everything under "Needs a person before merge".

Job state lives in the app repo under `.factory/jobs/<id>/` (git-ignored
locally): `job.json`, the briefs each agent read, gate reports with full logs,
and review files, and `activity.jsonl`, each tool call the guard saw. Plans
(`docs/plans/`) and lessons (`docs/factory/lessons.json`) are committed with the
work.

### Live board

`/factory:board` in the app repo starts a page that shows every job on the
factory floor from the README picture, live:

- A job is a crate on the belt. It moves to the next station when `factoryctl`
  moves the job, and goes to the fix bay when the gate or a review fails.
- The station's agent shows its latest tool call ("builder · Edit
  backend/app/todos.py"). When the guard refuses one, the guard shows it in red.
- The gate's lights blink while checks run; the check's log streams in the
  side panel.
- The panel shows the job's stage, what comes next, the gate and review
  counters against their limits, and every event.
- A blocked job lights a beacon on your desk. Answer it in the panel: "Resume"
  stores your answer for the next agent, and a `/factory:run` that is waiting
  carries on by itself. "Abandon" stops the job for good. While a job runs,
  "Send note" reaches the next agent's brief.

The board decides nothing: it reads the job files, and its buttons call the
same code as `factoryctl resume`, `note` and `abandon`. It listens on
127.0.0.1 only, and every request needs the random token in the URL it prints.
It is plain Python and one static page, with nothing to install. In a cloud
session the page is on the cloud machine, not on your computer.

To approve or reject each plan before any test is written, set
`"approve_plan": true` (below): the job stops after the plan, and the board's
"Resume" approves it and "Abandon" rejects it.

### Per-app settings

Optional, in the app's `factory.json`:

```json
"factory": {
  "checks": ["task verify"],
  "max_gate_failures": 5,
  "max_review_rounds": 3,
  "check_timeout_minutes": 30,
  "approve_plan": false
}
```

## Layout

| Path | Purpose |
|------|---------|
| `.claude-plugin/marketplace.json` | Marketplace listing this repo's plugin |
| `plugin/.claude-plugin/plugin.json` | The `factory` plugin |
| `plugin/factory/` | `factoryctl` package: `spec`, `spec_store` (files spec drafts), `job` (state machine), `gate`, `slop` (diff scan), `paths`, `routing`, `finish`, `new`, `lessons`, `guard`, `floor` (the factory floor, for the README and the board), `board` (live board server), `cli` |
| `plugin/factoryctl.py`, `plugin/guard.py` | Entry points for the skills and the hook |
| `plugin/py.sh` | Finds Python 3.12+ on any OS (`python3`, `python`, `py`, or uv) and runs an entry point |
| `plugin/agents/` | planner, test-writer, builder, code/security/ui reviewers, retro |
| `plugin/skills/` | `spec`, `new`, `run`, `status`, `resume`, `board` |
| `plugin/board/` | The live board's page: `index.html`, `board.js`, `board.css` |
| `plugin/hooks/hooks.json` | PreToolUse guard on Read, Edit, Write and Bash |
| `plugin/templates/spec.md` | The spec template |
| `inbox/` | Approved specs for apps that do not exist yet |
| `tests/` | pytest suite for the factory itself |
| `docs/diagrams/` | The README's pictures: `draw.py` draws the factory floor (from `plugin/factory/floor.py`) and the job flow from the code; the `*.archgram.yaml` specs draw the architecture and the build stage |

## Develop the factory

```bash
python3 -m pytest -q
```

`factoryctl` can be run by hand from an app repo:

```bash
sh /path/to/software-factory/plugin/py.sh /path/to/software-factory/plugin/factoryctl.py status
```

Redraw the pictures after changing stages, reviewers, agent models, loop limits
or the code a diagram cites. `tests/test_diagrams.py` fails while the factory
floor or the job flow is stale.

```bash
python3 docs/diagrams/draw.py
```

```bash
npx --yes archgram@0.10.1 check docs/diagrams/architecture.archgram.yaml
```

```bash
npx --yes archgram@0.10.1 build docs/diagrams/architecture.archgram.yaml
```

Do the same for `docs/diagrams/one-stage.archgram.yaml`.
