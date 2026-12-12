"""The README's pictures are drawn from the code; they must match it."""

import importlib.util
from pathlib import Path

import pytest

DIAGRAMS = Path(__file__).resolve().parent.parent / "docs" / "diagrams"


def _draw_module():
    spec = importlib.util.spec_from_file_location("draw", DIAGRAMS / "draw.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("name", ["factory-floor.svg", "job-flow.svg"])
def test_committed_drawing_matches_the_code(name: str) -> None:
    draw = _draw_module()
    expected = draw.DRAWINGS[name]()
    committed = (DIAGRAMS / name).read_text(encoding="utf-8")
    assert committed == expected, f"{name} is stale: run python3 docs/diagrams/draw.py"


def test_every_stage_is_drawn() -> None:
    draw = _draw_module()
    floor, flow = draw.floor.factory_floor(), draw.job_flow()
    for stage in draw.routing.stages(draw.LAYERS):
        assert f"· {stage}<" in floor
        assert f">{stage}<" in flow
