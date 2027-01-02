"""Read and validate an approved spec: front matter, sections and acceptance criteria."""

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

LAYERS = ("db", "api", "web")
TYPES = ("feature", "fix")
ID_PATTERN = re.compile(r"^\d{4}-[a-z0-9]+(-[a-z0-9]+)*$")
APP_PATTERN = re.compile(r"^[a-z][a-z0-9-]{1,38}[a-z0-9]$")
# As the template's scripts/init.py checks it.
ABBR_PATTERN = re.compile(r"^[a-z]{4,6}$")
# Whether a new app goes on Azure right after it is created. Its files are there either way.
AZURE = ("yes", "later")
AC_PATTERN = re.compile(r"\bAC(\d+)\b")
COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
NO_QUESTIONS = ("", "none", "none.", "n/a", "-")
REQUIRED_SECTIONS = ("Goal", "User stories", "Acceptance criteria", "Out of scope")
FIX_SECTIONS = ("Goal", "Acceptance criteria", "Out of scope")
QUALITY_SECTION = "Quality needs"
QUALITY_NEEDS = ("Performance", "Security", "Privacy", "Logging")
LAYER_SECTIONS = {"db": "Data model", "api": "API", "web": "Screens"}


class SpecError(Exception):
    """The spec cannot be built as written; the message says why."""


@dataclass(frozen=True)
class Spec:
    """A validated spec."""

    path: Path
    id: str
    title: str
    app: str
    layers: tuple[str, ...]
    criteria: tuple[str, ...]
    fingerprint: str
    type: str = "feature"
    abbr: str = ""
    azure: str = ""


def parse_front_matter(text: str) -> tuple[dict[str, str | list[str]], str]:
    """Split ``---`` front matter (``key: value`` and ``key: [a, b]``) from the body."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise SpecError("spec must start with '---' front matter")
    try:
        end = lines.index("---", 1)
    except ValueError as error:
        raise SpecError("front matter is not closed with '---'") from error
    fields: dict[str, str | list[str]] = {}
    for line in lines[1:end]:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        key, sep, value = line.partition(":")
        if not sep:
            raise SpecError(f"front matter line is not 'key: value': {line!r}")
        fields[key.strip()] = _parse_value(value.strip())
    return fields, "\n".join(lines[end + 1 :])


def _parse_value(value: str) -> str | list[str]:
    if value.startswith("[") and value.endswith("]"):
        return [item.strip().strip("'\"") for item in value[1:-1].split(",") if item.strip()]
    return value.strip("'\"")


def goal(path: Path) -> str:
    """The spec's own words for why this exists, without its comments."""
    _, body = parse_front_matter(path.read_text(encoding="utf-8"))
    return COMMENT.sub("", sections(body).get("Goal", "")).strip()


def sections(body: str) -> dict[str, str]:
    """Map each ``## heading`` to the text under it."""
    found: dict[str, str] = {}
    current: str | None = None
    for line in body.splitlines():
        if line.startswith("## "):
            current = line[3:].strip()
            found[current] = ""
        elif current is not None:
            found[current] += line + "\n"
    return found


def answer(text: str, label: str) -> str:
    """What a ``- Label: answer`` line in a section says, or ''."""
    match = re.search(rf"^[-*][ \t]*{label}:[ \t]*(.*)$", text, re.IGNORECASE | re.MULTILINE)
    return match.group(1).strip() if match else ""


def check_quality_needs(path: Path) -> None:
    """A feature says what it needs beyond the template's standards, or 'none'."""
    _, body = parse_front_matter(path.read_text(encoding="utf-8"))
    text = COMMENT.sub("", sections(body).get(QUALITY_SECTION, ""))
    missing = [need for need in QUALITY_NEEDS if not answer(text, need)]
    if missing:
        raise SpecError(
            f"'{QUALITY_SECTION}' needs one line each for: {', '.join(missing)}. "
            "Ask the user, or write 'none' if they say so"
        )


def validate_layers(value: object) -> tuple[str, ...]:
    """Check the layers field: a non-empty subset of db/api/web; web+db needs api."""
    if not isinstance(value, list) or not value:
        raise SpecError("'layers' must be a non-empty list, e.g. [db, api, web]")
    unknown = set(value) - set(LAYERS)
    if unknown:
        raise SpecError(f"unknown layers: {', '.join(sorted(unknown))}")
    if {"web", "db"} <= set(value) and "api" not in value:
        raise SpecError("layers web + db need api: the browser reaches data via /api")
    return tuple(layer for layer in LAYERS if layer in value)


