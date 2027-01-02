---
name: board
description: Open the live factory board for the current app repo, a browser page that shows the current job moving along the robot line and lets the user answer or abandon it. Use when the user says /factory:board or asks to watch a job.
disable-model-invocation: true
model: haiku
allowed-tools: Bash(sh "${CLAUDE_PLUGIN_ROOT}/py.sh" *)
---

# Live board

`factoryctl` means: `sh "${CLAUDE_PLUGIN_ROOT}/py.sh" "${CLAUDE_PLUGIN_ROOT}/factoryctl.py"`

From the app repo root, run `factoryctl board --window`. If it prints `{"error": ...}`,
show the error and stop.

**`window` is true** (Windows): the board now starts in a window of its own, and the page
opens in the browser. Tell the user:
- the link is also in that window; it works only on this machine, and the token in it is
  the key; do not share it;
- the page updates by itself; its buttons act at once, and a `/factory:run` waiting on
  the job carries on by itself;
- closing that window stops the board. Claude Code does not stop it, and the job does not
  need it;
- if no window appeared, run the `own_window` command in a terminal. Show it in a code block.

**`window` is false** (macOS, Linux): start `factoryctl board` as a background command (Bash
with `run_in_background`). Its first output line is `{"url": ..., "own_window": ...}`. Show the
user that URL, say the same about the link and the page, and:
- stop the board by stopping that background command;
- Claude Code may stop it when the computer is short of memory. For a long job, stop it
  here and run the `own_window` command in a terminal of its own; show that command in a
  code block. The job itself does not need the board.
