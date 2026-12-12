"""Lessons count their repeats, however the retro words them."""

from pathlib import Path

import pytest

from factory import lessons


def test_the_same_words_count_as_one_lesson(tmp_path: Path) -> None:
    lessons.add(tmp_path, "Return 404 via NotFoundError.", [], [])
    item = lessons.add(tmp_path, "return 404 via notfounderror", [], [])
    assert (item["id"], item["count"]) == ("L1", 2)


def test_seen_counts_a_reworded_repeat_until_it_must_become_a_check(tmp_path: Path) -> None:
    lessons.add(tmp_path, "Return 404 via NotFoundError.", ["builder"], ["api"])
    lessons.seen(tmp_path, "L1")
    assert lessons.to_promote(tmp_path) == []
    lessons.seen(tmp_path, "L1")
    assert [item["id"] for item in lessons.to_promote(tmp_path)] == ["L1"]


def test_seen_refuses_an_unknown_lesson(tmp_path: Path) -> None:
    lessons.add(tmp_path, "Use Page[T] for lists.", [], [])
    with pytest.raises(lessons.LessonError, match="no lesson L9; known lessons: L1"):
        lessons.seen(tmp_path, "L9")
