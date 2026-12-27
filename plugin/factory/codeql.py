"""What the gate scans with CodeQL, and what the scan says.

The app brings the scan: `compose.codeql.yml` and the rules in `codeql/`. The gate
runs it, never an agent, and only through that compose file.
"""

import re
from pathlib import Path

COMPOSE_FILE = "compose.codeql.yml"
FOLDERS = ("backend", "frontend")
# One finding, as the app's codeql/scan.py prints it: `path:line:column: rule: message`.
FINDING = re.compile(
    rf"^(?P<path>(?:{'|'.join(FOLDERS)})/.+?):\d+:\d+: (?P<what>.+)$", re.MULTILINE
)


def command(folder: str) -> str:
    """The one way the factory runs CodeQL. The folder decides the language and rules."""
    return f"docker compose -f {COMPOSE_FILE} run --rm --build codeql {folder}"


def folders(root: Path, changed: list[str]) -> list[str]:
    """The folders to scan: those the job changed, in an app that has the scan."""
    if not (root / COMPOSE_FILE).exists():
        return []
    touched = {path.split("/")[0] for path in changed}
    return [f for f in FOLDERS if f in touched and (root / f).is_dir()]


def findings(output: str) -> list[str]:
    """The finding lines of a scan, without what Docker printed around them."""
    return [match.group() for match in FINDING.finditer(output)]


def identity(lines: list[str]) -> str:
    """The findings without their positions.

    Repeats count: fixing one of two equal findings in a file is progress, not
    the same failure again.
    """
    return "\n".join(sorted(FINDING.sub(r"\g<path>: \g<what>", line) for line in lines))