def acceptance_criteria(text: str) -> tuple[str, ...]:
    """The AC ids in the section, which must be AC1, AC2, ... without gaps."""
    numbers = [int(n) for n in AC_PATTERN.findall(text)]
    unique = list(dict.fromkeys(numbers))
    if not unique:
        raise SpecError("'Acceptance criteria' has no numbered criteria (AC1, AC2, ...)")
    if sorted(unique) != list(range(1, len(unique) + 1)):
        raise SpecError(f"acceptance criteria must be numbered AC1..ACn, found {unique}")
    return tuple(f"AC{n}" for n in sorted(unique))


def _required(fields: dict[str, str | list[str]], key: str) -> str:
    value = fields.get(key)
    if not isinstance(value, str) or not value:
        raise SpecError(f"front matter needs '{key}'")
    return value


def load(path: Path) -> Spec:
    """Read and validate an approved spec; raise SpecError naming the first problem."""
    text = path.read_text(encoding="utf-8")
    fields, body = parse_front_matter(text)
    if _required(fields, "status").lower() != "approved":
        raise SpecError("spec is not approved: set 'status: approved' after review")
    check_no_open_questions(sections(body).get("Open questions", ""))
    return _validate(path, text, fields, body)


def load_draft(path: Path) -> Spec:
    """Validate a spec's structure whatever its status; open questions are allowed."""
    text = path.read_text(encoding="utf-8")
    fields, body = parse_front_matter(text)
    return _validate(path, text, fields, body)


def open_questions(path: Path) -> str:
    """The text left in a spec's Open questions section, without comments."""
    _, body = parse_front_matter(path.read_text(encoding="utf-8"))
    remaining = COMMENT.sub("", sections(body).get("Open questions", "")).strip()
    return "" if remaining.lower() in NO_QUESTIONS else remaining


def _type(fields: dict[str, str | list[str]]) -> str:
    """'feature' (the default), or 'fix' for a small change that needs no plan."""
    value = fields.get("type", "feature")
    if not isinstance(value, str) or value not in TYPES:
        raise SpecError(f"'type' must be one of: {', '.join(TYPES)}")
    return value


def _needed_sections(type_: str, layers: tuple[str, ...]) -> list[str]:
    if type_ == "fix":
        return list(FIX_SECTIONS)
    return [*REQUIRED_SECTIONS, *(LAYER_SECTIONS[layer] for layer in layers)]


def _validate(path: Path, text: str, fields: dict[str, str | list[str]], body: str) -> Spec:
    spec_id = _required(fields, "id")
    if not ID_PATTERN.match(spec_id):
        raise SpecError("'id' must look like 0001-short-name")
    app = _required(fields, "app")
    if not APP_PATTERN.match(app):
        raise SpecError("'app' must be 3-40 chars of a-z, 0-9 and '-'")
    layers = validate_layers(fields.get("layers"))
    found = sections(body)
    type_ = _type(fields)
    missing = [name for name in _needed_sections(type_, layers) if not found.get(name, "").strip()]
    if missing:
        raise SpecError(f"missing or empty sections: {', '.join(missing)}")
    return Spec(
        path=path,
        id=spec_id,
        title=_required(fields, "title"),
        app=app,
        layers=layers,
        criteria=acceptance_criteria(found["Acceptance criteria"]),
        fingerprint=fingerprint(text),
        type=type_,
        abbr=_abbr(fields),
        azure=_azure(fields),
    )


def _abbr(fields: dict[str, str | list[str]]) -> str:
    """The app's abbreviation, or '' where the spec gives none."""
    value = fields.get("abbr", "")
    if value and not (isinstance(value, str) and ABBR_PATTERN.match(value)):
        raise SpecError("'abbr' must be 4 to 6 lowercase letters, e.g. invp for invoice-portal")
    return str(value) if value else ""


def _azure(fields: dict[str, str | list[str]]) -> str:
    """'yes' or 'later', or '' where the spec does not say."""
    value = fields.get("azure", "")
    if value and value not in AZURE:
        raise SpecError(f"'azure' must be one of: {', '.join(AZURE)}")
    return str(value) if value else ""


def check_new_app(spec: Spec) -> None:
    """What only a new app's spec has to say: its abbreviation, and when it goes on Azure."""
    if not spec.abbr:
        raise SpecError(
            "a new app needs 'abbr' in the front matter: 4 to 6 lowercase letters that start "
            "its names in Azure and Application Insights. Ask the user for it"
        )
    if not spec.azure:
        raise SpecError(
            "a new app needs 'azure' in the front matter: 'yes' to put it on Azure once it is "
            "created, or 'later'. Ask the user"
        )


def check_no_open_questions(text: str) -> None:
    """An approved spec has settled everything: its Open questions section is empty."""
    remaining = COMMENT.sub("", text).strip()
    if remaining.lower() not in NO_QUESTIONS:
        raise SpecError(
            "spec is approved but 'Open questions' is not empty; settle them in EGM, "
            f"clear the section, then approve again:\n{remaining}"
        )


def fingerprint(text: str) -> str:
    """Hash of the approved text; any later edit invalidates the approval."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
