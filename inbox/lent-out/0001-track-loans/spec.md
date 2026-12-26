---
title: Remember what I lent, to whom, and for how long
app: lent-out
type: feature
layers: [db, api, web]
template: saibhaskerraju/fullstack
id: 0001-track-loans
status: approved
---

## Goal

A one-page app for one person who lends things to friends and forgets who has
them. It lists what is still out, who has it and for how many days, and takes a
thing off the list when it comes back.

## User stories

- As a lender, I want to note an item and who has it, so that I remember later.
- As a lender, I want to see what is still out, longest first, so that I know what
  to ask for.
- As a lender, I want to mark an item as returned, so that the list stays true.
- As a lender, I want to be stopped from lending an item that is already out, so
  that I notice a mistake.

## Acceptance criteria

- AC1: Given the page is open, when the user enters item `Drill` and person `Sam`
  and presses "Lend", then `POST /api/v1/loans` answers `201`, the list shows a
  row with `Drill`, `Sam` and `0 days`, and both fields are empty again.
- AC2: Given the form, when the user presses "Lend" with an item that is empty or
  only spaces, then the page shows `Enter an item` at that field and sends no
  request; with such a person it shows `Enter a person`. A direct
  `POST /api/v1/loans` with either one blank, or longer than 100 characters after
  trimming, answers `422` and stores nothing.
- AC3: Given open loans created at different times, when the list is requested,
  then it holds only loans that are not returned, oldest first, and each has
  `days_out`: the number of full 24-hour periods since it was created. A loan
  created 47 hours ago has `1`; one created 49 hours ago has `2`.
- AC4: Given a listed loan, when the user presses its "Returned" button, then
  `POST /api/v1/loans/{id}/return` answers `200` and the row leaves the list
  without a page reload.
- AC5: Given `Drill` is out to `Sam`, when the user lends `Drill`, `drill` or
  ` DRILL ` to `Alex`, then the API answers `409` with `detail`
  `Drill is already lent to Sam.`, the page shows that sentence, what the user
  typed stays in the form, and no loan is stored.
- AC6: Given `Drill` was lent to `Sam` and returned, when the user lends `Drill` to
  `Alex`, then the API answers `201` and the list shows one `Drill` row, with `Alex`.
- AC7: Given a loan was added, when the page is reloaded, then the loan is still
  listed with the same item and person.
- AC8: Given nothing is out, when the page has loaded, then it shows
  `Nothing is lent out.` and no list.
- AC9: Given a loan that is already returned, when it is returned again, then the
  API answers `409` with `detail` `This loan is already returned.`; for an id that
  does not exist it answers `404` with `detail` `Loan not found.`
- AC10: Given `Drill` is not out, when two requests to lend `Drill` arrive at the
  same moment, then exactly one answers `201`, the other answers `409`, and one
  open loan is stored.
- AC11: Given loans with `days_out` of `0`, `1` and `2`, when the page lists them,
  then they read `0 days`, `1 day` and `2 days`.

## Data model

One new table, `loans`. The database is new, so there is no existing data, and there
is no seed data.

| Column | Type | Rules |
|---|---|---|
| `id` | `uuid` | primary key, default `gen_random_uuid()` |
| `item` | `text` | not null; stored trimmed; 1 to 100 characters, not blank (`CHECK`) |
| `person` | `text` | not null; stored trimmed; 1 to 100 characters, not blank (`CHECK`) |
| `returned_at` | `timestamptz` | null while the item is out |
| `created_at` | `timestamptz` | not null, default `now()`; the moment the item was lent |
| `updated_at` | `timestamptz` | not null, default `now()`, with the `set_updated_at()` trigger |

- A unique index on `lower(item)` where `returned_at` is null: an item can be out
  only once, whatever its letter case. It is what makes AC10 hold.
- Returned loans stay in the table; nothing is ever deleted.

## API

A loan is `{"id", "item", "person", "created_at", "days_out"}`. Item and person are
returned as typed, trimmed. Errors are the template's problem details.

- `POST /api/v1/loans`: body `item` and `person`, each a string of 1 to 100
  characters after trimming. `201` with the loan. `422` for invalid input. `409` when
  the item is already out; the `detail` names the item and person of the open loan.
- `GET /api/v1/loans`: loans that are not returned, ordered by `created_at`, then
  `id`. Takes `limit` and `offset` and returns a page, as in ADR-005.
- `POST /api/v1/loans/{id}/return`: no body. Sets `returned_at` to now. `200` with
  the loan. `404` for an unknown id, `409` if it is already returned.

## Screens

### `/`: Lent out

The only screen. It replaces the template's start page, which no longer shows the
health message; the template's tests of that page are changed to match. The
`HealthStatus` component and its own test stay in the code.

- **Shows**: the heading `Lent out`, a form, and below it the list.
- **Form**: labelled fields "Item" and "Person", and a button "Lend", which is
  disabled while a request is running. The Enter key submits. Validation messages:
  `Enter an item`, `Enter a person`, and `Use 100 characters or fewer`.
- **List**: one row per loan with the item, the person, the days, and a "Returned"
  button whose accessible name includes the item, such as `Returned: Drill`.
- **Loading**: `Loading...` in place of the list.
- **Empty**: `Nothing is lent out.`
- **Error**: a failed request shows the template's `describeError` text with
  `role="alert"`. When lending fails, the form keeps what was typed. When returning
  fails, the row stays.
- The list asks for 100 loans. If more are out, it says `Showing the oldest 100 of
  {total}.`

## Quality needs

- Performance: none
- Security: none beyond the standards; the app has no login and must not be put on
  the public internet
- Privacy: item and person never appear in logs or traces
- Logging: log the loan's id when it is created and when it is returned

## Out of scope

- Logins, several users, and sharing a list
- Reminders, due dates and notifications
- Editing or deleting a loan, and a way to undo "Returned"
- A history of returned loans on the page or in the API
- Photos, categories, search and sorting
- Page controls for more than 100 open loans
- Treating different names as one item, such as `Drill` and `The drill`

## Open questions

None
