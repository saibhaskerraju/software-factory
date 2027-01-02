"""Which files are tests, which are protected, and which belong to each layer."""

import fnmatch

TEST_GLOBS = (
    "backend/tests/*",
    "frontend/e2e/*",
    "frontend/*.test.ts",
    "frontend/*.test.tsx",
    "frontend/vitest.setup.ts",
    # The integration tier (ADR-008): the test-writer writes these, the builder
    # may not, and they count towards a criterion like any other test.
    "bruno/*",
    # The performance tier (ADR-009). Listed so that the builder may not change
    # it; no agent is asked to write one, because nothing in a job runs it.
    "perf/*",
    "scripts/test_*.py",
)
# The template's own checks of its standards. A person changes them, never a job.
STANDARD_GLOBS = (
    "backend/tests/test_architecture.py",
    "backend/tests/test_telemetry.py",
    "backend/tests/app_insights.py",
    "backend/tests/db/test_query_tracing.py",
    "frontend/app/rendering.test.ts",
    "frontend/eslint.config.mjs",
    "frontend/vitest.config.mts",
    # Where the performance thresholds live, as vitest.config.mts is where the
    # coverage ones live. A run's rate and duration are environment variables,
    # so no job needs to edit this to tune one.
    "perf/lib/config.js",
)
# Never changed by an agent; a diff touching them fails the gate.
LOCKED_GLOBS = (
    "azure-mcp/*",
    "backend/app/telemetry.py",
    "backend/app/query_tracing.py",
    "frontend/components/app-insights-provider.tsx",
    "frontend/lib/log.ts",
    "decision/001-*",
    "codeql/*",
    "compose.codeql.yml",
    # Settings of the migration checks. A new file of either kind would loosen them.
    "*.sqlfluff*",
    "*.squawk.toml",
    "docs/specs/*",
    "docs/factory/runs/*",
    # `task azure:setup`, which a person runs with Owner rights on a subscription.
    "infra/setup/*",
    # GitHub redraws them after each merge. From a job, they would conflict with other jobs.
    "docs/architecture-*.svg",
    "factory.json",
    *STANDARD_GLOBS,
)
# May change, but only with a person's approval before merge.
SENSITIVE_GLOBS = (
    ".github/*",
    "CLAUDE.md",
    "*/CLAUDE.md",
    "Taskfile.yml",
    "compose*.yml",
    ".pre-commit-config.yaml",
    "*/Dockerfile",
    "*/.env",
    "infra/*",
)
# Deployed by `task azure:setup`, not by the pipeline: merging changes nothing in Azure.
AZURE_SETUP_GLOBS = (
    "infra/foundation.bicep*",
    "infra/main.bicep*",
    "infra/modules/*",
)
SECRET_GLOBS = ("*.env.local", ".env.local")
LAYER_GLOBS = {
    "db": ("db/*",),
    "api": ("backend/*", "contract/*", "bruno/*", "perf/*"),
    "web": ("frontend/*",),
}


def matches(path: str, globs: tuple[str, ...]) -> bool:
    """True when path matches any glob ('*' also crosses directories)."""
    return any(fnmatch.fnmatch(path, glob) for glob in globs)


def is_test(path: str) -> bool:
    """A test file or test support file."""
    return matches(path, TEST_GLOBS)


def is_test_in_any_layer(path: str) -> bool:
    """A test file, named from the app root or from inside its own layer.

    A check runs in its layer's folder, so `tsc` blames `lib/x.test.ts` where
    the glob says `frontend/lib/x.test.ts`.

    A layer glob that is itself a test glob (`bruno/*`, `perf/*`) is not a
    prefix here. `*` crosses directories, so prefixing one would make
    `bruno/backend/app/todos.py` match `bruno/*` and every file in the app would
    read as a test - which routes a failing check to the test-writer instead of
    the builder. Those folders are tests whole, and nothing nests a layer inside
    them.
    """
    layer_globs = (glob for globs in LAYER_GLOBS.values() for glob in globs)
    code_globs = (glob for glob in layer_globs if not matches(glob, TEST_GLOBS))
    return any(is_test(f"{glob[:-1]}{path}") for glob in ("*", *code_globs))


def is_standard(path: str) -> bool:
    """One of the template's standards checks, named from the app root or its layer."""
    return any(path == name or name.endswith(f"/{path}") for name in STANDARD_GLOBS)


def layer_of(path: str) -> str | None:
    """The layer a path belongs to, if any."""
    for layer, globs in LAYER_GLOBS.items():
        if matches(path, globs):
            return layer
    return None
