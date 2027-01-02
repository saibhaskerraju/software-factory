# software-factory

A Claude Code plugin that turns an **approved spec** into a **reviewed pull
request** for a Next.js / FastAPI / Postgres app. Every app starts from the
[`saibhaskerraju/fullstack`](https://github.com/saibhaskerraju/fullstack)
template, so agents extend known code and standards instead of inventing them.

The rule that holds it together: **code decides, agents recommend.** A small
standard-library Python program, `factoryctl`, owns the job state, checks every
stage's output, runs the gate and decides what comes next. Agents do the
creative work and never move the job on themselves.

![The factory floor: an approved spec enters at the dock and moves along a belt through 1 plan (planner, opus), 2 tests (test-writer, sonnet) and 3 to 5 build:db, build:api and build:web (builder, sonnet), then turns and passes 6 the gate (factoryctl, no model), 7 review (three reviewers: code and UI on sonnet, security on opus) and 8 finish (factoryctl) to a waiting truck, the pull request. A failed gate or review sends the job to the fix bay (fix-tests and fix) and back through the gate. The guard hook checks every edit, read and command, locked paths such as azure-mcp and docs/specs never change, retro records lessons after a job that needed fixes or a person, and you approve the spec, answer blocks and merge the pull request.](docs/diagrams/factory-floor.svg)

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
`/factory:status`, `/factory:runs`, `/factory:resume`, `/factory:revise`,
`/factory:board`, `/factory:azure`, `/factory:guide`. Install the `egm` plugin as well.

To get a newer version later, run these two, then start a new session:

```bash
claude plugin marketplace update software-factory
claude plugin update factory@software-factory
```

## Use

`/factory:guide` opens [a page with these steps](#the-steps-on-a-page), ready to copy and tick.
The picture shows every command you type, in order, and what the job does after step 7.

![From idea to pull request. Before the job, in a Claude Code session: 1, /egm:egm-brainstorm <idea> writes concepts_brief.md; 2, /egm:egm-draft writes the design doc; 3, /egm:egm-review <doc> and /egm:egm-resolve until no blocking findings are left; 4, /factory:spec <design doc> asks whether you have designs for the screens and writes spec.md with status: draft; 5, you set status: approved and commit (Claude can't write that line); 6, for a new app only, /factory:new inbox/<app>/<id>/spec.md creates the repo with docs/specs/<id>/. 7, /factory:run docs/specs/<id>/spec.md, in the app repo, starts the job at plan (a small fix starts at tests); the job stops for you to approve the plan; then tests, build:db, build:api, build:web, gate, review and finish, after which factoryctl publish pushes the branch and opens the pull request; 8, you review and merge it. Comments or a failed check on it: /factory:run <id> again takes the job back through the fix stages. After fixes or a person, finish also runs retro. When a check or scan fails at the gate, or a reviewer fails, the job goes to fix (first to fix-tests if a test is at fault) and back through the gate. The job stops for you when an agent replies BLOCKED or its work is refused twice, when the gate fails the same way twice or 5 times, when reviews still fail after 3 rounds, when a feature's plan is ready for approval, when the code changes the database, the public API or dependencies unannounced, or when the spec changes after approval; answer with /factory:resume <id> <answer>, then /factory:run <id>. /factory:status lists the jobs at any time.](docs/diagrams/job-flow.svg)

**You type steps 1–7 yourself.** Nothing starts them for you, and `/factory:spec` asks its
questions before the job. After step 7 the job runs by itself: it stops once for you to
approve a feature's plan, and again only if it needs you.

Run steps 1–5 in one Claude Code session: in this repo for a new app, or in the
app's repo for a new feature of an existing app. For a small fix, skip steps 1–3:
see [Small fixes](#small-fixes).

1. **Shape the idea**: `/egm:egm-brainstorm <your idea>` asks questions, challenges
   the idea and writes `concepts_brief.md`.
2. **Write the design**: `/egm:egm-draft` writes the design doc, section by section.
3. **Review it**: `/egm:egm-review <design doc>`, then `/egm:egm-resolve`. Repeat
   until no blocking findings are left.
4. **Make the factory spec**: run `/factory:spec <design doc>`. It asks only for
   what the design does not state (app name, abbreviation, whether it goes on
   [Azure](#deploying-to-azure) now or later, layers, type, quality needs), writes
   the spec in the factory's format with numbered criteria AC1..ACn, files it as a draft in
   `inbox/<app>/<id>/spec.md` (new app) or `docs/specs/<id>/spec.md` (existing
   app), and moves the EGM files into an `egm/` folder beside it. For an app with
   screens it also asks whether you have [designs for them](#how-the-screens-look).
   Optionally run `/egm:egm-review` and `/egm:egm-resolve` once more on the spec itself.
5. **Approve it yourself**: read it, make sure "Open questions" is empty, set
   `status: approved` and commit. Claude is blocked from writing that line, and
   the factory refuses specs that are not approved or still have open questions.
6. **New app only**: in a session in this repo, run
   `/factory:new inbox/<app>/<id>/spec.md`. It creates a public repo from the
   template, keeps only the spec's layers, commits the spec to `docs/specs/<id>/`
   and pushes. Anyone can read a public repo: add `--private` for confidential work,
   which then is [not scanned with CodeQL](#codeql) and [cannot deploy](#deploying-to-azure). For an existing app, skip this
   step.
7. **Build**: in a Claude Code session in the app repo, run
   `/factory:run docs/specs/<id>/spec.md`. It ends by pushing the branch and
   opening the pull request (`factoryctl publish`). Watch, or leave it.
   A feature first stops with its plan: read `docs/plans/<id>.md` and
   [approve it or send it back](#when-a-job-stops-for-your-approval). A small fix has no plan.
   Whenever it stops for you, it says why and where to look. Answer on the
   [live board](#live-board), and the run carries on by itself; or answer with
   `/factory:resume <id> <answer>`, then `/factory:run <id>`. `/factory:status`
   lists the jobs and what each one waits for.
8. **Review and merge the PR.** Check everything under "Needs a person before merge".
   To have the factory deal with your comments or a failed check, run
   `/factory:run <id>` again: see [After the pull request opens](#after-the-pull-request-opens).

### The app's README

A new app's README starts with the goal from its first spec. After each merge, GitHub updates
its list of features and a diagram of its pages, API and tables from the code. Jobs never
touch those parts, so several pull requests can be open at once.

### Deploying to Azure

`/factory:spec` asks whether a new app goes on Azure: **Yes** or **Not now**. Either way the
app gets the pipeline and the Azure files from the template, CI tests it and its images go to
GHCR, and nothing is created in Azure or costs money there. So "not now" can change at any time:
`/factory:azure`, in a session in the app repo, checks that the app is ready and gives you
the command.

One step is manual:
**you** run `task azure:setup` in the app repo, in your own terminal, once per app. The
factory never runs it, and the guard refuses it to every agent, because it uses your Azure and
GitHub sign-ins, needs the Owner role on the subscription and creates resources that cost money.

- **When**: any time after `/factory:new`. Until then a merge pushes images to GHCR and
  deploys nothing. Afterwards, every merge to `master` whose CI passes deploys by itself.
- **Again**: when a pull request lists `rerun-azure-setup-after-merge` under "Needs a person
  before merge". The pipeline deploys only the containers, so a change to the network, the
  database or the identities reaches Azure only when you run the setup again.
- **Names**: everything starts with the `abbr` of the app's first spec, 4 to 6 letters:
  `invp-dev` in Azure, `invp.backend` in Application Insights. It cannot change later.
- **Private apps** cannot deploy as the template stands: Azure pulls the images without
  signing in, so they must be public. `/factory:new` refuses `--private` with `azure: yes`.
- **Removing it**: `task azure:teardown`, also yours to run, deletes everything again, with
  the data.

Agents may change the rest of `infra/`, for example for a new setting, and the pull request
flags it for you. `infra/setup/` is locked. The app's `infra/README.md` has the details.

### Small fixes

For a small change to an existing app, describe it to `/factory:spec` (no EGM
needed), or set `type: fix` in the spec. The spec needs only a goal, acceptance
criteria and what is out of scope. The job skips the plan; tests, build, gate and
review stay the same. If the fix changes the database, the public API or
dependencies, the job always stops and asks you, whatever `approve_plan` says.

### How the screens look

`/factory:spec` asks "Do you have designs for the screens?". Give the screens in the order
a person meets them, and say what each one is for:

| Answer | What you type next |
|---|---|
| **No** | nothing: Claude describes the screens from the design doc |
| **Image files** | `Folder: C:\designs\library`, then `1. list.png: find a book and see if it is available`, one line per screen |
| **Figma** | `1. <frame link>: find a book and see if it is available`, one line per screen |

Claude writes this into the spec's "Screens" section: order, purpose, data, actions and
states. Check it there before you approve. You never point at the designs again.

- **Image files** give the closest match: they are copied to `screens/` next to the spec, and
  the planner, the builder and `ui-reviewer` open them. Agents match layout and style, not
  exact pixels. In a cloud session, commit the files first: it cannot see your computer.
- **Figma** is read once, while the spec is written. Connect it first with
  `claude plugin install figma@claude-plugins-official`, then sign in under `/mcp`. To copy a
  link, right-click the frame and choose "Copy link to selection". Figma limits how often a free
  seat may read. Agents in a job see only what the spec says, so when the look matters, export
  the frames as PNG, about 1280 pixels wide, and answer "Image files".
- To add a picture later, put it in the spec's `screens/` folder and commit it before the job starts.
- In a public repo these pictures are public too. Use `--private` for a client's designs.

With or without designs, `task e2e` saves a picture of each passing test's last screen, and
`ui-reviewer` opens them to find broken layouts.

### When a job stops for your approval

A feature stops after its plan. Read it, then pick one of three answers, on the board
or as a command:

- approve it: `/factory:resume <id> <notes>`;
- send it back: `/factory:revise <id> <what to change>`. The planner reworks the
  plan and the job stops for you again;
- reject it: "Abandon" on the board, or `factoryctl abandon <id> <reason>`.

A plan says whether it changes the database, the public API or dependencies.
`factoryctl` compares the finished code with what you approved each time the job
reaches the gate. A change to one of those three that the plan did not announce
stops the job, and you approve it or abandon the job.

To be asked less, set `approve_plan` (below) to `"when_it_matters"`, which stops only for
a plan that changes one of those three, or to `false` to never stop a feature for them.

If you change a spec after approving it, the job stops too. Commit the change, then
run `/factory:resume <id> <why>`: it accepts the new spec and restarts the job from
its first stage.

If a builder stops because tests changed, look at the change first. To accept it, run
`/factory:resume <id> keep the test changes, because <why>`; the job carries on from the
tests as they are now.

A builder that finds a test which contradicts the spec reports it, and the test-writer
checks it. After two reports in one job, the job stops for you.

### After the pull request opens

Comment on the pull request as you would for a colleague, on a line or in general.
Then run `/factory:run <id>` in the app repo. The factory takes up every new comment
and every failed check on the latest commit. For comments, the test-writer goes first
and adds the tests they call for; then the job goes through fix, gate and review
again. It pushes the result and adds a "Follow-up" section to the pull request.

- **Nothing starts by itself.** You run the command when your comments are ready.
- **Only comments from people with write access reach an agent**, since agents act
  on them. Others are listed for you, including those of review bots; repeat one in
  your own comment to have it done.
- **The factory never replies on GitHub** or resolves a comment. That stays with you.
- **It works from another machine or a new cloud session**: the job is rebuilt from
  its branch, including anything you pushed to it.
- Your own commits on the branch are taken as they are. The gate's diff scan and the
  rule on changed tests apply only to what the follow-up adds.
- It does not resolve merge conflicts; it tells you about them.
- For a failed GitHub Actions check, the agent gets the end of the log, up to its last
  error, and the path of the rest. For other checks it gets only their summary.

### The steps on a page

`/factory:guide`, in this repo or in an app's repo, opens a page with a table of every step:
where to run it, its command with a "Copy" button, whether it is optional, what it is for and
what you get. Tick a step when it worked, or skip an optional one, and the command of the next
step appears; "Show anyway" shows one before its turn.

- **It runs nothing.** You copy each command and run it yourself.
- **It ticks what the files prove**: that a spec exists and is approved, that the app exists,
  that its job started and finished. It does not look at GitHub or Azure; you tick those.
- **"Working on" chooses the list**: a spec, or a fresh start. In this repo that is a new app, in
  an app's repo a new feature or a small fix. The page finds a new app in the folder beside
  this repo, where `/factory:new` puts it.
- **Not on Azure?** When the spec says `azure: later`, the Azure steps are folded away until
  you ask for them.
- **The [live board](#live-board) is the second tab**, and draws nothing while you look at the steps.

Your ticks are kept in `.factory/guide.json`, which is not committed. The steps themselves are in
`plugin/templates/steps.json`, which `/factory:new` also uses to say what comes next.

### Live board

`/factory:board` in the app repo opens the same page on its second tab, which shows the factory's current job as
it rides a robot line through a 3D hall. It shows five things:

- the job's name;
- the step it is at, and who works it;
- the steps it has passed and the ones to come;
- the gate's failures against their limit, once there is one;
- the question, when the job stops for you, with the buttons to answer it: "Approve" or
  "Send answer", "Send back" for a plan, and "Abandon", which stops the job for good.
  A `/factory:run` that is waiting carries on by itself.

In the hall, each pair of posts on the tray is an acceptance criterion, and the gold,
white and glass parts are the data, API and web layers. A robot holds its last part over
the job until `factoryctl` says the step is done. A job that has to be fixed turns red
and goes to the welding robot. Drag to look around; "Follow the job" switches between
the job and the whole line.

When several jobs exist, the page shows the unfinished one that changed last;
`/factory:status` lists them all. The page ends at "Done": merging happens on GitHub.

On Windows the board runs in a window of its own; close it to stop the board. On macOS
and Linux it runs in the background of the Claude Code session, which may stop it after it
has been idle for a while and the computer is short of memory. For a long job there, run it
in a terminal of its own: `/factory:board` prints the command. The job never needs the board.

The board decides nothing: it reads the job files, and its buttons call the
same code as `factoryctl resume`, `revise` and `abandon`. It listens on
127.0.0.1 only, and every request needs the random token in the URL it prints.
It is plain Python and one static page, with nothing to install: the 3D library,
[three.js](https://threejs.org) r128 (MIT), is in `plugin/board/`, and the page loads
nothing from the internet. Without 3D in the browser, the five things still show. In a cloud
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

## How it works

| Stage | Who | Checked by `factoryctl` before the job moves on |
|-------|-----|-------------------------------------------------|
| plan (not for a small fix) | `planner` | `docs/plans/<id>.md` exists, maps every AC, has `## Tasks`, says what needs approval, lists its new decision records |
| tests | `test-writer` | only test files changed; every AC named by a test this job added |
| build:db / api / web | `builder`, once per layer | no test changed since the test stage; no file of another layer changed |
| gate | `factoryctl gate` (no agent) | the app's checks (`task verify`) pass; the diff scan finds no shortcuts and no changed limits; CodeQL finds nothing in the changed folders of a public app |
| review | `code-reviewer`, `security-reviewer` (db/api), `ui-reviewer` (web), in parallel | each writes findings whose last line is `Verdict: pass/fail/fail-tests` |
| fix / fix-tests | `builder` / `test-writer` | as above, then back through the gate |
| finish | `factoryctl finish` | records the spec in `factory.json`, commits the [run record](#run-records), writes the PR body; `factoryctl publish` then pushes and opens the pull request |
| retro | `retro`, only if the job needed fixes or a person | records lessons fed into later briefs |

The orchestrator (`/factory:run`) only relays: it asks `factoryctl next`,
delegates to the named agent with the prompt it is given, and reports.

Job state lives in the app repo under `.factory/jobs/<id>/` (git-ignored
locally): `job.json`, the briefs each agent read, gate reports with full logs,
and review files, `activity.jsonl`, each tool call the guard saw, and
`usage.jsonl`, what each agent run used. Plans (`docs/plans/`), lessons
(`docs/factory/lessons.json`) and [run records](#run-records) are committed with
the work.

### Models and tokens

Each model is set where it runs, so a job does not depend on the model your
session uses. Every agent runs at medium effort, which is how much it thinks before it
acts: change the `effort:` line in `plugin/agents/<agent>.md` to `low`, `high`, `xhigh`
or `max`.

| Where | Model | Why |
|-------|-------|-----|
| `/factory:run`, `/factory:new`, `/factory:azure` | sonnet | they relay; `factoryctl` makes every decision |
| `/factory:status`, `/factory:runs`, `/factory:resume`, `/factory:revise`, `/factory:board`, `/factory:guide` | haiku | they run one command |
| `/factory:spec` | your session's | it writes the spec; mistakes there cost the most |
| `planner`, `security-reviewer` | opus | one plan per job; security misses are the expensive ones |
| `test-writer`, `builder`, `code-reviewer`, `ui-reviewer` | sonnet | the checks and the gate catch what they miss |
| `retro` | haiku | it reads reports and runs `factoryctl lesson` |

### Library documentation

The planner, test-writer and builder can look up a library's current
documentation, so they do not write from outdated memory:

| Service | For |
|---------|-----|
| [Context7](https://context7.com) | Next.js, FastAPI, SQLAlchemy and other libraries |
| [Microsoft Learn](https://learn.microsoft.com/training/support/mcp) | Azure, Application Insights and other Microsoft products |
| [shadcn/ui](https://ui.shadcn.com/docs/mcp) | which ready-made components exist, what they need and how to use them (planner and builder only) |

All three work with no account. Context7 then has a low rate limit; for a
higher one, create a free key at [context7.com](https://context7.com/dashboard)
and set `CONTEXT7_API_KEY` in your environment.

The shadcn server runs on your computer: it needs Node.js 20.18.1 or later, and about 275 MB of
memory in every session where the plugin is on. To stop it, turn it off under
`/mcp`; the agents then follow the app's `CLAUDE.md` alone. The guard lets agents
use only shadcn's own registry, because anyone can publish another one.

If a service is down or its limit is reached, jobs still run; the agents just
work without lookups. If your network blocks hosts, allow `mcp.context7.com`,
`learn.microsoft.com` and `ui.shadcn.com`. A lookup goes to an outside service, so the guard refuses
one that is long, spans lines or holds a credential, and approves the rest so
that a job does not stop to ask.

### Standards

The app's tests come in tiers. `task verify` runs the unit tests, the API tests (Bruno)
and the browser tests (Playwright), so every job does. Load tests (k6, `task perf`) are
run by a person: a speed target goes under "Quality needs" in the spec, never in its
acceptance criteria.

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

### CodeQL

Apps made from the current template bring a CodeQL scan with their own rules
(`codeql/README.md` in the app). Once every other check passes, the gate runs it on
each folder the job changed, one at a time:

```bash
docker compose -f compose.codeql.yml run --rm --build codeql backend
```

- **Findings** go to the builder as a list of `path:line:column: rule: message`. It
  changes the code, and the whole gate runs again, within the usual limits.
- **If CodeQL itself fails**, the job stops for you with the log: no agent can fix that.
- **Private repos are not scanned**, because CodeQL's free licence covers public code
  only. The pull request says so. Do not use a public repo for confidential work.
- No agent runs the scan, or may change its rules.

## Settings

### Per-app settings

Optional, in the app's `factory.json`:

```json
"factory": {
  "checks": ["task verify"],
  "max_gate_failures": 5,
  "max_review_rounds": 3,
  "check_timeout_minutes": 30,
  "approve_plan": true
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

## Working on the factory

- [Layout](docs/layout.md): what each folder and module is for.
- [Benchmarks](docs/benchmarks.md): run the factory on fixed specs and compare
  versions of it. They spend real tokens, so they run only when you start them.
