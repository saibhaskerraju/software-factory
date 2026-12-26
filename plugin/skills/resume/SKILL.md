---
name: resume
description: Answer a blocked factory job and continue it. Use when the user says /factory:resume <id> <answer>.
argument-hint: <job id> <answer for the agents>
disable-model-invocation: true
model: haiku
allowed-tools: Bash(sh "${CLAUDE_PLUGIN_ROOT}/py.sh" *), Read
---

`$ARGUMENTS` is a job id followed by the person's answer.

1. Choose one command. Run only that one, as
   `sh "${CLAUDE_PLUGIN_ROOT}/py.sh" "${CLAUDE_PLUGIN_ROOT}/factoryctl.py" <command>`:
   - The answer says to keep test changes that blocked a builder:
     `keep-tests <id> "<answer>"`. Only on the person's word: never choose it yourself.
   - The job was blocked because its spec changed: `reapprove <id>`. The job restarts
     from its first stage with the new spec.
   - Anything else: `resume <id> "<answer>"`. The answer is stored and shown to every
     later agent of the job.
2. If it returns an error, show it and stop. Otherwise tell the user to continue the
   job with `/factory:run <id>`.
