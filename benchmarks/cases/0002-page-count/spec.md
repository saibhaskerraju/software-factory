---
id: 0002-page-count
title: Show the last page of search results
app: library
type: fix
status: approved
layers: [api]
---

## Goal
`Library.search` reports too few pages when the last page is not full, so people never
see the last books. Asking for an impossible page also gives odd results.

## Acceptance criteria
- AC1: Given 5 matching books, when searching with size 2, then `pages` is 3 and page 3
  holds the fifth book.
- AC2: Given 4 matching books, when searching with size 2, then `pages` is 2. Given no
  matching book, then `pages` is 0 and `items` is empty.
- AC3: Given a page or size below 1, when searching, then `LibraryError` is raised.
- AC4: Given a page after the last one, when searching, then `items` is empty and `page`,
  `pages` and `total` are still correct.

## Out of scope
Sorting and ranking.
