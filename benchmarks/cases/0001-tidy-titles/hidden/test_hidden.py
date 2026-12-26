import pytest

from app.library import Library, LibraryError


@pytest.mark.parametrize("space", [" ", "\t", "\n", "  \t\n"])
def test_ac1_trims_both(space: str) -> None:
    book = Library().add_book(f"{space}Emma{space}", f"{space}Jane Austen{space}")
    assert (book.title, book.author) == ("Emma", "Jane Austen")


def test_ac1_keeps_inner_whitespace() -> None:
    assert Library().add_book(" The  Sea ", "A  B").title == "The  Sea"


@pytest.mark.parametrize(("title", "author"), [("", "A"), (" \t\n", "A"), ("T", ""), ("T", "  ")])
def test_ac2_refuses_blank(title: str, author: str) -> None:
    library = Library()
    with pytest.raises(LibraryError):
        library.add_book(title, author)
    assert library.books == {}
    assert library.add_book("Emma", "Austen").id == 1
