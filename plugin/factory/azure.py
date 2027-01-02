"""Whether an app can be connected to Azure, and what is in the way.

Only reads. A person runs the setup itself: it uses their sign-ins and costs money.
"""

import json
from pathlib import Path

from factory import config, pulls

SETUP = "infra/setup/setup.py"
TEARDOWN = "infra/setup/teardown.py"
PIPELINE = ".github/workflows/cd.yml"
# The template's setup stores this last, and its pipeline deploys once it exists.
CONNECTED = "AZURE_CLIENT_ID"


def status(root: Path) -> dict:
    """What `/factory:azure` tells the user: connected, ready, or what to do first."""
    app = config.load(root)
    if not all((root / path).is_file() for path in (SETUP, PIPELINE)):
        blocker = "this app has no Azure setup: it was created from an older template"
        return {"app": app.name, "connected": False, "blockers": [blocker]}
    connected = _is_connected(root)
    return {
        "app": app.name,
        "resource_group": f"{_manifest(root)['abbreviation']}-dev",
        "layers": list(app.layers),
        "connected": connected,
        "blockers": [] if connected else _blockers(root),
        "can_teardown": (root / TEARDOWN).is_file(),
    }


def _manifest(root: Path) -> dict:
    return json.loads((root / "factory.json").read_text(encoding="utf-8"))


def _is_connected(root: Path) -> bool:
    answer = pulls.get(root, f"{pulls.REPO}/actions/variables?per_page=30")
    return CONNECTED in [item["name"] for item in answer["variables"]]


def _blockers(root: Path) -> list[str]:
    """Why a deployment would fail after the setup, each with what to do."""
    found = []
    if pulls.get(root, pulls.REPO)["private"]:
        found.append("the repo is private: Azure pulls the images without signing in")
    runs = f"{pulls.REPO}/actions/workflows/cd.yml/runs?branch=master&per_page=1"
    latest = pulls.get(root, runs)["workflow_runs"]
    if not latest:
        found.append("no image is published yet: wait for ci and then cd to pass on master")
    elif latest[0]["status"] != "completed":
        found.append(f"cd is still running: {latest[0]['html_url']}")
    elif latest[0]["conclusion"] != "success":
        found.append(
            "the last cd run did not publish images; fix ci or cd on master first: "
            f"{latest[0]['html_url']}"
        )
    return found
