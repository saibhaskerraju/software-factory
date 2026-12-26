---
id: 0001-tidy-titles
title: Tidy titles and authors
app: library
type: fix
status: approved
layers: [api]
---

## Goal
Books typed in with stray spaces are hard to find and look wrong in lists.
`Library.add_book` must store tidy text.

## Acceptance criteria
- AC1: Given a title or author with whitespace (spaces, tabs, newlines) at its start or
  end, when the book is added, then both are stored without it. Whitespace inside stays.
- AC2: Given a title or author that is empty or only whitespace, when the book is added,
  then `LibraryError` is raised and no book is added.

## Out of scope
Changing books that are already stored.
