"""The steps from an idea to a merged pull request, and how far each spec has come.

The steps are in templates/steps.json, for the page of `/factory:guide` and for what
`/factory:new` says comes next. What the files prove is ticked by itself; a person ticks the
rest. It runs no command: a person copies each one and runs it.
"""

import json
from dataclasses import dataclass
from pathlib import Path

from factory import git, record
from factory import spec as spec_mod

STEPS = Path(__file__).resolve().parent.parent / "templates" / "steps.json"
TICKS = Path(".factory/guide.json")
MANIFEST = "factory.json"
STATES = ("done", "skipped", "")
# Ticked like a step, to see the Azure steps of an app whose spec says "azure: later".
SHOW_AZURE = "show-azure"
PLACES = {
    "claude": "Claude Code",
    "terminal": "PowerShell or terminal",
    "editor": "Your editor",
    "github": "GitHub, in the browser",
    "board": "The live board, on this page",
}
NEW_APP = ("+new", "new", "New app")
CHANGES = (("+feature", "feature", "New feature"), ("+fix", "fix", "Small fix"))


@dataclass(frozen=True)
class Track:
    """One way through the steps: a spec, or something new that has no spec yet."""

    key: str
    kind: str  # new, feature or fix
    name: str
    home: Path  # the folder the page was opened for
    app: str = ""
    spec_id: str = ""
    approved: bool = False
    azure: str = ""
    app_root: Path | None = None

    @property
    def ticks_at(self) -> tuple[Path, str]:
        """The file with this track's ticks and its name there. They move in with the app."""
        if self.app_root:
            return self.app_root / TICKS, self.spec_id or self.key
        return self.home / TICKS, self.key


def tracks(root: Path) -> list[Track]:
    """Every spec that can be worked on from this folder, newest first, then the fresh starts."""
    inside = (root / MANIFEST).is_file()
    found = [_track(root, path, inside) for path in _by_age(_specs(root))]
    app, app_root = (_app_name(root), root) if inside else ("", None)
    # Numbered, so that a fresh start has no ticks left from the one that became a spec.
    number = len(found) + 1
    fresh = [
        Track(f"{key}-{number}", kind, name, root, app=app, app_root=app_root)
        for key, kind, name in (CHANGES if inside else (NEW_APP,))
    ]
    return found + fresh


def find(root: Path, key: str) -> Track:
    """The track with this key, or else the first: a fresh start goes on as its new spec."""
    found = tracks(root)
    return next((track for track in found if track.key == key), found[0])


def view(root: Path, key: str = "") -> dict:
    """What the page shows: the tracks to choose from, and every step of the chosen one."""
    chosen = find(root, key)
    return {
        "track": chosen.key,
        "tracks": [{"key": track.key, "name": track.name} for track in tracks(root)],
        "groups": groups(chosen),
    }


def groups(track: Track) -> list[dict]:
    """The track's steps in their groups, each with its state and whether it has its turn."""
    facts, ticks = _facts(track), _ticks(track)
    hide_azure = track.azure == "later" and SHOW_AZURE not in ticks
    shown, waits_for = [], ""
    for group in json.loads(STEPS.read_text(encoding="utf-8")):
        hidden = hide_azure and group.get("azure", False)
        steps = []
        for step in group["steps"]:
            if track.kind not in step["kinds"]:
                continue
            state = "found" if step.get("fact") in facts else ticks.get(step["id"], "")
            steps.append(_row(track, group, step) | {"state": state, "waits_for": waits_for})
            if not state and not hidden:
                waits_for = waits_for or step["title"]
        if steps:
            last = group.get("last", False)
            shown.append({"title": group["title"], "hidden": hidden, "last": last, "steps": steps})
    return shown


def tick(root: Path, key: str, step_id: str, state: str) -> None:
    """Remember what a person says of a step; '' takes it back."""
    track = find(root, key)
    if track.key != key:
        raise record.JobError("this list has changed; reload the page")
    known = {step["id"]: step for group in groups(track) for step in group["steps"]}
    if state not in STATES or step_id not in {*known, SHOW_AZURE}:
        raise record.JobError(f"unknown step '{step_id}' or state '{state}'")
    if state == "skipped" and not known.get(step_id, {}).get("optional"):
        raise record.JobError("only an optional step can be skipped")
    path, name = track.ticks_at
    saved = _read(path)
    mine = {k: v for k, v in saved.get(name, {}).items() if k != step_id}
    saved[name] = mine | ({step_id: state} if state else {})
    _write(path, saved)


