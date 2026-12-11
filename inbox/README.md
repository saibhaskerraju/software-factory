# Inbox

The first spec of each new app, before the app's repository exists:

```
inbox/<app>/<id>/spec.md      the spec, in the factory's format
inbox/<app>/<id>/egm/         the EGM brief, design doc and review reports
```

1. In a Claude Code session in this repo, shape the idea with EGM:
   `/egm:egm-brainstorm`, `/egm:egm-draft`, then `/egm:egm-review` and
   `/egm:egm-resolve` until the reviews are clean.
2. `/factory:spec <design doc>` writes the spec here as a draft and moves the EGM
   files into its `egm/` folder.
3. Read it, clear "Open questions", set `status: approved` yourself and commit.
4. `/factory:new inbox/<app>/<id>/spec.md` creates the app repo from the template
   and copies the whole folder to `docs/specs/<id>/` there.

From then on the app repo holds the spec of record. Later features of an
existing app follow the same steps inside that app's repo, where `/factory:spec`
files them in `docs/specs/<id>/`.
