"""Path classes used by the gate and the guard."""

import pytest

from factory import paths


@pytest.mark.parametrize(
    "path",
    [
        "backend/tests/test_todos.py",
        "backend/tests/db/conftest.py",
        "frontend/e2e/todo.spec.ts",
        "frontend/app/todos/page.test.tsx",
        "frontend/lib/api/client.test.ts",
    ],
)
def test_test_files(path: str) -> None:
    assert paths.is_test(path)


@pytest.mark.parametrize(
    "path", ["backend/app/main.py", "frontend/app/page.tsx", "db/migrations/V002__x.sql"]
)
def test_not_test_files(path: str) -> None:
    assert not paths.is_test(path)


def test_layer_of() -> None:
    assert [
        paths.layer_of(p)
        for p in (
            "db/x.sql",
            "backend/app/a.py",
            "contract/openapi.json",
            "frontend/app/page.tsx",
            "README.md",
        )
    ] == ["db", "api", "api", "web", None]


@pytest.mark.parametrize(
    "path", ["codeql/scan.py", "codeql/python-policy/queries/HttpxOnly.ql", "compose.codeql.yml"]
)
def test_the_codeql_scan_is_locked(path: str) -> None:
    assert paths.matches(path, paths.LOCKED_GLOBS)
