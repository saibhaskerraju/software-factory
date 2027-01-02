# Layout

| Path | Purpose |
|------|---------|
| `.claude-plugin/marketplace.json` | Marketplace listing this repo's plugin |
| `plugin/.claude-plugin/plugin.json` | The `factory` plugin |
| `plugin/factory/` | The `factoryctl` package; see [Modules](#modules) |
| `plugin/factoryctl.py`, `plugin/guard.py`, `plugin/usage.py` | Entry points for the skills and the hooks |
| `plugin/py.sh` | Finds Python 3.12+ on any OS (`python3`, `python`, `py`, or uv) and runs an entry point |
| `plugin/agents/` | planner, test-writer, builder, code/security/ui reviewers, retro |
| `plugin/skills/` | `spec`, `new`, `run`, `status`, `runs`, `resume`, `revise`, `board`, `azure`, `guide` |
| `plugin/board/` | The factory's page: `guide.js` shows the steps, `board.js` shows the job and sends answers, `hall.js` is the robot line, `kit.js` its parts, `view.js` draws it with `three.min.js` |
| `plugin/hooks/hooks.json` | PreToolUse guard on Read, Edit, Write, Bash and documentation lookups; SubagentStop usage of the factory's agents |
| `plugin/.mcp.json` | The documentation servers (Context7, Microsoft Learn, shadcn/ui) |
| `plugin/templates/` | `spec.md`, the spec template; `steps.json`, the steps a person takes |
| `inbox/` | Approved specs for apps that do not exist yet |
| `tests/` | pytest suite for the factory itself |
| `benchmarks/` | [Benchmarks](benchmarks.md): `bench.py` runs and compares them, `app/` is the sample app, `cases/` the specs with their hidden tests |
| `docs/` | This page, [benchmarks](benchmarks.md), and `diagrams/`: `draw.py` draws the README's two pictures from the code |

## Modules

In `plugin/factory/`:

| Module | Purpose |
|--------|---------|
| `cli` | the `factoryctl` commands |
| `job` | the state machine: what runs next, and every write to `job.json` |
| `routing` | which stages and reviewers a job gets |
| `checks` | what an agent's work must pass before the job moves on |
| `formatting` | formats new tests before a builder sees them |
| `impact` | changes that a person decides on |
| `brief` | what an agent reads first |
| `gate` | runs the app's checks, then the CodeQL scan |
| `codeql` | what the gate scans with CodeQL, and what the scan says |
| `slop` | scans the diff for shortcuts and changed limits |
| `finish` | the last commit and the pull request text |
| `followup` | publishes a job, and reopens it from its pull request |
| `pulls` | talks to GitHub |
| `runs` | run records |
| `usage` | what an agent run used |
| `version` | the factory's version and build |
| `spec` | reads and checks a spec |
| `screens` | where a spec's screen designs are, and the pictures themselves |
| `spec_store` | files spec drafts |
| `new` | creates an app from the template |
| `azure` | whether an app can go on Azure, and what is in the way |
| `config` | the app's settings in `factory.json` |
| `lessons` | lessons for later briefs |
| `guard` | decides on each edit, read, command and lookup |
| `shell` | which files a shell command writes, for the guard |
| `lookup` | what a documentation lookup may send |
| `floor` | draws the factory floor for the README |
| `guide` | the steps a person takes, and which are done |
| `board` | the server of the page with the steps and the live board |
| `record` | names of the job files |
| `paths` | which paths belong to a layer, are tests or are locked |
| `git` | git commands |
