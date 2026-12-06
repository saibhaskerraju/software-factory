# Inbox

Specs for apps that do not exist yet. Each lives in its own folder:

```
inbox/<app>/<id>/spec.md      the spec (start from plugin/templates/spec.md)
inbox/<app>/<id>/egm/         EGM review notes and reports, kept for reference
```

1. Write the spec with the Elephant-Goldfish Model (egm plugin) until reviews are clean.
2. A person sets `status: approved` and commits it here.
3. `/factory:new inbox/<app>/<id>/spec.md` creates the app repo from the template
   and copies the whole folder to `docs/specs/<id>/` there.

From then on the app repo holds the spec of record. Specs for later features of
an existing app go straight into that app's `docs/specs/<id>/spec.md`; the inbox
is only for the first spec of a new app.
