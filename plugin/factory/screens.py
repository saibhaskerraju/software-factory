"""How a spec says what its screens look like: its source, its pictures and its links.

The front matter names the source. The "Screens" section then has, per screen, a
``- Picture: screens/01-list.png`` or ``- Figma: https://www.figma.com/...`` line.
"""

import re
from pathlib import Path

from factory import spec as spec_mod

SOURCES = ("none", "local", "figma")
FOLDER = "screens"
IMAGES = (".png", ".jpg", ".jpeg", ".webp")
PICTURE = re.compile(r"^[ \t]*[-*][ \t]*Picture:[ \t]*(.*)$", re.IGNORECASE | re.MULTILINE)
FIGMA = re.compile(r"^[ \t]*[-*][ \t]*Figma:[ \t]*https://\S*figma\.com/\S+", re.M | re.I)


def check_source(path: Path) -> None:
    """A feature with screens says where their designs are, so nobody forgets to ask."""
    fields, _ = spec_mod.parse_front_matter(path.read_text(encoding="utf-8"))
    if "screens" not in fields:
        raise spec_mod.SpecError(
            "front matter needs 'screens: none', 'screens: local' or 'screens: figma'. Ask the "
            "user whether they have designs for the screens"
        )


def check(path: Path) -> None:
    """The designs an approved spec names are there. Specs from before this have no source."""
    fields, body = spec_mod.parse_front_matter(path.read_text(encoding="utf-8"))
    source = fields.get("screens")
    if source is None:
        return
    if source not in SOURCES:
        raise spec_mod.SpecError(f"'screens' must be one of: {', '.join(SOURCES)}")
    text = spec_mod.COMMENT.sub("", spec_mod.sections(body).get("Screens", ""))
    named = [name.strip().strip("`") for name in PICTURE.findall(text)]
    if source == "local" and not named:
        raise spec_mod.SpecError(
            "'screens: local' needs a '- Picture: screens/<name>.png' line in 'Screens'"
        )
    if source == "figma" and not FIGMA.search(text):
        raise spec_mod.SpecError(
            "'screens: figma' needs a '- Figma: <frame link>' line in 'Screens'"
        )
    have = {f"{FOLDER}/{picture.name}" for picture in pictures(path.parent)}
    if missing := [name for name in named if name not in have]:
        raise spec_mod.SpecError(
            f"'Screens' names pictures that are not in {path.parent.as_posix()}/{FOLDER}/: "
            f"{', '.join(missing)}. Add them, or remove their 'Picture' lines"
        )


def pictures(spec_folder: Path) -> list[Path]:
    """The pictures filed with a spec, in name order."""
    return images(spec_folder / FOLDER)


def images(folder: Path) -> list[Path]:
    """The images directly inside a folder, in name order; none when it does not exist."""
    return sorted(path for path in folder.glob("*") if path.suffix.lower() in IMAGES)
