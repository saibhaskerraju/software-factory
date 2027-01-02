---
name: azure
description: Check whether the current app can be put on Azure and give the user the command to do it. For an app whose spec said "azure: later", or any app not yet connected. Use when the user says /factory:azure.
disable-model-invocation: true
model: sonnet
allowed-tools: Bash(sh "${CLAUDE_PLUGIN_ROOT}/py.sh" *), Read
---

# Put an app on Azure

Run `sh "${CLAUDE_PLUGIN_ROOT}/py.sh" "${CLAUDE_PLUGIN_ROOT}/factoryctl.py" azure` from the
app's root. It only reads. You guide; you never run an `azure:` task, and never offer to.

- **An error**: show it and stop.
- **`connected` is true**: say that every merge to `master` whose CI passes already deploys, and
  that the summary of the latest `cd` run on GitHub shows the address. Then stop.
- **`blockers` is not empty**: list each one and what to do about it, and stop. Do not give
  the setup command yet.
- **Otherwise**, tell the user, in this order:
  1. What it creates: the resource group `resource_group`, with a network, telemetry and a place
     for the apps, and with a `db` layer a Postgres server. Postgres costs money all the time,
     also when nobody uses the app.
  2. What they need: Docker running, the Owner role on an Azure subscription, the right to
     create app registrations in Entra ID, and admin rights on the GitHub repo.
  3. The command, to run themselves in their own terminal:
     `task azure:setup LOCATION=<region>`. The default region is `westeurope`, and it cannot
     change later. It asks them to sign in to Azure and GitHub, and changes nothing until
     they type `yes`.
  4. Afterwards: on GitHub, Actions, `cd`, "Run workflow" deploys the app, and the run's
     summary shows the address. From then on every merge deploys by itself.
  5. With a `web` layer: who may open it. The app's `infra/README.md` says so under
     `ALLOWED_IP_RANGES`; read it there, because older apps differ.
  6. If `can_teardown` is true: `task azure:teardown`, which they also run themselves, deletes
     everything again, with the data.
