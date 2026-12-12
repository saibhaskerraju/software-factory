"""Lessons from earlier jobs, kept in the app repo and fed into later briefs."""

import json
import re
from pathlib import Path

LESSONS = Path("docs/factory/lessons.json")
MAX_IN_BRIEF = 10
PROMOTE_AFTER = 3


class LessonError(Exception):
    """A lesson command named a lesson that does not exist."""


def _read(root: Path) -> list[dict]:
    path = root / LESSONS
    return json.loads(path.read_text()) if path.exists() else []


def _write(root: Path, items: list[dict]) -> None:
    path = root / LESSONS
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(items, indent=2) + "\n")


def _words(text: str) -> str:
    """A lesson's words in lower case, without punctuation or extra spaces."""
    return " ".join(re.findall(r"[a-z0-9]+", text.lower()))


def add(root: Path, text: str, agents: list[str], layers: list[str]) -> dict:
    """Record a lesson, or count a recurrence when one with the same words exists."""
    items = _read(root)
    for item in items:
        if _words(item["text"]) == _words(text):
            item["count"] += 1
            _write(root, items)
            return item
    item = {
        "id": f"L{len(items) + 1}",
        "text": text,
        "agents": agents,
        "layers": layers,
        "count": 1,
    }
    _write(root, [*items, item])
    return item


def seen(root: Path, lesson_id: str) -> dict:
    """Count one more recurrence of an existing lesson, however the retro words it now."""
    items = _read(root)
    for item in items:
        if item["id"] == lesson_id:
            item["count"] += 1
            _write(root, items)
            return item
    known = ", ".join(item["id"] for item in items) or "none yet"
    raise LessonError(f"no lesson {lesson_id}; known lessons: {known}")


def for_agent(root: Path, agent: str, layers: tuple[str, ...]) -> list[str]:
    """Lessons for this agent (or everyone) and these layers, most repeated first."""
    relevant = [
        item
        for item in _read(root)
        if (not item["agents"] or agent in item["agents"])
        and (not item["layers"] or set(item["layers"]) & set(layers))
    ]
    relevant.sort(key=lambda item: item["count"], reverse=True)
    return [f"{item['id']}: {item['text']}" for item in relevant[:MAX_IN_BRIEF]]


def to_promote(root: Path) -> list[dict]:
    """Lessons repeated often enough that advice has failed: make them a check."""
    return [item for item in _read(root) if item["count"] >= PROMOTE_AFTER]


def all_lessons(root: Path) -> list[dict]:
    """Every recorded lesson."""
    return _read(root)
