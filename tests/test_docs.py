"""The README and docs must name what exists: commands, modules, links and anchors."""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PAGES = ["README.md", "docs/layout.md", "docs/benchmarks.md"]


def anchors(page: Path) -> set[str]:
    headings = re.findall(r"(?m)^#+ (.+)$", page.read_text(encoding="utf-8"))
    return {re.sub(r"[^\w -]", "", h).strip().lower().replace(" ", "-") for h in headings}


@pytest.mark.parametrize("page", PAGES)
def test_links_lead_somewhere(page: str) -> None:
    source = ROOT / page
    for link in re.findall(r"\]\(([^)\s]+)\)", source.read_text(encoding="utf-8")):
        if link.startswith("http"):
            continue
        name, _, anchor = link.partition("#")
        target = source.parent / name if name else source
        assert target.exists(), f"{page} links to {link}"
        assert not anchor or anchor in anchors(target), f"{page} links to {link}"


def test_every_command_is_in_the_readme() -> None:
    install = (ROOT / "README.md").read_text(encoding="utf-8").partition("## Use")[0]
    for skill in (ROOT / "plugin/skills").iterdir():
        assert f"`/factory:{skill.name}`" in install


def test_every_module_is_in_the_layout() -> None:
    listed = set(re.findall(r"(?m)^\| `(\w+)` \|", (ROOT / "docs/layout.md").read_text()))
    modules = {path.stem for path in (ROOT / "plugin/factory").glob("*.py")} - {"__init__"}
    assert listed == modules
