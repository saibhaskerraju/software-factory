---
name: board
description: Open the live factory board for the current app repo, a browser page that shows each job moving across the factory floor and lets the user answer, note or abandon it. Use when the user says /factory:board or asks to watch a job.
disable-model-invocation: true
model: haiku
allowed-tools: Bash(sh "${CLAUDE_PLUGIN_ROOT}/py.sh" *)
---

# Live board

From the app repo root, start the board as a background command (Bash with
`run_in_background`), so this session stays free:

`sh "${CLAUDE_PLUGIN_ROOT}/py.sh" "${CLAUDE_PLUGIN_ROOT}/factoryctl.py" board`

Its first output line is `{"url": ...}`. Show the user that URL and say:
- it works only on this machine, and the token in it is the key; do not share it;
- the page updates by itself; "Resume" and "Abandon" act at once, and a
  `/factory:run` waiting on the job carries on by itself;
- stop the board by stopping that background command.

If it prints `{"error": ...}`, show the error and stop.
