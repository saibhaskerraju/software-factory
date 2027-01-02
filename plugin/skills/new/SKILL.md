---
name: new
description: Create a new app repository from the fullstack template for an approved spec in the factory inbox. Use when the user says /factory:new or asks to start a new app from a spec.
argument-hint: <inbox/<app>/<id>/spec.md> [--owner <github owner>] [--private]
disable-model-invocation: true
model: sonnet
allowed-tools: Bash(sh "${CLAUDE_PLUGIN_ROOT}/py.sh" *), Bash(gh api user *), Read
---

# New app from an approved spec

`factoryctl` means: `sh "${CLAUDE_PLUGIN_ROOT}/py.sh" "${CLAUDE_PLUGIN_ROOT}/factoryctl.py"`

1. Check the spec: `factoryctl check-spec <path from $ARGUMENTS>`. If it is refused,
   show the error and stop. Never edit the spec.
2. Show the user the app name, its abbreviation (`abbr`, which starts every name in
   Azure and cannot change later), the layers and the criteria count. The layers
   decide what the template keeps (`db`, `api`, `web`); they cannot be added later
   by the factory. Say who will see it: the repo is public, so anyone can read
   the code, the spec and the history, unless the arguments have `--private`.
   A private app is not scanned with CodeQL, whose free licence covers public code only, and
   it cannot go on Azure: Azure pulls its images without signing in, so they must be
   public. The factory refuses `--private` with `azure: yes`.
3. Owner: use `--owner` from the arguments, else `gh api user --jq .login`.
4. Create it from the folder that should contain the app (the parent of the
   factory repo unless the user said otherwise):
   `factoryctl new <spec> --owner <owner> --workdir <folder>`, with `--private` if the
   arguments have it. This creates the repo from the template, runs its init for the layers,
   commits the spec to `docs/specs/<id>/` and pushes.
5. Tell the user the new folder and the next steps:
   - open a Claude Code session in it,
   - run `task env:local && task verify` once to see the empty app green,
   - run `/factory:run docs/specs/<id>/spec.md`,
   - Azure, by the `azure` field of the result:
     - `yes`: once `ci` and then `cd` have passed on GitHub, run `/factory:azure` in the app's
       session. It checks that the app is ready and gives them the setup command, which they
       run themselves, once per app. It costs money.
     - `later`: nothing to do. The app works on their computer, CI tests every change and
       the images go to GHCR, but nothing is deployed. When they want it on Azure, they run
       `/factory:azure` in the app.
     Never run an `azure:` task, or offer to.
