"""Which files are tests, which are protected, and which belong to each layer."""

import fnmatch

TEST_GLOBS = (
    "backend/tests/*",
    "frontend/e2e/*",
    "frontend/*.test.ts",
    "frontend/*.test.tsx",
    "frontend/vitest.setup.ts",
    "scripts/test_*.py",
)
# Never changed by an agent; a diff touching them fails the gate.
LOCKED_GLOBS = (
    "azure-mcp/*",
    "backend/app/telemetry.py",
    "frontend/components/app-insights-provider.tsx",
    "frontend/lib/log.ts",
    "decision/001-*",
    "docs/specs/*",
    "factory.json",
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
)
SECRET_GLOBS = ("*.env.local", ".env.local")
LAYER_GLOBS = {
    "db": ("db/*",),
    "api": ("backend/*", "contract/*"),
    "web": ("frontend/*",),
}


def matches(path: str, globs: tuple[str, ...]) -> bool:
    """True when path matches any glob ('*' also crosses directories)."""
    return any(fnmatch.fnmatch(path, glob) for glob in globs)


def is_test(path: str) -> bool:
    """A test file or test support file."""
    return matches(path, TEST_GLOBS)


def layer_of(path: str) -> str | None:
    """The layer a path belongs to, if any."""
    for layer, globs in LAYER_GLOBS.items():
        if matches(path, globs):
            return layer
    return None
