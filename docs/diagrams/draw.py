"""Draw the README's factory-floor and job-flow pictures from the factory's own code.

Run ``python3 docs/diagrams/draw.py`` after changing stages, reviewers, agent
models or loop limits; ``tests/test_diagrams.py`` fails while the SVGs are stale.
Every stage, agent, model and limit below is read from ``plugin/``, not typed in.
"""

import importlib
import math
import re
import sys
from dataclasses import dataclass
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLUGIN = HERE.parent.parent / "plugin"
sys.path.insert(0, str(PLUGIN))

config = importlib.import_module("factory.config")
paths = importlib.import_module("factory.paths")
routing = importlib.import_module("factory.routing")

LAYERS = ("db", "api", "web")
FONT = "ui-sans-serif, -apple-system, 'Segoe UI', Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
INK, MUTED, PAPER = "#0f172a", "#475569", "#f8f9fc"
# (top, left face, right face) for each kind of part.
AGENT = ("#c7d2fe", "#6366f1", "#4f46e5")
CODE = ("#99f6e4", "#14b8a6", "#0f766e")
PERSON = ("#fde68a", "#f59e0b", "#d97706")
SLATE = ("#e2e8f0", "#94a3b8", "#64748b")
FLOOR = ("#eef0f7", "#d8dbe8", "#c7cbdc")
BELT = ("#94a3b8", "#64748b", "#475569")
CRATE = ("#ffffff", "#e2e8f0", "#cbd5e1")
FAIL, OK = "#dc2626", "#0f766e"


def model_of(agent: str) -> str:
    """The model an agent runs on, from its front matter."""
    text = (PLUGIN / "agents" / f"{agent}.md").read_text(encoding="utf-8")
    found = re.search(r"^model:\s*(\S+)", text, re.MULTILINE)
    return found.group(1) if found else "inherit"


def who(stage: str) -> str:
    """'agent · model' for an agent stage; factoryctl for the stages code runs."""
    if stage in ("gate", "finish"):
        return "factoryctl · no model"
    if stage == "review":
        models = {model_of(r) for r in routing.reviewers(LAYERS)}
        return f"{len(routing.reviewers(LAYERS))} reviewers · {'/'.join(sorted(models))}"
    agent = routing.agent_for(stage)
    return f"{agent} · {model_of(agent)}"


def text(x: float, y: float, words: str, size: int = 14, **attrs: str) -> str:
    """One line of text; attrs become SVG attributes (fill, weight, anchor...)."""
    extra = "".join(f' {k.replace("_", "-")}="{v}"' for k, v in attrs.items())
    family = MONO if attrs.pop("mono", None) else FONT
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-family="{family}" font-size="{size}"'
        f"{extra}>{escape(words)}</text>"
    )


def width_of(words: str, size: int) -> float:
    """A safe estimate of a line's width in a sans-serif font."""
    return len(words) * size * 0.56


def svg(width: float, height: float, body: list[str], title: str) -> str:
    """A complete SVG on its own light card, so it reads in dark mode too."""
    return "\n".join(
        [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:.0f} {height:.0f}"'
            f' width="{width:.0f}" height="{height:.0f}" role="img">',
            f"<title>{escape(title)}</title>",
            '<defs><pattern id="dots" width="22" height="22" patternUnits="userSpaceOnUse">'
            '<circle cx="2" cy="2" r="1.1" fill="#d5d9e6"/></pattern>'
            f'<marker id="head" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7"'
            f' markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z"'
            f' fill="{MUTED}"/></marker>'
            f'<marker id="fail" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7"'
            f' markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z"'
            f' fill="{FAIL}"/></marker>'
            f'<marker id="ok" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7"'
            f' markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z"'
            f' fill="{OK}"/></marker></defs>',
            f'<rect width="{width:.0f}" height="{height:.0f}" rx="18" fill="{PAPER}"/>',
            f'<rect width="{width:.0f}" height="{height:.0f}" rx="18" fill="url(#dots)"/>',
            *body,
            "</svg>",
            "",
        ]
    )


