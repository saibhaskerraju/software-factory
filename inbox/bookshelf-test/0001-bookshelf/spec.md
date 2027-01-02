---
id: 0001-bookshelf
title: Keep a list of books with a rating
app: bookshelf-test
abbr: bkshlf
azure: yes
type: feature
status: approved
layers: [db, api, web]
screens: none
template: saibhaskerraju/fullstack
---

## Goal

A small bookshelf that proves a new app works from the browser to the database, and
on Azure. A visitor adds a book with a rating, sees the books added before, and can
remove one.

## User stories

- As a visitor, I want to add a book with a rating, so that I remember what I thought of it.
- As a visitor, I want to see the books added before, so that I can look one up.
- As a visitor, I want to remove a book, so that a mistake does not stay on the list.

## Acceptance criteria

- AC1: Given the bookshelf page, when I enter a title of 1 to 100 characters and an author of 1 to 100 characters, choose a rating from 1 to 5 and press "Add book", then the book is saved, appears at the top of the list with its title, author and rating without reloading the page, and the form is empty again. The API answers 201 with a `Location` header.
- AC2: Given the form, when title or author is empty or only spaces, or no rating is chosen, then nothing is saved and a text appears at that field: "Enter a title", "Enter an author" or "Choose a rating". The API answers the same input with 422.
- AC3: Given the form, when the title or the author is longer than 100 characters, then nothing is saved and a text appears at that field: "Title must be 100 characters or fewer" or "Author must be 100 characters or fewer". The API answers the same input with 422.
- AC4: Given the API, when a book is sent with a rating that is not a whole number from 1 to 5, then it answers 422 and nothing is saved.
- AC5: Given several books, when I open the page, then they are ordered newest first, 20 per page, and "Previous" and "Next" move between pages when there are more than 20.
- AC6: Given a book in the list, when I press its "Remove" button, then the book is deleted and disappears from the list without reloading the page. If it was the only book on a page after the first, the previous page is shown. The API answers 204.
- AC7: Given a book that no longer exists, when it is removed, then the API answers 404, and the page refreshes the list and shows no error.
- AC8: Given there are no books, when I open the page, then it says "No books yet" and still shows the form.
- AC9: Given the API cannot be reached or answers with an error, when the list loads, then the page says "Could not load books. Try again." and still shows the form.
- AC10: Given the API cannot be reached or answers with an error other than 422, when I press "Add book", then the page says "Could not add the book. Try again." and the form keeps what I entered.
- AC11: Given the API cannot be reached or answers with an error other than 404, when I press "Remove", then the page says "Could not remove the book. Try again." and the book stays in the list.

## Data model

One new table, `books`. It starts empty: there is no existing data and no seed data.

| Column | Type | Rules |
|---|---|---|
| `id` | the template's standard key | primary key |
| `title` | text | required, 1 to 100 characters, not only spaces |
| `author` | text | required, 1 to 100 characters, not only spaces |
| `rating` | small integer | required, 1 to 5 |
| `created_at` | timestamp with time zone | required, set by the server |

- The same book may be added more than once.
- Removing a book deletes its row.
- An index supports the list order: `created_at` descending, then `id`.

## API

Errors use the template's problem-details format. Text fields are trimmed before they
are checked, and unknown fields are refused.

| Method and path | Request | Success | Errors |
|---|---|---|---|
| `GET /api/v1/books` | `limit`, `offset` | 200, a page of books, newest first | 422 |
| `POST /api/v1/books` | `title`, `author`, `rating` | 201 with a `Location` header, the book | 422 |
| `DELETE /api/v1/books/{id}` | none | 204, no body | 404 when there is no such book, 422 |

There is no endpoint that reads a single book. `Location` is `/api/v1/books/{id}` and
only names the new book.

## Screens

Flow: one screen, nothing to move to.

### 1. Bookshelf

- Route: /books
- The start page `/` keeps its content and gets a link "Open the bookshelf" to this screen.
- Purpose: add a book, see the others, remove one
- Shows: the heading "Bookshelf", a form with "Title", "Author", "Rating" (a list to choose from, 1 to 5, with nothing chosen at first) and the button "Add book", and below it the list with title, author and rating as "4 / 5" (from GET /api/v1/books)
- Actions: "Add book" saves the book; "Remove" on each row deletes that book at once, without a question, and its accessible name contains the book's title; "Previous" and "Next" change the page of the list
- States: loading, empty ("No books yet"), the errors of AC9, AC10 and AC11, and the validation texts of AC2 and AC3. "Try again" is only text: there is no retry button

## Quality needs

- Performance: none
- Security: none
- Privacy: none
- Logging: none

## Out of scope

- Sign-in, and limits on who may add or remove books.
- Editing a book.
- Search, filters and sorting.

## Open questions

None
