"""The factory floor: the README's hero picture and the live board's stage.

Every stage, agent, model and limit is read from the plugin, not typed in.
``docs/diagrams/draw.py`` writes it for the README; ``factoryctl board`` serves it
with anchors where the live board puts each job.
"""

import math
import re
from dataclasses import dataclass
from html import escape
from pathlib import Path

from factory import paths, routing

PLUGIN = Path(__file__).resolve().parent.parent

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


def text(x: float, y: float, words: str, size: float = 14, **attrs: str) -> str:
    """One line of text; attrs become SVG attributes (fill, weight, anchor...)."""
    extra = "".join(f' {k.replace("_", "-")}="{v}"' for k, v in attrs.items())
    family = MONO if attrs.pop("mono", None) else FONT
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-family="{family}" font-size="{size}"'
        f"{extra}>{escape(words)}</text>"
    )


def width_of(words: str, size: float) -> float:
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
            f' fill="{OK}"/></marker>'
            f'<marker id="person" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7"'
            f' markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z"'
            f' fill="{PERSON[2]}"/></marker></defs>',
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


def faces_for(stage: str) -> tuple[str, str, str]:
    """Code's colour for the stages factoryctl runs, the agents' for the rest."""
    return CODE if stage in ("gate", "finish") else AGENT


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
    """The first locked paths that are folders, read from paths.LOCKED_GLOBS: few enough to fit."""
    folders = [g.removesuffix("/*") for g in paths.LOCKED_GLOBS if g.endswith("/*")]
    return " · ".join(folders[:3])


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
        Plaque(0, -4.0, 1.5, "guard hook", ("checks edits, reads and commands",), CODE[2]),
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


def floor_box() -> Box:
    """The floor slab everything stands on."""
    return Box(-2.2, -5.0, -0.5, turn_x() + 4.0, ROW_GAP + 11.4, 0.5, FLOOR)


def canvas_offset() -> tuple[float, float]:
    """Where floor point (0, 0, 0) lands on the canvas, leaving room for the title."""
    floor = floor_box()
    x0, _ = project(floor.x, floor.y + floor.dy, 0)
    _, y0 = project(floor.x, floor.y, 0)
    return 40 - x0, 300 - y0


def canvas_size() -> tuple[float, float]:
    """Width and height of the picture."""
    floor, offset = floor_box(), canvas_offset()
    x0, _ = project(floor.x, floor.y + floor.dy, 0)
    x1, _ = project(floor.x + floor.dx, floor.y, 0)
    _, y1 = project(floor.x + floor.dx, floor.y + floor.dy, floor.z)
    return x1 - x0 + 80, y1 + offset[1] + 30


def factory_floor(live: bool = False) -> str:
    """The hero picture: the job's line from approved spec to pull request.

    live=True leaves out the painted crates and the title, and adds empty layers
    where the board draws: #under the machines, #live under the labels, #over all.
    """
    spots, offset = line_spots(), canvas_offset()
    boxes, plaques = side_parts(spots)
    parts = boxes + belt(spots) + ([] if live else crates(spots))
    for stage, spot in spots.items():
        parts += station_parts(stage, spot)
    body = draw_box(floor_box(), offset)
    body += ['<g id="under"></g>'] if live else []
    body += floor_arrows(spots, offset)
    for box in sorted(parts, key=Box.depth):
        body += draw_box(box, offset)
    body += lamps(spots, offset) + wheels(spots, offset)
    body += ['<g id="live"></g>'] if live else []
    for plaque in sorted(stage_plaques(spots) + plaques, key=lambda p: p.x + p.y):
        body += draw_plaque(plaque, offset)
    body += ['<g id="over"></g>'] if live else title_block()
    width, height = canvas_size()
    return svg(
        width,
        height,
        body,
        "The factory floor: an approved spec "
        "moves through plan, tests, three build stages, the gate, review and finish to "
        "a pull request.",
    )


def title_block() -> list[str]:
    """The README picture's title, subtitle and legend."""
    return [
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


# -------------------------------------------------------------------- live board


def floor_points() -> dict[str, tuple[float, float, float]]:
    """Where a job's crate sits for each stage and place, as floor points (x, y, z)."""
    spots = line_spots()
    gate, review, finish = spots["gate"], spots["review"], spots["finish"]
    fix_x, front = (gate.x + review.x) / 2, ROW_GAP + 2.6
    points = {
        stage: (spot.x + (-1.4 if spot.y == 0 else 1.4), spot.y, 0.15)
        for stage, spot in spots.items()
    }
    points |= {
        "spec": (0.0, 0.0, 0.45),
        "turn-back": (turn_x(), 0.0, 0.15),
        "turn-front": (turn_x(), ROW_GAP, 0.15),
        "fix-tests": (fix_x - 0.7, front + 0.6, 0.9),
        "fix": (fix_x + 0.7, front + 0.6, 0.9),
        "retro": (finish.x, front + 0.6, 0.8),
        "done": (truck_x(spots) + 0.5, ROW_GAP, 1.6),
        "you": (YOU_X, front + 0.8, 1.2),
        "guard": (0.0, -4.0, 1.5),
    }
    return points


def anchors() -> dict:
    """Canvas positions for the board: each place, the crate's faces, the lamps."""
    ox, oy = canvas_offset()
    places = {
        name: [round(px + ox, 1), round(py + oy, 1)]
        for name, (px, py) in ((n, project(*p)) for n, p in floor_points().items())
    }
    gate = line_spots()["gate"]
    lamp = {
        name: [
            round(c + o, 1)
            for c, o in zip(project(gate.x + 0.3, gate.y + dy, 2.02), (ox, oy), strict=True)
        ]
        for name, dy in (("fail", -0.4), ("pass", 0.4))
    }
    return {
        "size": canvas_size(),
        "places": places,
        "route": belt_route(),
        "crate": crate_faces(),
        "lamps": lamp,
    }


def belt_route() -> list[str]:
    """The places a job passes in order, the belt's turn included."""
    stages = routing.stages(LAYERS)
    split = stages.index("gate")
    return ["spec", *stages[:split], "turn-back", "turn-front", *stages[split:], "done"]


def crate_faces() -> list[dict]:
    """A crate's three faces around (0, 0), its base centre, for the board to move."""
    half, height = 0.35, 0.55
    x0, y0, x1, y1 = -half, -half, half, half
    faces = [
        ([(x0, y1, 0), (x1, y1, 0), (x1, y1, height), (x0, y1, height)], CRATE[1]),
        ([(x1, y0, 0), (x1, y1, 0), (x1, y1, height), (x1, y0, height)], CRATE[2]),
        ([(x0, y0, height), (x1, y0, height), (x1, y1, height), (x0, y1, height)], CRATE[0]),
    ]
    return [
        {"points": [[round(c, 1) for c in project(*point)] for point in points], "fill": fill}
        for points, fill in faces
    ]
