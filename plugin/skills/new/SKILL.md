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
   puts the spec's goal in the app's README, commits the spec to `docs/specs/<id>/` and pushes.
5. Tell the user the new folder, then the steps in `next` of the result, in order: for each its
   title, where to run it, its `commands` exactly as written, what `about` says, and whether it
   is optional. Leave none out and add none. Then say:
   - `/factory:guide`, in this session or in one in the new folder, shows the same steps on a
     page, with a tick for each and the live board beside them;
   - if `azure` is `later`: the app works on their computer, CI tests every change and the
     images go to GHCR, but nothing is deployed. When they want it on Azure, they run
     `/factory:azure` in the app.
   Never run an `azure:` task, or offer to.
