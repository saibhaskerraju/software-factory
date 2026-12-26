import pytest

from app.library import Library, LibraryError


def shelf(count: int) -> Library:
    library = Library()
    for number in range(count):
        library.add_book(f"Book {number}", "Someone")
    library.add_book("Other", "Nobody")
    return library


@pytest.mark.parametrize(("count", "size", "pages"), [(5, 2, 3), (1, 20, 1), (21, 20, 2)])
def test_ac1_counts_a_part_filled_page(count: int, size: int, pages: int) -> None:
    result = shelf(count).search("book", page=pages, size=size)
    assert (result.pages, result.total) == (pages, count)
    assert result.items[-1].title == f"Book {count - 1}"


@pytest.mark.parametrize(("count", "size", "pages"), [(4, 2, 2), (20, 20, 1), (0, 2, 0)])
def test_ac2_full_and_empty(count: int, size: int, pages: int) -> None:
    result = shelf(count).search("book", size=size)
    assert (result.pages, len(result.items)) == (pages, min(count, size))


@pytest.mark.parametrize(("page", "size"), [(0, 2), (-1, 2), (1, 0), (1, -5)])
def test_ac3_refuses_impossible_pages(page: int, size: int) -> None:
    with pytest.raises(LibraryError):
        shelf(3).search("book", page=page, size=size)


def test_ac4_after_the_last_page() -> None:
    result = shelf(5).search("book", page=9, size=2)
    assert (result.items, result.page, result.pages, result.total) == ([], 9, 3, 5)
