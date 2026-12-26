from datetime import date, timedelta

import pytest

from app.library import Library, LibraryError

START = date(2026, 2, 26)


def day(number: int) -> date:
    return START + timedelta(days=number)


@pytest.fixture
def library() -> Library:
    """Book 1 has one copy and book 2 has two; ann and abe have them all."""
    library = Library()
    library.add_book("Emma", "Jane Austen")
    library.add_book("Dune", "Frank Herbert", copies=2)
    library.lend(1, "ann", START)
    library.lend(2, "ann", START)
    library.lend(2, "abe", START)
    return library


def queue(library: Library, book: int = 1) -> list[tuple[str, date | None]]:
    return [(hold.member, hold.ready_on) for hold in library.holds_for(book)]


def test_ac1_queue_in_order(library: Library) -> None:
    hold = library.place_hold(1, "bob", day(1))
    assert (hold.book_id, hold.member, hold.placed_on, hold.ready_on) == (1, "bob", day(1), None)
    library.place_hold(1, "cat", day(1))
    library.place_hold(2, "dan", day(1))
    assert queue(library) == [("bob", None), ("cat", None)]


def test_ac2_refuses_when_available(library: Library) -> None:
    library.give_back(1, day(1))
    with pytest.raises(LibraryError):
        library.place_hold(1, "bob", day(1))


def test_ac3_refuses_a_second_claim(library: Library) -> None:
    library.place_hold(1, "bob", day(1))
    for member in ("bob", "ann"):
        with pytest.raises(LibraryError):
            library.place_hold(1, member, day(2))
    library.place_hold(2, "bob", day(2))
    assert len(library.holds_for(1)) == 1


def test_ac4_keeps_the_copy_for_the_first(library: Library) -> None:
    library.place_hold(1, "bob", day(1))
    library.place_hold(1, "cat", day(1))
    library.give_back(1, day(2))
    assert queue(library) == [("bob", day(2)), ("cat", None)]
    assert library.available(1) == 0
    for member in ("cat", "eve"):
        with pytest.raises(LibraryError):
            library.lend(1, member, day(2))


def test_ac4_two_copies_for_two_holds(library: Library) -> None:
    library.place_hold(2, "bob", day(1))
    library.give_back(2, day(2))
    library.give_back(3, day(3))
    assert queue(library, 2) == [("bob", day(2))]
    assert library.available(2) == 1
    assert library.lend(2, "eve", day(3)).member == "eve"
    assert library.lend(2, "bob", day(3)).member == "bob"


def test_ac5_lending_ends_the_hold(library: Library) -> None:
    library.place_hold(1, "bob", day(1))
    library.place_hold(1, "cat", day(1))
    library.give_back(1, day(2))
    loan = library.lend(1, "bob", day(3))
    assert queue(library) == [("cat", None)]
    assert library.available(1) == 0
    library.give_back(loan.id, day(4))
    assert queue(library) == [("cat", day(4))]


def test_ac6_moves_on_after_three_days(library: Library) -> None:
    library.place_hold(1, "bob", day(1))
    library.place_hold(1, "cat", day(1))
    library.give_back(1, day(2))
    library.expire_holds(day(5))
    assert queue(library) == [("bob", day(2)), ("cat", None)]
    library.expire_holds(day(6))
    assert queue(library) == [("cat", day(6))]
    library.expire_holds(day(9))
    assert queue(library) == [("cat", day(6))]
    library.expire_holds(day(10))
    assert (queue(library), library.available(1)) == ([], 1)


def test_ac6_waiting_holds_never_expire(library: Library) -> None:
    library.place_hold(1, "bob", day(1))
    library.expire_holds(day(100))
    assert queue(library) == [("bob", None)]
