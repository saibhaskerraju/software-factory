"""Per-app settings: a typo or a wrong value is refused, never ignored."""

import json
from pathlib import Path

import pytest

from factory import config


def write(root: Path, **manifest: object) -> Path:
    data = {"name": "todo", "layers": ["api"], "specs": [], **manifest}
    (root / "factory.json").write_text(json.dumps(data))
    return root


def test_defaults_for_a_manifest_as_the_template_writes_it(tmp_path: Path) -> None:
    app = config.load(write(tmp_path, template={"name": "fullstack", "commit": "abc"}))
    assert app == config.AppConfig(name="todo", layers=("api",))


def test_every_setting_is_read(tmp_path: Path) -> None:
    settings = {
        "checks": ["make test"],
        "max_gate_failures": 2,
        "max_review_rounds": 1,
        "check_timeout_minutes": 9,
        "approve_plan": True,
    }
    assert set(settings) == set(config.SETTINGS)
    app = config.load(write(tmp_path, factory=settings))
    assert app == config.AppConfig("todo", ("api",), ("make test",), 2, 1, 9, True)


@pytest.mark.parametrize(
    ("settings", "message"),
    [
        ({"aprove_plan": True}, "did you mean 'approve_plan'"),
        ({"colour": "red"}, "known settings: checks"),
        ({"approve_plan": "false"}, "must be true, false or"),
        ({"max_gate_failures": 0}, "whole number"),
        ({"max_review_rounds": True}, "whole number"),
        ({"checks": "task verify"}, "list of commands"),
        ({"checks": []}, "list of commands"),
        (["approve_plan"], "must be an object"),
    ],
)
def test_bad_settings_are_refused(tmp_path: Path, settings: object, message: str) -> None:
    with pytest.raises(config.ConfigError, match=message):
        config.load(write(tmp_path, factory=settings))


def test_a_setting_outside_the_factory_block_is_refused(tmp_path: Path) -> None:
    with pytest.raises(config.ConfigError, match="move approve_plan inside 'factory'"):
        config.load(write(tmp_path, approve_plan=True))


@pytest.mark.parametrize(
    ("text", "message"), [("{", "not valid JSON"), ('{"name": "x"}', "'name' and 'layers'")]
)
def test_a_broken_manifest_is_refused(tmp_path: Path, text: str, message: str) -> None:
    (tmp_path / "factory.json").write_text(text)
    with pytest.raises(config.ConfigError, match=message):
        config.load(tmp_path)


def test_approval_is_asked_when_it_matters_by_default(tmp_path: Path) -> None:
    assert config.load(write(tmp_path)).approve_plan == config.WHEN_IT_MATTERS
