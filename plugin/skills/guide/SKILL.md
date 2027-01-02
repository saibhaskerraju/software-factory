---
name: guide
description: Open the factory's page with every step from an idea to a merged pull request, each with the command to copy, where to run it and a tick for done, and the live board on a second tab. Works in the factory repo, before an app exists, and in an app repo. Use when the user says /factory:guide or asks what to run next.
disable-model-invocation: true
model: haiku
allowed-tools: Bash(sh "${CLAUDE_PLUGIN_ROOT}/py.sh" *)
---

# The steps, on a page

`factoryctl` means: `sh "${CLAUDE_PLUGIN_ROOT}/py.sh" "${CLAUDE_PLUGIN_ROOT}/factoryctl.py"`

From the root of the repo, run `factoryctl guide --window`. If it prints `{"error": ...}`,
show the error and stop.

Either way, tell the user:
- the page runs nothing: they copy each command, run it where the table says and tick it;
- "Live board" on the same page shows the job, so `/factory:board` is not needed as well;
- the link works only on this machine, and the token in it is the key; do not share it.

**`window` is true** (Windows): the page now starts in a window of its own and opens in the
browser. Say that closing that window stops the page, and that their ticks are kept. If no
window appeared, they run the `own_window` command in a terminal. Show it in a code block.

**`window` is false** (macOS, Linux): start `factoryctl guide` as a background command (Bash
with `run_in_background`). Its first output line is `{"url": ..., "own_window": ...}`. Show the
user that URL. Claude Code may stop it when the computer is short of memory: then they run the
`own_window` command in a terminal of their own; show that command in a code block.
