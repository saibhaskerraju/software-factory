"""Per-app factory settings, read from the "factory" key of factory.json."""

import difflib
import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

# approve_plan: true stops after every plan; this value stops only for a plan that
# changes something listed in impact.AREAS.
WHEN_IT_MATTERS = "when_it_matters"


class ConfigError(Exception):
    """factory.json is missing or invalid."""


@dataclass(frozen=True)
class AppConfig:
    """What the factory needs to know about an app repository."""

    name: str
    layers: tuple[str, ...]
    checks: tuple[str, ...] = ("task verify",)
    max_gate_failures: int = 5
    max_review_rounds: int = 3
    check_timeout_minutes: int = 30
    approve_plan: bool | str = True


def _is_approval(value: object) -> bool:
    return isinstance(value, bool) or value == WHEN_IT_MATTERS


def _is_count(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 1


def _is_commands(value: object) -> bool:
    return (
        isinstance(value, list)
        and bool(value)
        and all(isinstance(item, str) and item.strip() for item in value)
    )


# Every setting an app may use: the check its value must pass, and how to say it.
SETTINGS: dict[str, tuple[Callable[[object], bool], str]] = {
    "checks": (_is_commands, "a non-empty list of commands"),
    "max_gate_failures": (_is_count, "a whole number of 1 or more"),
    "max_review_rounds": (_is_count, "a whole number of 1 or more"),
    "check_timeout_minutes": (_is_count, "a whole number of 1 or more"),
    "approve_plan": (_is_approval, f"true, false or {WHEN_IT_MATTERS!r}"),
}


def load(root: Path) -> AppConfig:
    """Read factory.json at the repo root (written by the template's init)."""
    path = root / "factory.json"
    if not path.exists():
        raise ConfigError(
            f"{path} not found: run the factory inside an app created from the template"
        )
    data = _read(path)
    settings = _settings(data)
    if "checks" in settings:
        settings["checks"] = tuple(settings["checks"])
    return AppConfig(name=data["name"], layers=tuple(data["layers"]), **settings)


def _read(path: Path) -> dict:
    """The manifest as a dict with the name and layers the template's init wrote."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        raise ConfigError(f"factory.json is not valid JSON: {error}") from error
    if not isinstance(data, dict) or not {"name", "layers"} <= set(data):
        raise ConfigError("factory.json needs 'name' and 'layers', as the template's init writes")
    return data


def _settings(data: dict) -> dict:
    """The "factory" settings, refused if one is unknown, misplaced or of the wrong kind."""
    settings = data.get("factory", {})
    if not isinstance(settings, dict):
        raise ConfigError("'factory' in factory.json must be an object of settings")
    misplaced = sorted(set(SETTINGS) & set(data))
    if misplaced:
        raise ConfigError(f"move {', '.join(misplaced)} inside 'factory' in factory.json")
    for key, value in settings.items():
        if key not in SETTINGS:
            raise ConfigError(_unknown(key))
        valid, expected = SETTINGS[key]
        if not valid(value):
            raise ConfigError(f"'{key}' in factory.json must be {expected}, not {value!r}")
    return dict(settings)


def _unknown(key: str) -> str:
    close = difflib.get_close_matches(key, SETTINGS, n=1)
    hint = f"did you mean '{close[0]}'?" if close else f"known settings: {', '.join(SETTINGS)}"
    return f"unknown setting '{key}' under 'factory' in factory.json; {hint}"
