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
    "path",
    [
        "backend/app/query_tracing.py",
        "backend/tests/test_telemetry.py",
        "backend/tests/app_insights.py",
        "backend/tests/db/test_query_tracing.py",
        "db/.sqlfluff",
        "db/migrations/.sqlfluff",
        ".sqlfluffignore",
        ".squawk.toml",
    ],
)
def test_tracing_and_the_migration_checks_are_locked(path: str) -> None:
    assert paths.matches(path, paths.LOCKED_GLOBS)


def test_migrations_and_other_database_tests_are_not_locked() -> None:
    for path in (
        "db/migrations/V002__x.sql",
        "backend/tests/db/test_todos.py",
        "backend/app/db.py",
    ):
        assert not paths.matches(path, paths.LOCKED_GLOBS)


@pytest.mark.parametrize(
    "path", ["codeql/scan.py", "codeql/python-policy/queries/HttpxOnly.ql", "compose.codeql.yml"]
)
def test_the_codeql_scan_is_locked(path: str) -> None:
    assert paths.matches(path, paths.LOCKED_GLOBS)


def test_the_drawn_diagram_is_locked_and_the_readme_is_not() -> None:
    for theme in ("light", "dark"):
        assert paths.matches(f"docs/architecture-{theme}.svg", paths.LOCKED_GLOBS)
    assert not paths.matches("README.md", paths.LOCKED_GLOBS)


def test_azure_files_need_a_person_and_the_setup_is_locked() -> None:
    for path in ("infra/apps.bicep", "infra/main.bicep", "infra/modules/network.bicep"):
        assert paths.matches(path, paths.SENSITIVE_GLOBS)
        assert not paths.matches(path, paths.LOCKED_GLOBS)
    for path in ("infra/setup/setup.py", "infra/setup/test_setup.py", "infra/setup/Dockerfile"):
        assert paths.matches(path, paths.LOCKED_GLOBS)
