from datetime import date, timedelta

import pytest

from app.library import Library, LibraryError

START = date(2026, 2, 20)


def day(number: int) -> date:
    return START + timedelta(days=number)


@pytest.fixture
def library() -> Library:
    library = Library()
    for number in range(4):
        library.add_book(f"Book {number}", "Someone", copies=3)
    return library


@pytest.mark.parametrize("number", [0, 1, 14])
def test_ac1_in_time(library: Library, number: int) -> None:
    assert library.fine(library.lend(1, "ann", START).id, day(number)) == 0


@pytest.mark.parametrize(("number", "cents"), [(15, 25), (16, 50), (34, 500)])
def test_ac2_per_day(library: Library, number: int, cents: int) -> None:
    assert library.fine(library.lend(1, "ann", START).id, day(number)) == cents


@pytest.mark.parametrize(("number", "cents"), [(53, 975), (54, 1000), (55, 1000), (900, 1000)])
def test_ac3_limit(library: Library, number: int, cents: int) -> None:
    assert library.fine(library.lend(1, "ann", START).id, day(number)) == cents


@pytest.mark.parametrize(("back", "cents"), [(10, 0), (16, 50)])
def test_ac4_stops_when_returned(library: Library, back: int, cents: int) -> None:
    loan = library.lend(1, "ann", START)
    library.give_back(loan.id, day(back))
    assert library.fine(loan.id, day(100)) == cents


def test_ac5_adds_open_and_returned(library: Library) -> None:
    first = library.lend(1, "ann", START)
    library.lend(2, "ann", day(1))
    library.lend(3, "bob", START)
    library.give_back(first.id, day(16))
    assert library.owed("ann", day(16)) == 50 + 25
    assert library.owed("nobody", day(16)) == 0


def test_ac6_refuses_above_the_limit_only(library: Library) -> None:
    library.lend(1, "ann", START)
    with pytest.raises(LibraryError):
        library.lend(2, "ann", day(35))
    assert library.available(2) == 3
    assert library.lend(2, "bob", day(35)).member == "bob"
    assert library.lend(2, "ann", day(34)).member == "ann"


def test_ac6_counts_returned_loans(library: Library) -> None:
    library.give_back(library.lend(1, "ann", START).id, day(40))
    with pytest.raises(LibraryError):
        library.lend(2, "ann", day(41))


def test_ac7_unknown_loan(library: Library) -> None:
    with pytest.raises(LibraryError):
        library.fine(99, START)
