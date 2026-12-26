"""The library's books and loans."""

from datetime import date

import pytest

from app.library import Library, LibraryError

TODAY = date(2026, 3, 2)


@pytest.fixture
def library() -> Library:
    library = Library()
    library.add_book("Emma", "Jane Austen")
    library.add_book("Dune", "Frank Herbert", copies=2)
    return library


def test_search_finds_title_and_author(library: Library) -> None:
    assert [b.title for b in library.search("austen").items] == ["Emma"]
    assert [b.title for b in library.search("DUNE").items] == ["Dune"]


def test_lending_takes_a_copy_until_it_is_returned(library: Library) -> None:
    loan = library.lend(2, "ann", TODAY)
    assert library.available(2) == 1
    assert library.loans_of("ann") == [loan]
    library.give_back(loan.id, TODAY)
    assert library.available(2) == 2
    assert library.loans_of("ann") == []


def test_refuses_what_is_not_possible(library: Library) -> None:
    loan = library.lend(1, "ann", TODAY)
    with pytest.raises(LibraryError):
        library.lend(1, "bob", TODAY)
    library.give_back(loan.id, TODAY)
    with pytest.raises(LibraryError):
        library.give_back(loan.id, TODAY)
    with pytest.raises(LibraryError):
        library.lend(9, "ann", TODAY)