def legend(x: float, y: float) -> list[str]:
    """The three colours: agents, code, a person."""
    rows = [
        (AGENT[1], "agent · a model call"),
        (CODE[1], "factory code · decides, no model"),
        (PERSON[1], "you · approve, answer, merge"),
    ]
    out = []
    for i, (colour, words) in enumerate(rows):
        out.append(
            f'<rect x="{x}" y="{y + i * 24 - 11}" width="14" height="14" rx="3" fill="{colour}"/>'
        )
        out.append(text(x + 22, y + i * 24, words, 14, fill=INK))
    return out


# ----------------------------------------------------------------- factory floor

UNIT = 40.0
COS, SIN = math.cos(math.radians(30)) * UNIT, 0.5 * UNIT


@dataclass(frozen=True)
class Box:
    """A box on the floor: corner (x, y, z), size (dx, dy, dz), face colours."""

    x: float
    y: float
    z: float
    dx: float
    dy: float
    dz: float
    faces: tuple[str, str, str]

    def depth(self) -> float:
        """Farther boxes are drawn first."""
        return self.x + self.dx / 2 + self.y + self.dy / 2 + self.z * 0.01


def project(x: float, y: float, z: float) -> tuple[float, float]:
    """Isometric screen position of a floor point (before the canvas offset)."""
    return (x - y) * COS, (x + y) * SIN - z * UNIT


def polygon(points: list[tuple[float, float, float]], fill: str, offset: tuple) -> str:
    """A filled face, projected."""
    ox, oy = offset
    coords = " ".join(f"{px + ox:.1f},{py + oy:.1f}" for px, py in (project(*p) for p in points))
    return (
        f'<polygon points="{coords}" fill="{fill}" stroke="{INK}" stroke-opacity="0.18"'
        ' stroke-width="1" stroke-linejoin="round"/>'
    )