def remaining(app_root: Path) -> list[dict]:
    """What is left to do for an app's newest spec, for `/factory:new` to tell."""
    return [
        {key: step[key] for key in ("title", "where", "commands", "optional", "about")}
        for group in groups(find(app_root, ""))
        if not group["hidden"] and not group["last"]
        for step in group["steps"]
        if not step["state"]
    ]


def watched(root: Path) -> list[Path]:
    """The files whose change can change the page."""
    inside = (root / MANIFEST).is_file()
    apps = {root, *([] if inside else (_app_folder(root, p.parts[-3]) for p in _specs(root)))}
    jobs = [path for app in apps for path in (app / record.JOBS_DIR).glob("*/job.json")]
    return [*_specs(root), *(app / name for app in apps for name in (TICKS, MANIFEST)), *jobs]


def _specs(root: Path) -> list[Path]:
    inside = (root / MANIFEST).is_file()
    return list(root.glob("docs/specs/*/spec.md" if inside else "inbox/*/*/spec.md"))


def _by_age(specs: list[Path]) -> list[Path]:
    """Newest first: by when they were written, then by id."""
    return sorted(specs, key=lambda path: (path.stat().st_mtime, path.parent.name), reverse=True)


def _track(root: Path, path: Path, inside: bool) -> Track:
    fields = _front_matter(path)
    spec_id = path.parent.name
    app = _app_name(root) if inside else path.parts[-3]
    # Only the first spec of an app names its abbreviation.
    first = not inside or "abbr" in fields
    return Track(
        key=spec_id if inside else f"{app}/{spec_id}",
        kind="fix" if fields.get("type") == "fix" else "new" if first else "feature",
        name=spec_id if inside else f"{app}: {spec_id}",
        home=root,
        app=app,
        spec_id=spec_id,
        approved=fields.get("status") == "approved",
        azure=str(fields.get("azure", "")),
        app_root=root if inside else _existing_app(root, app),
    )


def _front_matter(path: Path) -> dict:
    """A spec that cannot be read yet counts as a draft; the factory says what is wrong."""
    try:
        return spec_mod.parse_front_matter(path.read_text(encoding="utf-8"))[0]
    except (OSError, UnicodeDecodeError, spec_mod.SpecError):
        return {}


def _app_folder(root: Path, app: str) -> Path:
    """Where `/factory:new` puts an app unless told otherwise: beside the factory repo."""
    return root.resolve().parent / app


def _existing_app(root: Path, app: str) -> Path | None:
    folder = _app_folder(root, app)
    return folder if _app_name(folder) == app else None


def _app_name(root: Path) -> str:
    return str(_read(root / MANIFEST).get("name", ""))


def _facts(track: Track) -> set[str]:
    """What the files prove about a track."""
    if not track.spec_id:
        return set()
    facts = {"spec"} | ({"approved"} if track.approved else set())
    if track.app_root:
        facts.add("app")
        job = _read(record.job_dir(track.app_root, track.spec_id) / "job.json")
        facts |= ({"job"} if job else set()) | ({"done"} if job.get("status") == "done" else set())
    return facts


def _row(track: Track, group: dict, step: dict) -> dict:
    folder = step.get("folder", group["folder"])
    in_app = folder == "app" or track.kind != "new"
    name = (track.app or "the new app") if in_app else _home_name(track)
    place = PLACES[step["where"]]
    return {
        **{key: step[key] for key in ("id", "title", "optional", "about", "gives")},
        "board": step["where"] == "board",
        "where": place if step["where"] in ("github", "board") else f"{place}, in {name}",
        "commands": [_fill(track, command) for command in step["commands"]],
    }


def _home_name(track: Track) -> str:
    return "the factory repo" if track.app_root == track.home else track.home.resolve().name


def _fill(track: Track, command: str) -> str:
    """Put the spec's path into a command, or say that it goes there."""
    if not track.spec_id:
        spec = inbox = "<path of the spec>"
    else:
        spec = f"docs/specs/{track.spec_id}/spec.md"
        inbox = f"inbox/{track.app}/{track.spec_id}/spec.md"
    return command.replace("{spec}", spec).replace("{inbox_spec}", inbox)


def _ticks(track: Track) -> dict:
    path, name = track.ticks_at
    return _read(path).get(name, {})


def _read(path: Path) -> dict:
    """A JSON object; empty when the file is missing or is being written."""
    try:
        found = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return found if isinstance(found, dict) else {}


def _write(path: Path, data: dict) -> None:
    root = path.parent.parent
    if (root / ".git").exists():
        git.exclude(root, ".factory/")
    path.parent.mkdir(exist_ok=True)
    fresh = path.with_suffix(".tmp")
    fresh.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    fresh.replace(path)
