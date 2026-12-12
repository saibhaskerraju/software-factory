"""Scan a diff for ways to get green without doing the work."""

import re
from dataclasses import dataclass

from factory import paths

# Added lines matching these fail the gate in code files.
SUPPRESSIONS = {
    "noqa": re.compile(r"#\s*noqa"),
    "type-ignore": re.compile(r"#\s*type:\s*ignore|#\s*ty:\s*ignore"),
    "eslint-disable": re.compile(r"eslint-disable"),
    "ts-ignore": re.compile(r"@ts-(ignore|expect-error|nocheck)"),
    "skipped-test": re.compile(
        r"pytest\.mark\.(skip|xfail)|pytest\.skip\(|\b(it|test|describe)\.(skip|only|todo)\(|\btest\.fixme\("
    ),
    "nosec": re.compile(r"#\s*nosec"),
    "swallowed-error": re.compile(r"except[^:]*:\s*pass\s*$"),
}
CODE_SUFFIXES = (".py", ".ts", ".tsx", ".mts", ".js", ".mjs", ".sql")
GENERATED = ("frontend/lib/api/schema.d.ts", "contract/openapi.json")
LOCKFILES = ("package-lock.json", "uv.lock")
MAX_NEW_FILE_LINES = 500


@dataclass(frozen=True)
class Finding:
    """One problem in the diff. Blocks fail the gate; flags go to a person."""

    severity: str  # "block" or "flag"
    rule: str
    path: str
    detail: str


def added_lines(diff_text: str) -> dict[str, list[str]]:
    """Map each file in a unified diff to its added lines."""
    added: dict[str, list[str]] = {}
    current: str | None = None
    for line in diff_text.splitlines():
        if line.startswith("+++ "):
            target = line[4:]
            current = target[2:] if target.startswith("b/") else None
            if current is not None:
                added.setdefault(current, [])
        elif current and line.startswith("+") and not line.startswith("+++"):
            added[current].append(line[1:])
    return added


def _skip_size_check(path: str) -> bool:
    return path in GENERATED or path.endswith(LOCKFILES)


def scan(
    diff_text: str,
    changed: list[str],
    deleted: list[str],
    reapproved_spec: str = "",
) -> list[Finding]:
    """Every finding for a diff, given the changed and deleted file lists.

    ``reapproved_spec`` is the folder of a spec a person reapproved mid-job, if
    any. Changes under it are flagged for a person instead of blocking: the
    reapproval already authorised them.
    """
    findings: list[Finding] = []
    for path, lines in added_lines(diff_text).items():
        if path.endswith(CODE_SUFFIXES) and path not in GENERATED:
            findings += _suppressions(path, lines)
        if not _skip_size_check(path) and len(lines) > MAX_NEW_FILE_LINES:
            findings.append(Finding("flag", "large-change", path, f"{len(lines)} lines added"))
    findings += [
        Finding("block", "test-deleted", path, "a test file was deleted")
        for path in deleted
        if paths.is_test(path)
    ]
    findings += _protected(changed + deleted, reapproved_spec)
    return findings


def _suppressions(path: str, lines: list[str]) -> list[Finding]:
    return [
        Finding("block", rule, path, line.strip()[:120])
        for line in lines
        for rule, pattern in SUPPRESSIONS.items()
        if pattern.search(line)
    ]


def _protected(touched: list[str], reapproved_spec: str = "") -> list[Finding]:
    findings = []
    for path in touched:
        if paths.matches(path, paths.SECRET_GLOBS):
            findings.append(Finding("block", "secret-file", path, "local secrets file"))
        elif reapproved_spec and path.startswith(reapproved_spec):
            findings.append(
                Finding("flag", "spec-reapproved", path, "changed and reapproved; confirm")
            )
        elif paths.matches(path, paths.LOCKED_GLOBS):
            findings.append(Finding("block", "locked-path", path, "must not change"))
        elif paths.matches(path, paths.SENSITIVE_GLOBS):
            findings.append(Finding("flag", "sensitive-path", path, "needs a person"))
    return findings


def tests_changed_after(changed_since_tests: list[str]) -> list[Finding]:
    """Builders may not touch tests once the test stage is done."""
    return [
        Finding("block", "tests-changed-by-builder", path, "only the test-writer edits tests")
        for path in changed_since_tests
        if paths.is_test(path)
    ]
