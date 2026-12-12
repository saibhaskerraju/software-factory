"""Per-app factory settings, read from the "factory" key of factory.json."""

import json
from dataclasses import dataclass
from pathlib import Path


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
    approve_plan: bool = False


def load(root: Path) -> AppConfig:
    """Read factory.json at the repo root (written by the template's init)."""
    path = root / "factory.json"
    if not path.exists():
        raise ConfigError(
            f"{path} not found: run the factory inside an app created from the template"
        )
    data = json.loads(path.read_text())
    settings = data.get("factory", {})
    return AppConfig(
        name=data["name"],
        layers=tuple(data["layers"]),
        checks=tuple(settings.get("checks", AppConfig.checks)),
        max_gate_failures=int(settings.get("max_gate_failures", 5)),
        max_review_rounds=int(settings.get("max_review_rounds", 3)),
        check_timeout_minutes=int(settings.get("check_timeout_minutes", 30)),
        approve_plan=bool(settings.get("approve_plan", False)),
    )
