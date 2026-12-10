---
name: resume
description: Answer a blocked factory job and continue it. Use when the user says /factory:resume <id> <answer>.
argument-hint: <job id> <answer for the agents>
disable-model-invocation: true
allowed-tools: Bash(python3 ${CLAUDE_PLUGIN_ROOT}/factoryctl.py *), Read
---

`$ARGUMENTS` is a job id followed by the person's answer.

1. Run `python3 ${CLAUDE_PLUGIN_ROOT}/factoryctl.py resume <id> "<answer>"`.
   The answer is stored and shown to every later agent of the job.
2. If the reason was a changed spec, run `factoryctl reapprove <id>` instead: the
   job restarts from the plan with the new spec.
3. Tell the user to continue the job with `/factory:run <id>`.
