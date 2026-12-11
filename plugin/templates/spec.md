---
id: 0001-short-name
title: One line saying what this delivers
app: my-app
status: draft
layers: [db, api, web]
template: saibhaskerraju/fullstack
---

<!--
How to fill this in
- id: 4-digit sequence + slug. Unique within the app. Never reuse an id.
- app: the app repository name (a-z, 0-9, '-').
- layers: what the app has. Any of db, api, web. Allowed shapes:
    [db]            database only (Flyway migrations, seed)
    [api]           API without a database
    [db, api]       API with a database
    [web]           frontend only
    [api, web]      frontend with an API, no database
    [db, api, web]  full stack
  web + db without api is not allowed: the browser reaches data through the API.
  For an existing app the layers must be ones the app already has.
- status: draft while reviewing with EGM. Set to 'approved' only when a person
  approves; the factory refuses anything else and stops if the text changes later.
- Sections marked (db), (api), (web) are required only when that layer is listed.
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

(web) Each screen: route, what it shows, actions, loading/empty/error states,
and validation messages.

## Out of scope

What this spec deliberately does not include. The factory builds nothing beyond
the spec, and this list settles disputes.

## Open questions

<!-- Questions EGM has not settled yet. Empty this section (or write "None")
before approval: the factory refuses an approved spec with open questions. -->
