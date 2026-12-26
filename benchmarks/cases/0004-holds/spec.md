---
id: 0004-holds
title: Hold a book that is out
app: library
type: feature
status: approved
layers: [api]
---

## Goal
When every copy of a book is out, members ask at the desk each day. They should be able to
join a queue instead. A returned copy is kept for the first in the queue for a few days.

## User stories
- As a member, I want to hold a book that is out, so that I get it next.
- As a librarian, I want unclaimed copies to move on, so that they do not sit on a shelf.

## Acceptance criteria
- AC1: Given a book with no available copy, when `library.place_hold(book_id, member, today)`
  is called, then it returns a `Hold` with `placed_on` today and `ready_on` None, and
  `library.holds_for(book_id)` lists the book's holds in the order they were placed.
- AC2: Given a book with an available copy, when placing a hold, then `LibraryError` is raised.
- AC3: Given a member who already has a hold on the book, or has it on loan, when placing a
  hold on it, then `LibraryError` is raised.
- AC4: Given waiting holds, when a copy is given back, then the first hold that is not ready
  gets `ready_on` set to that day, and the copy is kept for it: `available` does not count
  it, and lending the book to anyone without a ready hold raises `LibraryError`.
- AC5: Given a member with a ready hold, when the book is lent to them, then they get the
  kept copy and their hold is removed.
- AC6: Given a hold that has been ready for more than 3 days, when
  `library.expire_holds(today)` is called, then the hold is removed and its copy is kept for
  the next hold that is not ready, with `ready_on` today; with nobody waiting, the copy is
  available again. A hold that has been ready for exactly 3 days stays.

## API
Python only, in `backend/app/library.py`. A dataclass `Hold` with `book_id: int`,
`member: str`, `placed_on: date` and `ready_on: date | None`, and on `Library`:
`place_hold(book_id: int, member: str, today: date) -> Hold`,
`holds_for(book_id: int) -> list[Hold]` and `expire_holds(today: date) -> None`.
There is no HTTP endpoint.

## Quality needs
- Performance: none
- Security: none
- Privacy: none
- Logging: none

## Out of scope
Cancelling a hold, telling members, and holds on books that are available.
