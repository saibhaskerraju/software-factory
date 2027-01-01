"""Draw the README's factory-floor and job-flow pictures from the factory's own code.

Run ``python3 docs/diagrams/draw.py`` after changing stages, reviewers, agent
models or loop limits; ``tests/test_diagrams.py`` fails while the SVGs are stale.
Every stage, agent, model and limit below is read from ``plugin/``, not typed in.
"""

import importlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "plugin"))

config = importlib.import_module("factory.config")
floor = importlib.import_module("factory.floor")
routing = importlib.import_module("factory.routing")
AGENT, CODE, PERSON = floor.AGENT, floor.CODE, floor.PERSON
INK, MUTED, FAIL, OK, LAYERS = floor.INK, floor.MUTED, floor.FAIL, floor.OK, floor.LAYERS
text, svg, legend, who, model_of = floor.text, floor.svg, floor.legend, floor.who, floor.model_of
faces_for = floor.faces_for

# --------------------------------------------------------------------- job flow

BOX_W, BOX_H, GAP = 128, 66, 22
ROW, LEFT = 350, 40
SUB_CHARS = 22  # what fits under a stage card's title
STEP_Y, STEP_H, STEP_GAP = 150, 110, 30
LANE = ROW - 52
CHIP = "#1e293b"
SPEC_STEP = 3  # the place of "4 · make the spec" in BEFORE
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
        *[
            text(x + w / 2, line_y, line, 11.5, fill=MUTED, text_anchor="middle")
            for line_y, line in fit(sub, y)
        ],
    ]


def fit(sub: str, y: float) -> list[tuple[float, str]]:
    """A card's small text: one line, or two when it is wider than the card."""
    if len(sub) <= SUB_CHARS:
        return [(y + 50, sub)]
    first, _, second = sub.partition(" · ")
    return [(y + 46, first), (y + 60, second)]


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


def main_row(stages: list[str]) -> tuple[list[str], dict[str, float]]:
    """The forward path, left to right, with an arrow between each pair."""
    body, xs = [], {}
    for i, stage in enumerate(stages):
        x = LEFT + i * (BOX_W + GAP)
        xs[stage] = x
        body += stage_box(x, ROW, stage, who(stage), faces_for(stage))
        if i and stages[i - 1] != "plan":  # a person stands between the plan and the tests
            body.append(arrow([(x - GAP + 1, ROW + BOX_H / 2), (x - 2, ROW + BOX_H / 2)]))
    return body, xs


def plan_approval(xs: dict[str, float]) -> list[str]:
    """A feature's plan waits for a person before any test is written."""
    y, bottom = ROW + 130, ROW + BOX_H
    plan_c, tests_c = xs["plan"] + BOX_W / 2, xs["tests"] + BOX_W / 2
    card = (
        "you approve the plan",
        ["/factory:resume <id> ok", "/factory:run <id>"],
        "not right? /factory:revise <id> <changes>",
        PERSON,
    )
    return [
        *step_card(xs["plan"], xs["tests"] + BOX_W - xs["plan"], card, y),
        arrow([(plan_c, bottom), (plan_c, y - 2)], PERSON[2], "person"),
        text(plan_c + 8, bottom + 36, "job stops", 12, fill=PERSON[2]),
        arrow([(tests_c, y), (tests_c, bottom + 2)], OK, "ok"),
        text(tests_c + 8, bottom + 36, "approved", 12, fill=OK),
    ]


def chip(x: float, y: float, words: str, size: float = 12) -> list[str]:
    """A command, white on dark, as it is typed."""
    w = len(words) * size * 0.62 + 16
    return [
        f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{size + 12:.1f}" rx="6"'
        f' fill="{CHIP}"/>',
        text(x + 8, y + size + 3, words, size, fill="#ffffff", mono="1"),
    ]


def step_card(x: float, w: float, step: tuple, y: float = STEP_Y) -> list[str]:
    """A step a person types: what it is, the command, what it leaves."""
    title, lines, note, faces = step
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
        if i == SPEC_STEP:
            words = "asks: designs for the screens?"
            body.append(text(x, STEP_Y + STEP_H + 22, words, 13, fill=PERSON[2], font_weight="700"))
        if i:
            y = STEP_Y + STEP_H / 2
            body.append(arrow([(x - STEP_GAP + 1, y), (x - 2, y)]))
    return body, centres


def into_job(centres: list[float], plan: float, tests: float) -> list[str]:
    """Step 7: /factory:run in the app repo, after step 5 (existing app) or 6 (new app)."""
    tests_c = tests + BOX_W / 2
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
        arrow([(tests_c, LANE + 13), (tests_c, ROW - 2)], dashed=True),
        text(tests_c + 10, LANE + 32, "small fix: no plan", 12, fill=MUTED),
    ]


def ends(xs: dict[str, float]) -> list[str]:
    """The pull request that finish opens, and the retro after it."""
    finish = xs["finish"]
    pr = finish + BOX_W + GAP
    retro_y = ROW + 190
    return [
        *stage_box(pr, ROW, "pull request", "factoryctl publish", PERSON),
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


def follow_up(xs: dict[str, float]) -> list[str]:
    """What comes back on the pull request goes through the fix stages again."""
    pr_x = xs["finish"] + BOX_W + GAP + BOX_W - 14
    to_x, bottom = xs["build:api"] + BOX_W / 2, ROW + 190 + BOX_H
    points = [(pr_x, ROW + BOX_H), (pr_x, bottom + 32), (to_x, bottom + 32), (to_x, bottom + 2)]
    words = "comments or a failed check: /factory:run <id> again"
    return [
        arrow(points, PERSON[2], "person", dashed=True),
        text(xs["gate"], bottom + 25, words, 12, fill=PERSON[2]),
    ]


def person_box(width: float) -> list[str]:
    """Where a job stops for a person, with the limits read from config."""
    app = config.AppConfig(name="app", layers=LAYERS)
    y = ROW + 310
    reasons = [
        "an agent replies BLOCKED, or factoryctl refuses its work twice",
        f"the gate fails the same way twice in a row, or {app.max_gate_failures} times",
        f"reviews still fail after {app.max_review_rounds} rounds",
        "a feature's plan is ready: approve it, "
        "or send it back with /factory:revise <id> <changes>",
        "the code changes the database, the public API or dependencies unannounced",
        "the spec changes after approval: /factory:resume restarts the job at its first stage",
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
    body += steps + into_job(centres, xs["plan"], xs["tests"])
    body += plan_approval(xs) + ends(xs) + fix_loop(xs) + follow_up(xs) + person_box(width)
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
    height = ROW + 310 + 56 + 22 * 6 + 36
    return svg(
        width,
        height,
        body,
        "From idea to pull request: the EGM, spec, approve and new-app commands, then "
        "/factory:run through plan, tests, build for each layer, gate, review and finish, "
        "with the fix loop, the follow-up on the pull request and the stops for a person.",
    )


DRAWINGS = {"factory-floor.svg": floor.factory_floor, "job-flow.svg": job_flow}


def main() -> None:
    """Write every drawing beside this script."""
    for name, draw in DRAWINGS.items():
        (HERE / name).write_text(draw(), encoding="utf-8")
        print(f"wrote docs/diagrams/{name}")


if __name__ == "__main__":
    main()
