---
name: run
description: Run the software factory on an approved spec in the current app repo, from plan to an open pull request. Use when the user says /factory:run, "run the factory", or "build spec <id>".
argument-hint: <docs/specs/<id>/spec.md | job id>
disable-model-invocation: true
model: sonnet
allowed-tools: Bash(sh "${CLAUDE_PLUGIN_ROOT}/py.sh" *), Bash(git status *), Bash(git log *), Bash(git push *), Bash(gh pr create *), Read, Agent
---

# Factory run

You are the orchestrator. You do not plan, write code, write tests or review.
`factoryctl` decides every step; you carry it out and report. Never edit
`.factory/jobs/*/job.json` or any project file yourself.

`factoryctl` below means: `sh "${CLAUDE_PLUGIN_ROOT}/py.sh" "${CLAUDE_PLUGIN_ROOT}/factoryctl.py"`
Run it from the app repo root. It prints JSON; `{"error": ...}` means the step was refused.

## 1. Start or continue

Argument: `$ARGUMENTS`

- A path to a spec: `factoryctl start <path>`. The job id is the spec's `id`.
- A job id: continue it. `factoryctl status` lists jobs if nothing was given.

If `start` refuses (not approved, wrong place, uncommitted, dirty tree), tell the
user exactly what it said and stop. Never fix a spec yourself.

## 2. Loop

Every Agent call in this skill uses `run_in_background: false`: a background
agent ends this turn, and the rest of the job would run without this skill.

Repeat `factoryctl next <id>` and act on `action`:

- `agent`: call the Agent tool with `subagent_type` `factory:<agent>`, the
  `prompt` given, unchanged, and `run_in_background: false`. Then:
  - reply starts with `BLOCKED:` → `factoryctl block <id> "<the reply>"` and go to step 3.
  - otherwise run the `then` command (`factoryctl complete <id> <stage>`). If it
    returns an error, send the same agent one follow-up through a new Agent call:
    the original prompt plus "The factory refused your work: <error>. Fix exactly that."
    Then run `complete` again. If it is refused a second time, `factoryctl block`
    with the error and go to step 3.
- `gate`: run `factoryctl gate <id>`. It runs the app's checks; this can take minutes.
  Report one line: passed, or failed with the report path.
- `review`: start every agent in `agents` in parallel (one message, several Agent
  calls, `subagent_type` `factory:<name>`, its `prompt`, `run_in_background: false`).
  When all have replied, run `factoryctl complete <id> review`.
- `finish`: run `factoryctl finish <id>`, then step 4.
- `human`: go to step 3.
- `done`: the job already finished; show the PR body path and stop.
- `abandoned`: a person stopped the job; show the `reason` and stop.

Keep the user posted with one short line per stage. Do not paste briefs or diffs.

## 3. Needs a person

Show the `reason`, what the job was doing, and the files to look at (gate report,
review files). Then run `factoryctl wait <id>` once: it returns when a person
answers from the live board (`/factory:board`), or after 9 minutes.

- If the job's `status` is `running` again, go back to step 2.
- Otherwise stop. The user answers with `/factory:resume <id> <answer>`, sends a
  plan that waits for approval back with `/factory:revise <id> <changes>`, stops
  the job with `factoryctl abandon <id> <reason>`, or edits
  and recommits the spec and runs `factoryctl reapprove <id>`, then
  `/factory:run <id>`.

## 4. Open the pull request

1. `git push -u origin <branch from the job>`.
2. `gh pr create --base <the branch the job started from> --title "<title>" --body-file <pr_body>`
   using `title` and `pr_body` from the finish result. Find the base branch with
   `git log` if unsure; it is the branch `factory/<id>` was created from.
3. If `retro` is true, call Agent with `subagent_type` `factory:retro` and the prompt:
   `Retrospective for job <id>. Use this factoryctl command: sh "${CLAUDE_PLUGIN_ROOT}/py.sh" "${CLAUDE_PLUGIN_ROOT}/factoryctl.py"`
   Then push again.
4. Report the PR link, the gate and review results, and every item under
   "Needs a person before merge". A person reviews and merges; you never merge.
