---
name: resume
description: Answer a blocked factory job and continue it. Use when the user says /factory:resume <id> <answer>.
argument-hint: <job id> <answer for the agents>
disable-model-invocation: true
model: haiku
allowed-tools: Bash(sh "${CLAUDE_PLUGIN_ROOT}/py.sh" *), Read
---

`$ARGUMENTS` is a job id followed by the person's answer.

1. Run `sh "${CLAUDE_PLUGIN_ROOT}/py.sh" "${CLAUDE_PLUGIN_ROOT}/factoryctl.py" resume <id> "<answer>"`.
   The answer is stored and shown to every later agent of the job.
2. If the reason was a changed spec, run `factoryctl reapprove <id>` instead: the
   job restarts from the plan with the new spec.
3. If a builder was blocked because tests changed, and the person's answer says to
   keep those changes, run `factoryctl keep-tests <id> "<answer>"` instead. Only on
   their word: never choose it yourself.
4. Tell the user to continue the job with `/factory:run <id>`.
