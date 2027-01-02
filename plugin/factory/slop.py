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
    "sqlfluff-noqa": re.compile(r"--\s*(noqa|sqlfluff:)"),
    "squawk-ignore-file": re.compile(r"squawk-ignore-file"),
    "nosec": re.compile(r"#\s*nosec"),
    "swallowed-error": re.compile(r"except[^:]*:\s*pass\s*$|\bcatch\s*(\([^)]*\))?\s*\{\s*\}"),
    "coverage-exclusion": re.compile(r"pragma:\s*no\s*cover|\b(istanbul|c8|v8)\s+ignore\b"),
}
# Skips one check of one migration statement. A spec can need that, such as for
# dropping a column, so a person confirms it before merge.
SQUAWK_IGNORE = re.compile(r"squawk-ignore(?!-file)\b")
# An error handler opened on one added line and left empty on the next. A
# comment on either line explains the handler, so it is not flagged.
PY_EXCEPT_OPEN = re.compile(r"^\s*except\b[^:#]*:\s*$")
JS_CATCH_OPEN = re.compile(r"\bcatch\s*(\([^)]*\))?\s*\{\s*$")
JS_SUFFIXES = (".ts", ".tsx", ".mts", ".js", ".mjs")
# Shapes of real credentials, checked on every added line of every file.
CREDENTIALS = {
    "private key": re.compile(r"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----"),
    "AWS access key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "GitHub token": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}|\bgithub_pat_[A-Za-z0-9_]{22,}"),
    "Slack token": re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}"),
    "API secret key": re.compile(r"\bsk-[A-Za-z0-9_-]{20,}|\bsk_live_[A-Za-z0-9]{20,}"),
    "Azure account key": re.compile(r"AccountKey=[A-Za-z0-9+/]{40,}"),
}
CODE_SUFFIXES = (".py", ".ts", ".tsx", ".mts", ".js", ".mjs", ".sql")
# Limits in backend/pyproject.toml; next to dependencies, so the file is not locked.
LIMITS_FILE = "backend/pyproject.toml"
LIMITS = re.compile(
    r"^[+-]\s*(fail_under|omit|exclude_(also|lines)|max-(complexity|statements)|"
    r"(extend-)?(select|ignore|per-file-ignores))\s*=|^[+-]\s*\[.*per-file-ignores\]"
)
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


def _changed_limits(diff_text: str) -> list[Finding]:
    """Lines that change what ruff or coverage demand, whether added or removed."""
    findings, inside = [], False
    for line in diff_text.splitlines():
        if line.startswith("diff --git "):
            inside = line.endswith(f" b/{LIMITS_FILE}")
        elif inside and LIMITS.match(line):
            findings.append(Finding("block", "limit-changed", LIMITS_FILE, line[:120]))
    return findings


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
            findings += _suppressions(path, lines) + _empty_handlers(path, lines)
            findings += _skipped_migration_checks(path, lines)
        findings += _credentials(path, lines)
        if not _skip_size_check(path) and len(lines) > MAX_NEW_FILE_LINES:
            findings.append(Finding("flag", "large-change", path, f"{len(lines)} lines added"))
    findings += [
        Finding("block", "test-deleted", path, "a test file was deleted")
        for path in deleted
        if paths.is_test(path)
    ]
    findings += _changed_limits(diff_text)
    findings += _protected(changed + deleted, reapproved_spec)
    return findings


def _suppressions(path: str, lines: list[str]) -> list[Finding]:
    return [
        Finding("block", rule, path, line.strip()[:120])
        for line in lines
        for rule, pattern in SUPPRESSIONS.items()
        if pattern.search(line)
    ]


def _skipped_migration_checks(path: str, lines: list[str]) -> list[Finding]:
    return [
        Finding("flag", "squawk-ignore", path, line.strip()[:120])
        for line in lines
        if SQUAWK_IGNORE.search(line)
    ]


def _empty_handlers(path: str, lines: list[str]) -> list[Finding]:
    """`except X:` then `pass`, or `catch (e) {` then `}`, on consecutive added lines.

    Added lines of separate hunks sit side by side in ``lines``; that rare
    false pairing is accepted, since a person reads every flag.
    """
    findings = []
    for line, after in zip(lines, [*lines[1:], ""], strict=True):
        empty_py = (
            path.endswith(".py")
            and PY_EXCEPT_OPEN.search(line)
            and after.strip()
            in (
                "pass",
                "...",
            )
        )
        empty_js = path.endswith(JS_SUFFIXES) and JS_CATCH_OPEN.search(line)
        if empty_py or (empty_js and after.strip().startswith("}")):
            findings.append(Finding("block", "swallowed-error", path, line.strip()[:120]))
    return findings


def _credentials(path: str, lines: list[str]) -> list[Finding]:
    """Added lines that hold something shaped like a real credential.

    The finding names the kind of credential, never the line, so the secret
    is not copied into the gate report or the pull request.
    """
    if path in GENERATED or path.endswith(LOCKFILES):
        return []
    return [
        Finding("block", "credential", path, f"a likely {kind} on an added line")
        for line in lines
        for kind, pattern in CREDENTIALS.items()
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
        elif paths.matches(path, paths.AZURE_SETUP_GLOBS):
            # The pull request shows the rule and the path only, so the rule says what to do.
            detail = "a person runs `task azure:setup` again after the merge"
            findings.append(Finding("flag", "rerun-azure-setup-after-merge", path, detail))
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
