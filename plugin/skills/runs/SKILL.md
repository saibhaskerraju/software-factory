---
name: runs
description: Compare the factory jobs of the current app repo - time, tokens, models, gate failures, review rounds and stops, per job and per version of the factory.
argument-hint: [job id]
disable-model-invocation: true
model: haiku
allowed-tools: Bash(sh "${CLAUDE_PLUGIN_ROOT}/py.sh" *)
---

Run `sh "${CLAUDE_PLUGIN_ROOT}/py.sh" "${CLAUDE_PLUGIN_ROOT}/factoryctl.py" runs $ARGUMENTS` from the repo root.

Without a job id, show two short tables:

- **Jobs**: id, type, status, working time, waiting time, tokens (new input,
  cached input, output), gate failures, review rounds, stops, factory build.
- **Averages**, from `averages`: one row per factory build and job type, with the
  number of jobs. Leave it out when no job has finished.

With a job id, show its stages (runs, time) and a row per agent run (stage,
agent, model, time, tokens).

Write times in minutes and tokens in thousands. Name any stage under
`not_measured`: its tokens are missing from the totals. Do not add numbers up or
work out averages yourself. If a group has fewer than five jobs, say that it is
too few to conclude anything.
