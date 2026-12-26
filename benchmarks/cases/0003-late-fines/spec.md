---
id: 0003-late-fines
title: Fines for late books
app: library
type: feature
status: approved
layers: [api]
---

## Goal
Members keep books too long. The library charges a small fine for each late day, and stops
lending to members who owe too much. All amounts are whole cents.

## User stories
- As a member, I want to know what I owe, so that I am not surprised.
- As a librarian, I want late members to stop borrowing, so that books come back.

## Acceptance criteria
- AC1: Given a loan, when asking `library.fine(loan_id, today)` up to and including 14 days
  after `lent_on`, then it is 0.
- AC2: Given an open loan, when it is later than that, then the fine is 25 for each day
  after the 14th: 25 on day 15, 50 on day 16.
- AC3: Given a very late loan, then its fine is never more than 1000.
- AC4: Given a returned loan, then its fine is the one of the day it was returned, however
  much later it is asked for.
- AC5: Given a member, when asking `library.owed(member, today)`, then it is the sum of the
  fines of all their loans, open and returned; 0 for a member without loans.
- AC6: Given a member who owes more than 500, when `library.lend` is called for them, then
  `LibraryError` is raised and nothing is lent. Someone who owes exactly 500 may borrow.
- AC7: Given a loan id that does not exist, when asking for its fine, then `LibraryError`
  is raised.

## API
Python only, on `Library` in `backend/app/library.py`:
`fine(loan_id: int, today: date) -> int` and `owed(member: str, today: date) -> int`.
There is no HTTP endpoint.

## Quality needs
- Performance: none
- Security: none
- Privacy: none
- Logging: none

## Out of scope
Paying or cancelling fines, and reminders.