def draw_box(box: Box, offset: tuple) -> list[str]:
    """The three faces a viewer sees: top, front-left (+y), front-right (+x)."""
    x0, y0, z0, x1, y1, z1 = box.x, box.y, box.z, box.x + box.dx, box.y + box.dy, box.z + box.dz
    top, left, right = box.faces
    return [
        polygon([(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)], left, offset),
        polygon([(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], right, offset),
        polygon([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], top, offset),
    ]


@dataclass(frozen=True)
class Plaque:
    """A label for a part: above it at a fixed height, or hanging below it."""

    x: float
    y: float
    top: float
    title: str
    lines: tuple[str, ...]
    colour: str
    below: bool = False


PLAQUE_Z = 3.0
TITLE_SIZE, LINE_SIZE = 17, 13.5


def plaque_size(plaque: Plaque) -> tuple[float, float]:
    """Width and height of a plaque's card."""
    widths = [width_of(plaque.title, TITLE_SIZE) * 1.05]
    widths += [width_of(line, LINE_SIZE) for line in plaque.lines]
    return max(widths) + 26, 28 + 18 * len(plaque.lines)


def draw_plaque(plaque: Plaque, offset: tuple) -> list[str]:
    """A rounded card with a leader line to its part."""
    w, h = plaque_size(plaque)
    ax, ay = project(plaque.x, plaque.y, 0 if plaque.below else plaque.top)
    if plaque.below:
        ax, ay = project(plaque.x, plaque.y + 0.6, 0)
        card_y = ay + offset[1] + 26
        lead = (ay + offset[1], card_y)
    else:
        _, label_y = project(plaque.x, plaque.y, PLAQUE_Z)
        card_y = label_y + offset[1] - h
        lead = (ay + offset[1], card_y + h)
    cx, left = ax + offset[0], ax + offset[0] - w / 2
    out = [
        f'<line x1="{cx:.1f}" y1="{lead[0]:.1f}" x2="{cx:.1f}" y2="{lead[1]:.1f}"'
        f' stroke="{plaque.colour}" stroke-width="1.6"/>',
        f'<circle cx="{cx:.1f}" cy="{lead[0]:.1f}" r="3" fill="{plaque.colour}"/>',
        f'<rect x="{left:.1f}" y="{card_y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="9"'
        f' fill="#ffffff" stroke="{plaque.colour}" stroke-width="1.6"/>',
        f'<rect x="{left:.1f}" y="{card_y:.1f}" width="6" height="{h:.1f}" rx="3"'
        f' fill="{plaque.colour}"/>',
        text(left + 15, card_y + 21, plaque.title, TITLE_SIZE, fill=INK, font_weight="700"),
    ]
    for i, line in enumerate(plaque.lines):
        out.append(text(left + 15, card_y + 40 + i * 18, line, LINE_SIZE, fill=MUTED))
    return out


def floor_arrow(
    points: list[tuple[float, float]], colour: str, marker: str, offset: tuple, dashed: bool = True
) -> str:
    """An arrow painted on the floor."""
    projected = (project(x, y, 0.02) for x, y in points)
    coords = " ".join(f"{px + offset[0]:.1f},{py + offset[1]:.1f}" for px, py in projected)
    dash = ' stroke-dasharray="8 6"' if dashed else ""
    return (
        f'<polyline points="{coords}" fill="none" stroke="{colour}" stroke-width="3"'
        f'{dash} marker-end="url(#{marker})"/>'
    )


def floor_label(
    x: float, y: float, words: str, colour: str, offset: tuple, anchor: str = "start"
) -> str:
    """A small label beside a floor arrow."""
    px, py = project(x, y, 0)
    return text(
        px + offset[0],
        py + offset[1],
        words,
        13,
        fill=colour,
        font_weight="700",
        text_anchor=anchor,
    )


STEP, ROW_GAP, TURN, YOU_X = 3.0, 6.0, 2.5, 2.5


@dataclass(frozen=True)
class Spot:
    """Where a stage stands: its x and y on the floor, and its number in the job."""

    x: float
    y: float
    number: int


def line_spots() -> dict[str, Spot]:
    """Build stages on the back row, left to right; the gate onward on the front row, back."""
    stages = routing.stages(LAYERS)
    split = stages.index("gate")
    spots = {s: Spot(STEP * (i + 1), 0.0, i + 1) for i, s in enumerate(stages[:split])}
    turn = STEP * split + TURN
    for i, stage in enumerate(stages[split:]):
        spots[stage] = Spot(turn - TURN - STEP * i, ROW_GAP, split + i + 1)
    return spots


def turn_x() -> float:
    """Where the belt turns from the back row to the front row."""
    return STEP * routing.stages(LAYERS).index("gate") + TURN


def truck_x(spots: dict[str, Spot]) -> float:
    """The truck waits one step past finish."""
    return spots["finish"].x - STEP - 0.5


def station_parts(stage: str, spot: Spot) -> list[Box]:
    """The machine at one stage: an arch for the gate, a box for the rest."""
    x, y = spot.x, spot.y
    if stage == "gate":
        return [
            Box(x - 0.3, y - 1.0, 0.15, 0.6, 0.35, 1.7, CODE),
            Box(x - 0.3, y + 0.65, 0.15, 0.6, 0.35, 1.7, CODE),
            Box(x - 0.3, y - 1.0, 1.85, 0.6, 2.0, 0.35, CODE),
        ]
    parts = [Box(x - 0.8, y - 0.8, 0.15, 1.6, 1.6, 1.0, faces_for(stage))]
    if stage == "review":
        count = len(routing.reviewers(LAYERS))
        parts += [
            Box(x - 0.6 + i * 0.5, y - 0.2, 1.15, 0.32, 0.32, 0.32, AGENT) for i in range(count)
        ]
    return parts


def stage_top(stage: str) -> float:
    """Height of a station's highest face, for its plaque's leader line."""
    return {"gate": 2.2, "review": 1.47}.get(stage, 1.15)


def stage_plaques(spots: dict[str, Spot]) -> list[Plaque]:
    """One plaque per stage: its number, its name and who works it."""
    return [
        Plaque(
            spot.x,
            spot.y,
            stage_top(stage),
            f"{spot.number} · {stage}",
            (who(stage),),
            faces_for(stage)[2],
        )
        for stage, spot in spots.items()
    ]


def locked_examples() -> str:
    """A few of the locked paths, as folders, read from paths.LOCKED_GLOBS."""
    folders = [g.removesuffix("/*") for g in paths.LOCKED_GLOBS if g.endswith("/*")]
    return " · ".join(folders)


def side_parts(spots: dict[str, Spot]) -> tuple[list[Box], list[Plaque]]:
    """The dock, the truck, the guard, locked paths, the fix bay, retro and you."""
    gate, review, finish = spots["gate"], spots["review"], spots["finish"]
    fix_x, front = (gate.x + review.x) / 2, ROW_GAP + 2.6
    truck = truck_x(spots)
    boxes = [
        Box(-0.9, -0.9, 0.0, 1.8, 1.8, 0.35, PERSON),
        Box(-0.55, -0.6, 0.35, 1.1, 1.2, 0.08, CRATE),
        Box(truck - 0.5, ROW_GAP - 0.7, 0.3, 2.0, 1.4, 1.3, CRATE),
        Box(truck - 1.45, ROW_GAP - 0.7, 0.3, 0.9, 1.4, 0.95, SLATE),
        Box(-0.5, -4.5, 0.0, 1.0, 1.0, 1.5, CODE),
        Box(2.8, -4.6, 0.0, 1.4, 1.2, 1.0, SLATE),
        Box(fix_x - 1.25, front, 0.0, 1.1, 1.2, 0.9, AGENT),
        Box(fix_x + 0.15, front, 0.0, 1.1, 1.2, 0.9, AGENT),
        Box(finish.x - 0.5, front + 0.1, 0.0, 1.0, 1.0, 0.8, AGENT),
        Box(YOU_X - 1.0, front, 0.0, 2.0, 1.6, 1.2, PERSON),
    ]
    plaques = [
        Plaque(0, 0, 0.45, "approved spec", ("docs/specs/<id>/spec.md",), PERSON[2]),
        Plaque(truck + 0.3, ROW_GAP, 1.6, "pull request", ("opened, never merged",), PERSON[2]),
        Plaque(0, -4.0, 1.5, "guard hook", ("checks every tool call",), CODE[2]),
        Plaque(3.5, -4.0, 1.0, "locked paths", (locked_examples(),), SLATE[2]),
        Plaque(
            fix_x,
            front + 0.6,
            0.9,
            "fix bay",
            (
                "when the gate or a review fails",
                f"fix-tests · {who('fix-tests')}",
                f"fix · {who('fix')}",
            ),
            AGENT[2],
            True,
        ),
        Plaque(
            finish.x,
            front + 0.6,
            0.8,
            "retro",
            (f"retro · {model_of('retro')}", "after fixes or a person", "lessons for later briefs"),
            AGENT[2],
            True,
        ),
        Plaque(
            YOU_X,
            front + 0.8,
            1.2,
            "you",
            ("approve the spec · answer a block", "review and merge the PR"),
            PERSON[2],
            True,
        ),
    ]
    return boxes, plaques


def frange(start: float, stop: float, step: float) -> list[float]:
    """Evenly spaced floats from start up to stop."""
    count = int((stop - start) / step) + 1
    return [round(start + i * step, 3) for i in range(count)]


def belt(spots: dict[str, Spot]) -> list[Box]:
    """The conveyor: along the back row, across the turn, back along the front row."""
    turn = turn_x()
    back = [Box(x, -0.45, 0.0, 0.48, 0.9, 0.15, BELT) for x in frange(0.9, turn, 0.5)]
    across = [
        Box(turn - 0.45, y, 0.0, 0.9, 0.48, 0.15, BELT) for y in frange(0.5, ROW_GAP - 1, 0.5)
    ]
    front = [
        Box(x, ROW_GAP - 0.45, 0.0, 0.48, 0.9, 0.15, BELT)
        for x in frange(truck_x(spots) + 1.6, turn, 0.5)
    ]
    return back + across + front


def crates(spots: dict[str, Spot]) -> list[Box]:
    """Jobs on the belt: one between tests and build:db, one on the turn."""
    x = (spots["tests"].x + spots["build:db"].x) / 2
    return [
        Box(x - 0.35, -0.35, 0.15, 0.7, 0.7, 0.55, CRATE),
        Box(turn_x() - 0.35, ROW_GAP / 2 - 0.35, 0.15, 0.7, 0.7, 0.55, CRATE),
    ]


def floor_arrows(spots: dict[str, Spot], offset: tuple) -> list[str]:
    """Failures go to the fix bay, fixed work goes back through the gate, retro may follow."""
    gate, review, finish = spots["gate"], spots["review"], spots["finish"]
    fix_x, front = (gate.x + review.x) / 2, ROW_GAP + 2.5
    return [
        floor_arrow([(review.x + 0.2, ROW_GAP + 0.95), (fix_x - 0.9, front)], FAIL, "fail", offset),
        floor_arrow([(gate.x - 0.3, ROW_GAP + 1.1), (fix_x + 0.8, front)], FAIL, "fail", offset),
        floor_arrow(
            [(fix_x + 1.4, front), (gate.x + 0.4, ROW_GAP + 1.15)], OK, "ok", offset, False
        ),
        floor_arrow([(finish.x, ROW_GAP + 1.0), (finish.x, front)], MUTED, "head", offset),
        floor_label(gate.x + 0.9, ROW_GAP + 1.9, "retry", OK, offset),
    ]


def lamps(spots: dict[str, Spot], offset: tuple) -> list[str]:
    """The gate's two lights: red for fail, green for pass."""
    gate, out = spots["gate"], []
    for dy, colour in ((-0.4, FAIL), (0.4, "#16a34a")):
        px, py = project(gate.x + 0.3, gate.y + dy, 2.02)
        out.append(
            f'<circle cx="{px + offset[0]:.1f}" cy="{py + offset[1]:.1f}" r="6"'
            f' fill="{colour}" stroke="#ffffff" stroke-width="1.5"/>'
        )
    return out


def wheels(spots: dict[str, Spot], offset: tuple) -> list[str]:
    """The truck's wheels, on its near side."""
    truck, out = truck_x(spots), []
    for x in (truck - 1.0, truck + 0.1, truck + 1.1):
        px, py = project(x, ROW_GAP + 0.75, 0.25)
        out.append(
            f'<ellipse cx="{px + offset[0]:.1f}" cy="{py + offset[1]:.1f}" rx="10" ry="7"'
            f' fill="{INK}"/>'
        )
    return out


def factory_floor() -> str:
    """The hero picture: the job's line from approved spec to pull request."""
    spots = line_spots()
    floor = Box(-2.2, -5.0, -0.5, turn_x() + 4.0, ROW_GAP + 11.4, 0.5, FLOOR)
    x0, _ = project(floor.x, floor.y + floor.dy, 0)
    x1, _ = project(floor.x + floor.dx, floor.y, 0)
    _, y0 = project(floor.x, floor.y, 0)
    _, y1 = project(floor.x + floor.dx, floor.y + floor.dy, floor.z)
    offset = (40 - x0, 300 - y0)
    boxes, plaques = side_parts(spots)
    parts = boxes + belt(spots) + crates(spots)
    for stage, spot in spots.items():
        parts += station_parts(stage, spot)
    body = draw_box(floor, offset) + floor_arrows(spots, offset)
    for box in sorted(parts, key=Box.depth):
        body += draw_box(box, offset)
    body += lamps(spots, offset) + wheels(spots, offset)
    for plaque in sorted(stage_plaques(spots) + plaques, key=lambda p: p.x + p.y):
        body += draw_plaque(plaque, offset)
    body += [
        text(40, 62, "The factory floor", 34, fill=INK, font_weight="800"),
        text(
            40,
            96,
            "A job follows the numbers. Agents work the stations; factoryctl checks "
            "each one before the job moves on.",
            17,
            fill=MUTED,
        ),
        *legend(40, 140),
    ]
    return svg(
        x1 - x0 + 80,
        y1 + offset[1] + 30,
        body,
        "The factory floor: an approved spec "
        "moves through plan, tests, three build stages, the gate, review and finish to "
        "a pull request.",
    )


# --------------------------------------------------------------------- job flow

BOX_W, BOX_H, GAP = 128, 66, 22
ROW, LEFT = 350, 40
STEP_Y, STEP_H, STEP_GAP = 150, 110, 30
LANE = ROW - 52
CHIP = "#1e293b"
# Steps before a job: (title, command lines, what it leaves, colour). EGM is a
# separate plugin, so its commands are written here; the factory's come from its skills.
BEFORE = [
    ("1 · shape the idea", ["/egm:egm-brainstorm", "<idea>"], "→ concepts_brief.md", AGENT),
    ("2 · write the design", ["/egm:egm-draft"], "→ the design doc", AGENT),
    (
        "3 · review it",
        ["/egm:egm-review <doc>", "/egm:egm-resolve"],
        "until no blocking findings",
        AGENT,
    ),
    ("4 · make the spec", ["/factory:spec", "<design doc>"], "→ spec.md · status: draft", AGENT),
    (
        "5 · approve it yourself",
        ["status: approved", "git commit"],
        "Claude can't write this",
        PERSON,
    ),
    (
        "6 · new app only",
        ["/factory:new", "inbox/<app>/<id>/spec.md"],
        "→ repo · docs/specs/<id>/",
        CODE,
    ),
]


def stage_box(
    x: float, y: float, title: str, sub: str, faces: tuple[str, str, str], w: float = BOX_W
) -> list[str]:
    """A flat stage card with a coloured top band."""
    return [
        f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{BOX_H}" rx="10"'
        f' fill="#ffffff" stroke="{faces[2]}" stroke-width="1.6"/>',
        f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="6" rx="3" fill="{faces[1]}"/>',
        text(x + w / 2, y + 30, title, 16, fill=INK, font_weight="700", text_anchor="middle"),
        text(x + w / 2, y + 50, sub, 11.5, fill=MUTED, text_anchor="middle"),
    ]


def arrow(
    points: list[tuple[float, float]],
    colour: str = MUTED,
    marker: str = "head",
    dashed: bool = False,
) -> str:
    """A line with an arrowhead at its end."""
    coords = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
    dash = ' stroke-dasharray="6 5"' if dashed else ""
    return (
        f'<polyline points="{coords}" fill="none" stroke="{colour}" stroke-width="2"{dash}'
        f' marker-end="url(#{marker})"/>'
    )


def faces_for(stage: str) -> tuple[str, str, str]:
    """Code's colour for the stages factoryctl runs, the agents' for the rest."""
    return CODE if stage in ("gate", "finish") else AGENT


def main_row(stages: list[str]) -> tuple[list[str], dict[str, float]]:
    """The forward path, left to right, with an arrow between each pair."""
    body, xs = [], {}
    for i, stage in enumerate(stages):
        x = LEFT + i * (BOX_W + GAP)
        xs[stage] = x
        body += stage_box(x, ROW, stage, who(stage), faces_for(stage))
        if i:
            body.append(arrow([(x - GAP + 1, ROW + BOX_H / 2), (x - 2, ROW + BOX_H / 2)]))
    return body, xs


def chip(x: float, y: float, words: str, size: float = 12) -> list[str]:
    """A command, white on dark, as it is typed."""
    w = len(words) * size * 0.62 + 16
    return [
        f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{size + 12:.1f}" rx="6"'
        f' fill="{CHIP}"/>',
        text(x + 8, y + size + 3, words, size, fill="#ffffff", mono="1"),
    ]


def step_card(x: float, w: float, step: tuple) -> list[str]:
    """One step before a job: what it is, the command to type, what it leaves."""
    title, lines, note, faces = step
    y = STEP_Y
    body = [
        f'<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="{STEP_H}" rx="10"'
        f' fill="#ffffff" stroke="{faces[2]}" stroke-width="1.6"/>',
        f'<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="6" rx="3" fill="{faces[1]}"/>',
        text(x + 12, y + 28, title, 14, fill=INK, font_weight="700"),
        f'<rect x="{x + 10:.1f}" y="{y + 38}" width="{w - 20:.1f}" height="{10 + 17 * len(lines)}"'
        f' rx="6" fill="{CHIP}"/>',
        text(x + 12, y + STEP_H - 12, note, 11.5, fill=MUTED),
    ]
    for i, line in enumerate(lines):
        body.append(text(x + 18, y + 55 + 17 * i, line, 11.5, fill="#ffffff", mono="1"))
    return body


def before_job(width: float) -> tuple[list[str], list[float]]:
    """Steps 1-6, left to right; returns the drawing and each card's centre."""
    w = (width - 2 * LEFT - STEP_GAP * (len(BEFORE) - 1)) / len(BEFORE)
    body = [
        text(
            LEFT,
            STEP_Y - 16,
            "Before the job: type each command in a Claude Code session",
            15,
            fill=INK,
            font_weight="700",
        ),
        text(
            LEFT + 468,
            STEP_Y - 16,
            "(this repo for a new app, the app's repo for a feature)",
            13,
            fill=MUTED,
        ),
    ]
    centres = []
    for i, step in enumerate(BEFORE):
        x = LEFT + i * (w + STEP_GAP)
        centres.append(x + w / 2)
        body += step_card(x, w, step)
        if i:
            y = STEP_Y + STEP_H / 2
            body.append(arrow([(x - STEP_GAP + 1, y), (x - 2, y)]))
    return body, centres


def into_job(centres: list[float], plan: float) -> list[str]:
    """Step 7: /factory:run in the app repo, after step 5 (feature) or 6 (new app)."""
    top, plan_c = STEP_Y + STEP_H, plan + BOX_W / 2
    approve, new = centres[-2], centres[-1]
    return [
        arrow([(new, top), (new, LANE), (plan_c, LANE), (plan_c, ROW - 2)]),
        f'<line x1="{approve:.1f}" y1="{top}" x2="{approve:.1f}" y2="{LANE}" stroke="{MUTED}"'
        ' stroke-width="2" stroke-dasharray="6 5"/>',
        text(approve - 8, top + 22, "existing app: skip 6", 12, fill=MUTED, text_anchor="end"),
        text(new + 8, top + 22, "in the new repo", 12, fill=MUTED),
        f'<rect x="{plan_c + 22:.1f}" y="{LANE - 13}" width="72" height="26" rx="6"'
        f' fill="#ffffff" stroke="{MUTED}"/>',
        text(plan_c + 32, LANE + 5, "7 · build", 13, fill=INK, font_weight="700"),
        *chip(plan_c + 100, LANE - 13, "/factory:run docs/specs/<id>/spec.md", 13),
    ]


def ends(xs: dict[str, float]) -> list[str]:
    """The pull request that finish opens, and the retro after it."""
    finish = xs["finish"]
    pr = finish + BOX_W + GAP
    retro_y = ROW + 190
    return [
        *stage_box(pr, ROW, "pull request", "git push · gh pr create", PERSON),
        arrow([(finish + BOX_W + 1, ROW + BOX_H / 2), (pr - 2, ROW + BOX_H / 2)]),
        text(pr, ROW + BOX_H + 24, "8 · you review", 14, fill=PERSON[2], font_weight="700"),
        text(pr, ROW + BOX_H + 42, "and merge it", 14, fill=PERSON[2], font_weight="700"),
        *stage_box(finish, retro_y, "retro", f"retro · {model_of('retro')}", AGENT),
        arrow([(finish + BOX_W / 2, ROW + BOX_H), (finish + BOX_W / 2, retro_y - 2)], dashed=True),
        text(finish + BOX_W / 2 + 8, ROW + BOX_H + 78, "if fixes", 12, fill=MUTED),
        text(finish + BOX_W / 2 + 8, ROW + BOX_H + 94, "or a person", 12, fill=MUTED),
    ]


def fix_loop(xs: dict[str, float]) -> list[str]:
    """Gate and review failures run fix-tests (when a test is at fault), then fix, then gate."""
    gate, review = xs["gate"], xs["review"]
    fix_y = ROW + 190
    bus_y = ROW + BOX_H + 50
    fix_tests_x, fix_x = xs["build:api"], xs["build:web"]
    gate_c, review_c = gate + BOX_W / 2, review + BOX_W / 2
    return [
        f'<line x1="{gate_c + 18:.1f}" y1="{ROW + BOX_H:.1f}" x2="{gate_c + 18:.1f}"'
        f' y2="{bus_y:.1f}" stroke="{FAIL}" stroke-width="2"/>',
        arrow(
            [
                (review_c, ROW + BOX_H),
                (review_c, bus_y),
                (fix_x + BOX_W * 0.7, bus_y),
                (fix_x + BOX_W * 0.7, fix_y - 2),
            ],
            FAIL,
            "fail",
        ),
        text(review_c + 8, ROW + BOX_H + 26, "a reviewer fails", 12, fill=FAIL),
        text(gate_c + 26, ROW + BOX_H + 26, "a check or scan fails", 12, fill=FAIL),
        arrow(
            [
                (fix_x + BOX_W * 0.7, bus_y),
                (fix_tests_x + BOX_W / 2, bus_y),
                (fix_tests_x + BOX_W / 2, fix_y - 2),
            ],
            FAIL,
            "fail",
            dashed=True,
        ),
        text(
            fix_tests_x + BOX_W / 2 + 8, bus_y + 20, "first, if a test is at fault", 12, fill=FAIL
        ),
        *stage_box(fix_tests_x, fix_y, "fix-tests", who("fix-tests"), AGENT),
        *stage_box(fix_x, fix_y, "fix", who("fix"), AGENT),
        arrow([(fix_tests_x + BOX_W + 1, fix_y + BOX_H / 2), (fix_x - 2, fix_y + BOX_H / 2)]),
        arrow(
            [
                (fix_x + BOX_W + 1, fix_y + BOX_H / 2),
                (gate_c - 18, fix_y + BOX_H / 2),
                (gate_c - 18, ROW + BOX_H + 2),
            ],
            OK,
            "ok",
        ),
        text(fix_x + BOX_W + 10, fix_y + BOX_H / 2 + 20, "back through the gate", 12, fill=OK),
    ]


def person_box(width: float) -> list[str]:
    """Where a job stops for a person, with the limits read from config."""
    app = config.AppConfig(name="app", layers=LAYERS)
    y = ROW + 310
    reasons = [
        "an agent replies BLOCKED, or factoryctl refuses its work twice",
        f"the gate fails the same way twice in a row, or {app.max_gate_failures} times",
        f"reviews still fail after {app.max_review_rounds} rounds",
        "the spec changes after approval: factoryctl reapprove restarts at plan",
        "any time: /factory:status lists the jobs here and what each one waits for",
    ]
    w = width - 2 * LEFT
    body = [
        f'<rect x="{LEFT}" y="{y}" width="{w:.0f}" height="{56 + 22 * len(reasons)}" rx="12"'
        f' fill="#fffbeb" stroke="{PERSON[2]}" stroke-width="1.6"/>',
        f'<rect x="{LEFT}" y="{y}" width="8" height="{56 + 22 * len(reasons)}" rx="4"'
        f' fill="{PERSON[1]}"/>',
        text(LEFT + 24, y + 30, "Blocked: the job waits for you", 17, fill=INK, font_weight="700"),
        text(
            LEFT + 300,
            y + 30,
            "/factory:resume <id> <answer>, then /factory:run <id>",
            13,
            fill=MUTED,
            mono="1",
        ),
    ]
    for i, reason in enumerate(reasons):
        body.append(text(LEFT + 24, y + 58 + 22 * i, f"• {reason}", 14, fill=INK))
    return body


def job_flow() -> str:
    """The commands from idea to pull request, every stage, the fix loop, the stops."""
    stages = routing.stages(LAYERS)
    body, xs = main_row(stages)
    width = xs["finish"] + 2 * (BOX_W + GAP) + LEFT - GAP
    steps, centres = before_job(width)
    body += steps + into_job(centres, xs["plan"])
    body += ends(xs) + fix_loop(xs) + person_box(width)
    body += [
        text(LEFT, 52, "From idea to pull request", 26, fill=INK, font_weight="800"),
        text(
            LEFT,
            80,
            "You type steps 1-7. In step 7 factoryctl decides every move; an agent's "
            "stage moves on only after factoryctl complete accepts its work.",
            15,
            fill=MUTED,
        ),
        *legend(width - 300, 40),
    ]
    height = ROW + 310 + 56 + 22 * 5 + 36
    return svg(
        width,
        height,
        body,
        "From idea to pull request: the EGM, spec, approve and new-app commands, then "
        "/factory:run through plan, tests, build for each layer, gate, review and finish, "
        "with the fix loop and the stops for a person.",
    )


DRAWINGS = {"factory-floor.svg": factory_floor, "job-flow.svg": job_flow}


def main() -> None:
    """Write every drawing beside this script."""
    for name, draw in DRAWINGS.items():
        (HERE / name).write_text(draw(), encoding="utf-8")
        print(f"wrote docs/diagrams/{name}")


if __name__ == "__main__":
    main()
