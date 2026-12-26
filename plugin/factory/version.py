"""Which factory ran a job: the plugin's version, and a fingerprint of its files."""

import hashlib
import json
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent
SOURCES = (".json", ".md", ".py", ".sh")


def build(plugin: Path = PLUGIN) -> str:
    """Changes with any prompt, rule or line of code, even when the version does not."""
    digest = hashlib.sha256()
    for path in sorted(p for p in plugin.rglob("*") if p.suffix in SOURCES and p.is_file()):
        digest.update(path.relative_to(plugin).as_posix().encode())
        digest.update(path.read_bytes().replace(b"\r\n", b"\n"))
    return digest.hexdigest()[:12]


def current() -> dict:
    """The factory's version and build, as a job stores them when it starts."""
    manifest = json.loads((PLUGIN / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))
    return {"version": manifest["version"], "build": build()}
