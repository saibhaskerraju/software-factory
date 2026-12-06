---
name: status
description: Show the factory jobs in the current app repo, their stage and anything waiting for a person.
disable-model-invocation: true
allowed-tools: Bash(python3 ${CLAUDE_PLUGIN_ROOT}/factoryctl.py *), Read
---

Run `python3 ${CLAUDE_PLUGIN_ROOT}/factoryctl.py status` from the repo root and show
a short table: job, stage, status, gate failures, review round. For each blocked
job, show its reason and the command to continue:
`/factory:resume <id> <answer>`. With `$ARGUMENTS` set to a job id, also run
`factoryctl show <id>` and summarise its last ten events.
