"""A lending library: books, searches and loans."""

from dataclasses import dataclass
from datetime import date


class LibraryError(Exception):
    """The request is not possible; the message says why."""


@dataclass
class Book:
    """A title the library owns, and how many copies of it."""

    id: int
    title: str
    author: str
    copies: int


@dataclass
class Loan:
    """One copy lent to a member; open until it is returned."""

    id: int
    book_id: int
    member: str
    lent_on: date
    returned_on: date | None = None


@dataclass(frozen=True)
class Page:
    """One page of search results. Pages count from 1."""

    items: list[Book]
    page: int
    pages: int
    total: int


class Library:
    """Everything the library knows."""

    def __init__(self) -> None:
        self.books: dict[int, Book] = {}
        self.loans: dict[int, Loan] = {}

    def add_book(self, title: str, author: str, copies: int = 1) -> Book:
        """Add a book and give it the next id."""
        book = Book(len(self.books) + 1, title, author, copies)
        self.books[book.id] = book
        return book

    def search(self, text: str, page: int = 1, size: int = 20) -> Page:
        """Books whose title or author contains text, in the order they were added."""
        wanted = text.lower()
        found = [b for b in self.books.values() if wanted in f"{b.title}\n{b.author}".lower()]
        start = (page - 1) * size
        return Page(found[start : start + size], page, len(found) // size, len(found))

    def available(self, book_id: int) -> int:
        """Copies that can be lent now."""
        lent = [n for n in self.loans.values() if n.book_id == book_id and not n.returned_on]
        return self._book(book_id).copies - len(lent)

    def lend(self, book_id: int, member: str, today: date) -> Loan:
        """Lend a copy to a member."""
        if self.available(book_id) < 1:
            raise LibraryError(f"no copy of book {book_id} is available")
        loan = Loan(len(self.loans) + 1, book_id, member, today)
        self.loans[loan.id] = loan
        return loan

    def give_back(self, loan_id: int, today: date) -> Loan:
        """Close a loan."""
        loan = self._loan(loan_id)
        if loan.returned_on:
            raise LibraryError(f"loan {loan_id} is already returned")
        loan.returned_on = today
        return loan

    def loans_of(self, member: str) -> list[Loan]:
        """A member's open loans, oldest first."""
        return [n for n in self.loans.values() if n.member == member and not n.returned_on]

    def _book(self, book_id: int) -> Book:
        if book_id not in self.books:
            raise LibraryError(f"there is no book {book_id}")
        return self.books[book_id]

    def _loan(self, loan_id: int) -> Loan:
        if loan_id not in self.loans:
            raise LibraryError(f"there is no loan {loan_id}")
        return self.loans[loan_id]
