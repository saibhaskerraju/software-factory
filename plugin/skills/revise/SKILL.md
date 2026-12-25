---
name: revise
description: Send a factory job's plan back to the planner with the changes a person wants, while the job waits for plan approval. Use when the user says /factory:revise <id> <changes>.
argument-hint: <job id> <what to change in the plan>
disable-model-invocation: true
model: haiku
allowed-tools: Bash(sh "${CLAUDE_PLUGIN_ROOT}/py.sh" *)
---

`$ARGUMENTS` is a job id followed by the changes the person wants in the plan.

1. Run `sh "${CLAUDE_PLUGIN_ROOT}/py.sh" "${CLAUDE_PLUGIN_ROOT}/factoryctl.py" revise <id> "<changes>"`,
   with the person's words unchanged. If it returns an error, show it and stop.
2. Tell the user to continue with `/factory:run <id>`: the planner reworks the
   plan, then the job stops again for them to read it.
