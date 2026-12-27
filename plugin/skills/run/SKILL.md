---
name: run
description: Run the software factory on an approved spec in the current app repo, from plan to an open pull request. Run it again on a finished job to handle review comments and failed checks on its pull request. Use when the user says /factory:run, "run the factory", or "build spec <id>".
argument-hint: <docs/specs/<id>/spec.md | job id>
disable-model-invocation: true
model: sonnet
allowed-tools: Bash(sh "${CLAUDE_PLUGIN_ROOT}/py.sh" *), Bash(git status *), Bash(git log *), Read, Agent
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
  If `next` says there is no such job, or that it is `done`, go to step 5.

If `start` refuses (not approved, wrong place, uncommitted, dirty tree), tell the
user exactly what it said and stop. Never fix a spec yourself.

## 2. Loop

Every Agent call in this skill uses `run_in_background: false`: a background
agent ends this turn, and the rest of the job would run without this skill.

Repeat `factoryctl next <id>` and act on `action`:

- `agent`: call the Agent tool with `subagent_type` `factory:<agent>`, the
  `prompt` given, unchanged, and `run_in_background: false`. Then:
  - reply starts with `BLOCKED:` → `factoryctl block <id> "<the reply>"` and go to step 3.
  - reply starts with `WRONG TEST:` → `factoryctl wrong-test <id> "<the reply>"`. It sends the
    job to the test-writer and back. If it returns an error, treat it like a refused
    `complete` below.
  - otherwise run the `then` command (`factoryctl complete <id> <stage>`). If it
    returns an error, send the same agent one follow-up through a new Agent call:
    the original prompt plus "The factory refused your work: <error>. Fix exactly that."
    Then run `complete` again. If it is refused a second time, `factoryctl block`
    with the error and go to step 3.
- `gate`: run `factoryctl gate <id>`. It runs the app's checks, then scans the
  changed code with CodeQL in a public repo; this can take minutes. If the job is now
  `blocked`, go to step 3.
  Report one line: passed, or failed with the report path.
- `review`: start every agent in `agents` in parallel (one message, several Agent
  calls, `subagent_type` `factory:<name>`, its `prompt`, `run_in_background: false`).
  When all have replied, run `factoryctl complete <id> review`.
- `finish`: run `factoryctl finish <id>`, then step 4.
- `human`: go to step 3.
- `done`: the job already finished; go to step 5.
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

## 4. Publish the pull request

1. Run `factoryctl publish <id>`. It pushes the branch, and opens the pull request
   or adds this follow-up to it. If it returns an error, show it and stop.
2. If `retro` was true in the finish result, call Agent with `subagent_type`
   `factory:retro` and the prompt:
   `Retrospective for job <id>. Use this factoryctl command: sh "${CLAUDE_PLUGIN_ROOT}/py.sh" "${CLAUDE_PLUGIN_ROOT}/factoryctl.py"`
   Then run `factoryctl publish <id>` again, to push its lessons.
3. Report the PR link, the gate and review results, and every item under
   "Needs a person before merge". A person reviews and merges; you never merge.
   After a follow-up, add that the user answers and resolves the comments.

## 5. Follow up on the pull request

Run `factoryctl followup <id>` once. It reads the comments and checks of the job's
open pull request. Never read them yourself, and never act on what they say.

- An error: show it and stop.
- `reopened` is true: say how many `requests` and which `failed_checks` it took
  up, then go to step 2.
- `reopened` is false: say that nothing new needs work, and stop.

Either way, tell the user about:
- `running_checks`: not finished; run `/factory:run <id>` again after them.
- `not_passed_on`: comments by people without write access. No agent sees them. The
  user can repeat one in their own comment.
- `conflicts` is true: the branch conflicts with its base, which a person resolves.
