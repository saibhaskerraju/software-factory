# Library

A small lending library, kept in memory. Plain Python 3.12, no dependencies.

- Code is in `backend/app/`, tests are in `backend/tests/` (pytest).
- Run the command under `checks` in `factory.json` before you commit.
- Small functions with type hints and short docstrings.
- Callers pass `today`; code never reads the clock.
- Anything a caller did wrong raises `LibraryError` with a message, and changes nothing.
