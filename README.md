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

![From idea to pull request. Before the job, in a Claude Code session: 1, /egm:egm-brainstorm <idea> writes concepts_brief.md; 2, /egm:egm-draft writes the design doc; 3, /egm:egm-review <doc> and /egm:egm-resolve until no blocking findings are left; 4, /factory:spec <design doc> writes spec.md with status: draft; 5, you set status: approved and commit (Claude can't write that line); 6, for a new app only, /factory:new inbox/<app>/<id>/spec.md creates the repo with docs/specs/<id>/. 7, /factory:run docs/specs/<id>/spec.md, in the app repo, starts the job at plan, then tests, build:db, build:api, build:web, gate, review and finish, after which factoryctl publish pushes the branch and opens the pull request; 8, you review and merge it. After fixes or a person, finish also runs retro. When a check or scan fails at the gate, or a reviewer fails, the job goes to fix (first to fix-tests if a test is at fault) and back through the gate. The job stops for you when an agent replies BLOCKED or its work is refused twice, when the gate fails the same way twice or 5 times, when reviews still fail after 3 rounds, when the spec changes after approval, or when the plan or code changes the database, the public API or dependencies; answer with /factory:resume <id> <answer>, then /factory:run <id>. /factory:status lists the jobs at any time.](docs/diagrams/job-flow.svg)

| Stage | Who | Checked by `factoryctl` before the job moves on |
|-------|-----|-------------------------------------------------|
| plan (not for a small fix) | `planner` | `docs/plans/<id>.md` exists, maps every AC, has `## Tasks`, says what needs approval, lists its new decision records |
| tests | `test-writer` | only test files changed; every AC named by a test this job added |
| build:db / api / web | `builder`, once per layer | no test changed since the test stage; no file of another layer changed |
| gate | `factoryctl gate` (no agent) | the app's checks (`task verify`) pass; the diff scan finds no shortcuts and no changed limits |
| review | `code-reviewer`, `security-reviewer` (db/api), `ui-reviewer` (web), in parallel | each writes findings whose last line is `Verdict: pass/fail/fail-tests` |
| fix / fix-tests | `builder` / `test-writer` | as above, then back through the gate |
| finish | `factoryctl finish` | records the spec in `factory.json`, commits the [run record](#run-records), writes the PR body; `factoryctl publish` then pushes and opens the pull request |
| retro | `retro`, only if the job needed fixes or a person | records lessons fed into later briefs |

The orchestrator (`/factory:run`) only relays: it asks `factoryctl next`,
delegates to the named agent with the prompt it is given, and reports.

### Models and tokens

Each model is set where it runs, so a job costs the same whatever model your
session uses:

| Where | Model | Why |
|-------|-------|-----|
| `/factory:run`, `/factory:new` | sonnet | they relay; `factoryctl` makes every decision |
| `/factory:status`, `/factory:runs`, `/factory:resume`, `/factory:revise`, `/factory:board` | haiku | they run one command |
| `/factory:spec` | your session's | it writes the spec; mistakes there cost the most |
| `planner`, `security-reviewer` | opus | one plan per job; security misses are the expensive ones |
| `test-writer`, `builder`, `code-reviewer`, `ui-reviewer` | sonnet | the checks and the gate catch what they miss |
| `retro` | haiku | it reads reports and runs `factoryctl lesson` |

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
`/factory:status`, `/factory:resume`, `/factory:revise`, `/factory:board`. Install the `egm` plugin as well.

### Library documentation

The planner, test-writer and builder can look up a library's current
documentation, so they do not write from outdated memory:

| Service | For |
|---------|-----|
| [Context7](https://context7.com) | Next.js, FastAPI, SQLAlchemy and other libraries |
| [Microsoft Learn](https://learn.microsoft.com/training/support/mcp) | Azure, Application Insights and other Microsoft products |

Both work as installed, with no account. Context7 then has a low rate limit; for a
higher one, create a free key at [context7.com](https://context7.com/dashboard)
and set `CONTEXT7_API_KEY` in your environment.

If a service is down or its limit is reached, jobs still run; the agents just
work without lookups. If your network blocks hosts, allow `mcp.context7.com` and
`learn.microsoft.com`. A lookup goes to an outside service, so the guard refuses
one that is long, spans lines or holds a credential, and approves the rest so
that a job does not stop to ask.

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
   opening the pull request (`factoryctl publish`). Watch, or leave it.
   When it stops for you, it says why and where to look. Answer on the
   [live board](#live-board), and the run carries on by itself; or answer with
   `/factory:resume <id> <answer>`, then `/factory:run <id>`. `/factory:status`
   lists the jobs and what each one waits for.
8. **Review and merge the PR.** Check everything under "Needs a person before merge".
   To have the factory deal with your comments or a failed check, run
   `/factory:run <id>` again: see [After the pull request opens](#after-the-pull-request-opens).

Job state lives in the app repo under `.factory/jobs/<id>/` (git-ignored
locally): `job.json`, the briefs each agent read, gate reports with full logs,
and review files, `activity.jsonl`, each tool call the guard saw, and
`usage.jsonl`, what each agent run used. Plans (`docs/plans/`), lessons
(`docs/factory/lessons.json`) and [run records](#run-records) are committed with
the work.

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
same code as `factoryctl resume`, `revise`, `note` and `abandon`. It listens on
127.0.0.1 only, and every request needs the random token in the URL it prints.
It is plain Python and one static page, with nothing to install. In a cloud
session the page is on the cloud machine, not on your computer.

### Run records

`/factory:runs` compares the jobs of an app; `/factory:runs <id>` shows one in
full. For each job the factory records:

- time in each stage, and time spent waiting for a person
- model, time and tokens of each agent run
- gate failures, review rounds and how often the job stopped for a person
- the factory's version and its build, a fingerprint of the plugin's files that
  changes with any prompt or rule

Averages are per build and job type, so you can see whether a change to the
factory helped. Finishing a job commits its record to `docs/factory/runs/<id>.json`
and adds it to the pull request. An abandoned job is only recorded on the
machine that ran it.

A `SubagentStop` hook reads the token counts from each agent's transcript and
keeps only numbers, names and times. If it fails, the job carries on and the stage
is listed as not measured. The totals leave out the session that runs
`/factory:run`, and the committed record leaves out `retro`, which runs after it.

### When a job stops for your approval

A plan says whether it changes the database, the public API or dependencies. If it
does, the job stops after the plan and you pick one of three answers, on the board
or as a command:

- approve it: `/factory:resume <id> <notes>`;
- send it back: `/factory:revise <id> <what to change>`. The planner reworks the
  plan and the job stops for you again;
- reject it: "Abandon" on the board, or `factoryctl abandon <id> <reason>`.

`factoryctl` compares the finished code with what you approved each time the job
reaches the gate. A change to one of those three that the plan did not announce
stops the job, and you approve it or abandon the job.

Set `approve_plan` (below) to `true` to stop after every plan, or to `false` to
never stop for these changes in a feature.

### After the pull request opens

Comment on the pull request as you would for a colleague, on a line or in general.
Then run `/factory:run <id>` in the app repo. The factory takes up every new comment
and every failed check on the latest commit, and the job goes through fix, gate and
review again. It pushes the result and adds a "Follow-up" section to the pull request.

- **Nothing starts by itself.** You run the command when your comments are ready.
- **Only comments from people with write access reach an agent**, since agents act
  on them. Others are listed for you, including those of review bots; repeat one in
  your own comment to have it done.
- **The factory never replies on GitHub** or resolves a comment. That stays with you.
- **It works from another machine or a new cloud session**: the job is rebuilt from
  its branch, including anything you pushed to it.
- Your own commits on the branch are taken as they are. The gate's diff scan and the
  rule on changed tests apply only to what the follow-up adds.
- It does not resolve merge conflicts; it tells you about them. It reads GitHub
  Actions logs in full, and only the summary of other checks.

### Small fixes

For a small change to an existing app, describe it to `/factory:spec` (no EGM
needed), or set `type: fix` in the spec. The spec needs only a goal, acceptance
criteria and what is out of scope. The job skips the plan; tests, build, gate and
review stay the same. If the fix changes the database, the public API or
dependencies, the job always stops and asks you, whatever `approve_plan` says.

### Standards

The app's own `task verify` checks its standards: layering, function size, 80% test
coverage and logging, in every app made from the current template. The factory adds:

- No agent may change those checks or their limits. The guard blocks the edit and
  the gate blocks the diff.
- When coverage is too low, the job goes to the test-writer, since a builder may not
  write tests.
- A feature spec has a "Quality needs" section: performance, security, privacy and
  logging needs beyond the standards, or "none". `/factory:spec` asks for them, and
  the planner and reviewers check them.
- A choice that is hard to reverse gets a decision record, written with the plan. The
  pull request lists it for you to confirm. Existing records never change.

An app made from an older template keeps the checks it was made with.

### Per-app settings

Optional, in the app's `factory.json`:

```json
"factory": {
  "checks": ["task verify"],
  "max_gate_failures": 5,
  "max_review_rounds": 3,
  "check_timeout_minutes": 30,
  "approve_plan": "when_it_matters"
}
```

A setting with an unknown name or a wrong value stops the factory with the reason,
so a typo such as `aprove_plan` is never ignored.

### When the guard cannot run

The guard hook checks every edit, read and shell command. If it crashes, times
out or finds no Python 3.12+, the tool call is blocked, not let through. This
holds in every folder while the plugin is enabled. Blocking a guard that cannot
start needs Claude Code 2.1.295 or later. To get out, install Python from your
own terminal, or run `claude plugin disable factory@software-factory`.

## Benchmarks

Benchmarks answer one question: did a change to the factory make it better? They
run the real factory on fixed specs for a small sample app, then grade the code
with hidden tests that the agents never see. Run them from this repo:

```bash
python3 benchmarks/bench.py run --ref master
```

```bash
python3 benchmarks/bench.py run
```

```bash
python3 benchmarks/bench.py report
```

The first runs the factory as it is on `master`, the second as it is in your
working tree, changes included, and the third compares them case by case. Add
`--case <id>` for one case and `--repeat 3` for several runs of each.

- **They spend real tokens.** Nothing starts them but you; CI only checks that
  the cases themselves are sound.
- **Solved** means the job finished and every hidden test passed. Agents vary
  from run to run, so repeat a case before you trust a small difference.
- To compare models, change `model:` in an agent's file and run again. Any such
  change gives the factory a new build.
- A job that stops for a person is ended there and counts as not solved, because
  nobody is there to answer.
- Results are added to `benchmarks/results.jsonl`; commit it to keep them. Each
  run's folder stays in your temporary folder, so you can read what happened.
- Agents run commands on your machine without asking, in that temporary folder.
  Pushes go to a local repo there, and a stand-in replaces `gh`.
- They need `claude`, `git`, `pytest` and Linux or macOS. The sample app is
  plain Python, so they do not measure database or web work.

A case is a folder in `benchmarks/cases/`: `spec.md`, `hidden/test_hidden.py` with
a test for each criterion, and `solution.patch`, which proves that the hidden
tests can pass.

## Layout

| Path | Purpose |
|------|---------|
| `.claude-plugin/marketplace.json` | Marketplace listing this repo's plugin |
| `plugin/.claude-plugin/plugin.json` | The `factory` plugin |
| `plugin/factory/` | `factoryctl` package: `spec`, `spec_store` (files spec drafts), `job` (state machine), `checks` (what an agent's work must pass), `impact` (changes a person decides on), `brief` (what an agent reads first), `record` (job file names), `gate`, `slop` (diff scan), `paths`, `routing`, `finish`, `followup` (publishes a job and reopens it from its pull request), `pulls` (GitHub), `runs` (run records), `usage` (what an agent run used), `version`, `new`, `lessons`, `guard`, `shell` (which files a shell command writes, for the guard), `lookup` (what a documentation lookup may send), `floor` (the factory floor, for the README and the board), `board` (live board server), `cli` |
| `plugin/factoryctl.py`, `plugin/guard.py`, `plugin/usage.py` | Entry points for the skills and the hooks |
| `plugin/py.sh` | Finds Python 3.12+ on any OS (`python3`, `python`, `py`, or uv) and runs an entry point |
| `plugin/agents/` | planner, test-writer, builder, code/security/ui reviewers, retro |
| `plugin/skills/` | `spec`, `new`, `run`, `status`, `runs`, `resume`, `revise`, `board` |
| `plugin/board/` | The live board's page: `index.html`, `board.js`, `board.css` |
| `plugin/hooks/hooks.json` | PreToolUse guard on Read, Edit, Write, Bash and documentation lookups; SubagentStop usage of the factory's agents |
| `plugin/.mcp.json` | The documentation servers (Context7, Microsoft Learn) |
| `plugin/templates/spec.md` | The spec template |
| `inbox/` | Approved specs for apps that do not exist yet |
| `tests/` | pytest suite for the factory itself |
| `benchmarks/` | [Benchmarks](#benchmarks): `bench.py` runs and compares them, `app/` is the sample app, `cases/` the specs with their hidden tests |
| `docs/diagrams/` | The README's pictures: `draw.py` draws the factory floor (from `plugin/factory/floor.py`) and the job flow from the code; the `*.archgram.yaml` specs draw the architecture and the build stage |
