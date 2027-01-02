---
id: 0001-short-name
title: One line saying what this delivers
app: my-app
abbr: myap
azure: later
type: feature
status: draft
layers: [db, api, web]
screens: none
template: saibhaskerraju/fullstack
---

<!--
How to fill this in
- id: 4-digit sequence + slug. Unique within the app. Never reuse an id.
- app: the app repository name (a-z, 0-9, '-').
- abbr: the app's abbreviation, 4 to 6 lowercase letters. New apps only. It starts
  every name in Azure (invp-dev) and Application Insights (invp.backend), and Azure
  cannot rename resources, so choose it well.
- azure: yes to put the app on Azure once it is created, or later. New apps only.
  Nothing is created in Azure before a person runs `task azure:setup`, and the files
  for it are in the app either way: `/factory:azure` helps with it at any time.
- layers: what the app has. Any of db, api, web. Allowed shapes:
    [db]            database only (Flyway migrations, seed)
    [api]           API without a database
    [db, api]       API with a database
    [web]           frontend only
    [api, web]      frontend with an API, no database
    [db, api, web]  full stack
  web + db without api is not allowed: the browser reaches data through the API.
  For an existing app the layers must be ones the app already has.
- screens (web): where the designs are. none, local (pictures in screens/ next to
  this file) or figma (frame links). The factory refuses a picture that is missing.
- type: feature, or fix for a small change to an existing app. A fix has no plan
  stage, and needs only Goal, Acceptance criteria and Out of scope below. If it
  turns out to change the database, the public API or dependencies, the job stops
  and asks you.
- status: draft while reviewing with EGM. Set to 'approved' only when a person
  approves; the factory refuses anything else and stops if the text changes later.
- Sections marked (db), (api), (web) are required only when that layer is listed,
  and never for a fix.
-->

## Goal

Why this exists and for whom, in two to five sentences.

## User stories

- As a <role>, I want <capability>, so that <benefit>.

## Acceptance criteria

Numbered AC1..ACn without gaps. Each one observable and testable: a given
state, an action, and the exact expected result (status codes, messages, data).

- AC1: Given ..., when ..., then ...
- AC2: ...

## Data model

(db) Tables, columns with types and constraints, keys, indexes, and seed data.
State what happens to existing data.

## API

(api) Each endpoint: method and path under /api/v1, request fields with limits,
response fields, error cases with status codes. Lists are paginated.

## Screens

(web) The screens in the order a person meets them.

Flow: 1 -> 2

### 1. Book list

- Picture: screens/01-book-list.png (only if there is one)
- Figma: https://www.figma.com/design/... (only if there is one)
- Route: /books
- Purpose: find a book and see if it is available
- Shows: title, author, status (from GET /api/v1/books)
- Actions: "Add book" opens 2
- States: loading, empty ("No books yet"), error; and validation messages

## Quality needs

What this needs beyond the standards every app already follows. One line each, with
a number where there is one, or "none". Not needed for a fix.

- Performance: e.g. the list answers in under 300 ms with 10,000 rows
- Security: e.g. only the owner's rows are returned
- Privacy: e.g. e-mail addresses never reach the logs
- Logging: e.g. log the id and duration of each import

## Out of scope

What this spec deliberately does not include. The factory builds nothing beyond
the spec, and this list settles disputes.

## Open questions

<!-- Questions EGM has not settled yet. Empty this section (or write "None")
before approval: the factory refuses an approved spec with open questions. -->
