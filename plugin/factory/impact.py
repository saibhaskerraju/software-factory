"""Changes a person decides on: the database, the public API and dependencies.

A plan declares them, so a person can approve them before any code is written.
The job's diff shows them too, so an undeclared one still stops for a person.
"""

import re

from factory import paths
from factory import spec as spec_mod

SECTION = "Needs approval"
# "none", also with a remark in brackets. If the remark hides a change, the job's diff shows it.
NOTHING = re.compile(r"none\.?(\s*\(.*\))?\.?", re.IGNORECASE)
AREAS = {
    "Database": paths.LAYER_GLOBS["db"],
    "Public API": ("contract/openapi.json",),
    "Dependencies": (
        "backend/pyproject.toml",
        "backend/uv.lock",
        "frontend/package.json",
        "frontend/package-lock.json",
    ),
}


class ImpactError(Exception):
    """The plan does not say what it changes; the message says what to write."""


def declared(plan: str) -> list[str]:
    """The areas a plan says it changes. Anything but "none" counts as a change."""
    text = spec_mod.sections(plan).get(SECTION, "")
    answers = {area: spec_mod.answer(text, area) for area in AREAS}
    missing = [area for area, answer in answers.items() if not answer]
    if missing:
        raise ImpactError(
            f"the plan's '## {SECTION}' section needs one line each for: {', '.join(missing)}. "
            "Write '- Database: none', or say what changes"
        )
    return [area for area, answer in answers.items() if not NOTHING.fullmatch(answer)]


def changed(files: list[str]) -> list[str]:
    """The areas these files belong to."""
    return [a for a, globs in AREAS.items() if any(paths.matches(f, globs) for f in files)]
