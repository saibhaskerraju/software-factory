"""Where a new spec goes, and its id. Agents draft specs; this code files them.

In an app repo (one with factory.json) a spec goes to docs/specs/<id>/spec.md.
Anywhere else, such as the factory repo, it is the first spec of a new app and
goes to inbox/<app>/<id>/spec.md. Saved specs are always drafts: approval is a
person's edit.
"""

import re
from pathlib import Path

from factory import config, git, screens
from factory import spec as spec_mod

SLUG = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
ID_PREFIX = re.compile(r"^(\d{4})-")
DRAFT = Path(".factory/spec-draft.md")


def folder_for(root: Path, app: str) -> Path:
    """The folder holding this app's specs, relative to root."""
    if (root / "factory.json").exists():
        name = config.load(root).name
        if app != name:
            raise spec_mod.SpecError(f"this repo is app '{name}', but the draft says '{app}'")
        return Path("docs/specs")
    return Path("inbox") / app


def next_id(folder: Path, slug: str) -> str:
    """The next free 4-digit id in folder, joined to the slug: 0003-add-history."""
    if not SLUG.match(slug):
        raise spec_mod.SpecError(
            "slug must be lowercase words joined by '-', e.g. basic-calculator"
        )
    numbers = [int(m.group(1)) for p in folder.glob("*") if (m := ID_PREFIX.match(p.name))]
    return f"{max(numbers, default=0) + 1:04d}-{slug}"


def set_fields(text: str, values: dict[str, str]) -> str:
    """Replace or add front matter fields."""
    _, body = spec_mod.parse_front_matter(text)
    lines = text.splitlines()
    end = lines.index("---", 1)
    head = [line for line in lines[1:end] if line.partition(":")[0].strip() not in values]
    head += [f"{key}: {value}" for key, value in values.items()]
    return "\n".join(["---", *head, "---", *body.splitlines()]) + "\n"


def save(root: Path, draft: Path, slug: str) -> dict:
    """Validate a draft, give it the next id and status draft, and file it."""
    fields, _ = spec_mod.parse_front_matter(draft.read_text(encoding="utf-8"))
    app = fields.get("app")
    if not isinstance(app, str) or not spec_mod.APP_PATTERN.match(app):
        raise spec_mod.SpecError("the draft needs 'app:' (3-40 chars of a-z, 0-9 and '-')")
    folder = folder_for(root, app)
    if fields.get("type") == "fix" and folder.parts[0] == "inbox":
        raise spec_mod.SpecError("a new app starts with a feature: 'type: fix' changes an app")
    spec_id = next_id(root / folder, slug)
    target = root / folder / spec_id / "spec.md"
    target.parent.mkdir(parents=True)
    target.write_text(
        set_fields(draft.read_text(encoding="utf-8"), {"id": spec_id, "status": "draft"})
    )
    try:
        found = spec_mod.load_draft(target)
        _check_layers(root, found)
        if folder.parts[0] == "inbox":
            spec_mod.check_new_app(found)
        if found.type == "feature":
            spec_mod.check_quality_needs(target)
            if "web" in found.layers:
                screens.check_source(target)
    except spec_mod.SpecError:
        target.unlink()
        target.parent.rmdir()
        raise
    return _summary(root, found, target)


def _check_layers(root: Path, found: spec_mod.Spec) -> None:
    if not (root / "factory.json").exists():
        return
    missing = set(found.layers) - set(config.load(root).layers)
    if missing:
        raise spec_mod.SpecError(
            f"the app has no {', '.join(sorted(missing))} layer; adding a layer is a decision "
            "for a person, not a spec"
        )


def _summary(root: Path, found: spec_mod.Spec, target: Path) -> dict:
    return {
        "path": target.relative_to(root).as_posix(),
        "id": found.id,
        "app": found.app,
        "abbr": found.abbr,
        "azure": found.azure,
        "type": found.type,
        "layers": list(found.layers),
        "criteria": list(found.criteria),
        "open_questions": spec_mod.open_questions(target),
    }


def draft_path(root: Path) -> Path:
    """Where the agent writes its draft; kept out of git."""
    if (root / ".git").exists():
        git.exclude(root, ".factory/")
    path = root / DRAFT
    path.parent.mkdir(parents=True, exist_ok=True)
    return path
