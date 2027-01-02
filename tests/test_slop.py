"""Gate scan for shortcuts and protected paths."""

from factory import slop


def diff_adding(path: str, *lines: str) -> str:
    body = "\n".join(f"+{line}" for line in lines)
    return f"diff --git a/{path} b/{path}\n--- a/{path}\n+++ b/{path}\n@@ -0,0 +1 @@\n{body}\n"


def rules(findings: list[slop.Finding]) -> set[tuple[str, str]]:
    return {(f.severity, f.rule) for f in findings}


def test_blocks_suppressions_in_code() -> None:
    diff = diff_adding("backend/app/x.py", "import os  # noqa: F401", "x = 1  # type: ignore")
    assert rules(slop.scan(diff, ["backend/app/x.py"], [])) == {
        ("block", "noqa"),
        ("block", "type-ignore"),
    }


def test_blocks_skipped_and_focused_tests() -> None:
    diff = diff_adding("frontend/a.test.tsx", 'it.only("AC1", () => {})', "@pytest.mark.skip")
    assert {r for _, r in rules(slop.scan(diff, [], []))} == {"skipped-test"}


def test_blocks_swallowed_errors() -> None:
    diff = diff_adding("backend/app/x.py", "    except ValueError: pass")
    assert ("block", "swallowed-error") in rules(slop.scan(diff, [], []))


def test_ignores_suppression_words_outside_code_and_in_generated_files() -> None:
    diff = diff_adding("README.md", "never use # noqa") + diff_adding(
        "frontend/lib/api/schema.d.ts", "// eslint-disable"
    )
    assert slop.scan(diff, [], []) == []


def test_flags_large_changes_but_not_lockfiles() -> None:
    lines = [f"x{i} = {i}" for i in range(501)]
    diff = diff_adding("backend/app/big.py", *lines) + diff_adding(
        "frontend/package-lock.json", *lines
    )
    assert rules(slop.scan(diff, [], [])) == {("flag", "large-change")}


def test_blocks_deleted_tests() -> None:
    assert rules(slop.scan("", [], ["backend/tests/test_x.py"])) == {("block", "test-deleted")}


def test_protected_paths() -> None:
    changed = ["azure-mcp/server.py", "frontend/.env.local", "compose.yml", "backend/app/x.py"]
    assert {(f.severity, f.rule, f.path) for f in slop.scan("", changed, [])} == {
        ("block", "locked-path", "azure-mcp/server.py"),
        ("block", "secret-file", "frontend/.env.local"),
        ("flag", "sensitive-path", "compose.yml"),
    }


def test_a_change_that_only_azure_setup_applies_says_so() -> None:
    changed = [
        "infra/foundation.bicepparam",
        "infra/main.bicep",
        "infra/modules/network.bicep",
        "infra/apps.bicep",
        "infra/setup/setup.py",
    ]
    assert [(f.severity, f.rule) for f in slop.scan("", changed, [])] == [
        *[("flag", "rerun-azure-setup-after-merge")] * 3,
        ("flag", "sensitive-path"),
        ("block", "locked-path"),
    ]


def test_reapproved_spec_is_flagged_not_blocked() -> None:
    """A spec a person reapproved mid-job may change; a person still sees it."""
    changed = [
        "docs/specs/0001-thing/spec.md",
        "docs/specs/0001-thing/egm/design.md",
        "docs/specs/0002-other/spec.md",
        "factory.json",
    ]
    found = {
        (f.severity, f.rule, f.path) for f in slop.scan("", changed, [], "docs/specs/0001-thing/")
    }
    assert found == {
        ("flag", "spec-reapproved", "docs/specs/0001-thing/spec.md"),
        ("flag", "spec-reapproved", "docs/specs/0001-thing/egm/design.md"),
        ("block", "locked-path", "docs/specs/0002-other/spec.md"),
        ("block", "locked-path", "factory.json"),
    }


def test_spec_blocks_when_not_reapproved() -> None:
    found = slop.scan("", ["docs/specs/0001-thing/spec.md"], [])
    assert rules(found) == {("block", "locked-path")}


def test_tests_changed_after_the_test_stage() -> None:
    found = slop.tests_changed_after(["backend/tests/test_x.py", "backend/app/x.py"])
    assert [(f.rule, f.path) for f in found] == [
        ("tests-changed-by-builder", "backend/tests/test_x.py")
    ]


def test_blocks_an_error_handler_left_empty_on_the_next_line() -> None:
    py = diff_adding("backend/app/x.py", "try:", "    go()", "except Exception:", "    pass")
    ts = diff_adding("frontend/lib/x.ts", "try {", "  go()", "} catch (e) {", "}")
    one_line = diff_adding("frontend/lib/y.ts", "try { go() } catch (e) {}")
    for diff in (py, ts, one_line):
        assert ("block", "swallowed-error") in rules(slop.scan(diff, [], []))


def test_an_explained_error_handler_passes() -> None:
    py = diff_adding("backend/app/x.py", "except KeyError:  # optional key", "    pass")
    ts = diff_adding("frontend/lib/x.ts", "} catch { /* no saved state: start empty */ }")
    assert slop.scan(py, [], []) == [] and slop.scan(ts, [], []) == []


def test_blocks_coverage_exclusions() -> None:
    py = diff_adding("backend/app/x.py", "def f():  # pragma: no cover")
    ts = diff_adding("frontend/lib/x.ts", "/* istanbul ignore next */")
    for diff in (py, ts):
        assert ("block", "coverage-exclusion") in rules(slop.scan(diff, [], []))


# Built from pieces, so no scanner mistakes this file for a leak.
FAKE_KEYS = {
    "API secret key": "sk-" + "live_" + "a1B2c3D4e5F6g7H8i9J0k1L2",
    "AWS access key": "AKIA" + "IOSFODNN7EXAMPLE",
    "GitHub token": "ghp_" + "a" * 36,
    "private key": "-----BEGIN " + "RSA PRIVATE KEY-----",
}


def test_blocks_credentials_in_any_file_without_copying_them() -> None:
    for kind, key in FAKE_KEYS.items():
        diff = diff_adding("backend/app/settings.yml", f'api_key: "{key}"')
        findings = slop.scan(diff, [], [])
        assert [(f.rule, f.detail) for f in findings] == [
            ("credential", f"a likely {kind} on an added line")
        ]
        assert key not in findings[0].detail


def test_short_or_placeholder_values_are_not_credentials() -> None:
    diff = diff_adding("backend/app/x.py", 'key = "sk-short"', 'token = os.environ["TOKEN"]')
    assert slop.scan(diff, [], []) == []


def test_blocks_a_changed_limit_whether_added_or_removed() -> None:
    path = slop.LIMITS_FILE
    header = f"diff --git a/{path} b/{path}\n--- a/{path}\n+++ b/{path}\n@@ -1 +1 @@\n"
    for line in ("+fail_under = 50", "-max-complexity = 10", "+[tool.ruff.lint.per-file-ignores]"):
        assert rules(slop.scan(header + line, [path], [])) == {("block", "limit-changed")}
    assert slop.scan(header + '+    "httpx>=0.29.0",', [path], []) == []


def test_blocks_a_change_to_a_standards_check() -> None:
    path = "backend/tests/test_architecture.py"
    assert rules(slop.scan("", [path], [])) == {("block", "locked-path")}


def test_a_skipped_migration_check_goes_to_a_person() -> None:
    path = "db/migrations/V003__drop_email.sql"
    diff = diff_adding(
        path, "-- squawk-ignore ban-drop-column", "ALTER TABLE users DROP COLUMN email;"
    )
    assert rules(slop.scan(diff, [path], [])) == {("flag", "squawk-ignore")}


def test_blocks_switching_the_migration_checks_off() -> None:
    path = "db/migrations/V003__x.sql"
    for line, rule in (
        ("-- squawk-ignore-file", "squawk-ignore-file"),
        ("SELECT 1; -- noqa: LT01", "sqlfluff-noqa"),
        ("-- sqlfluff:rules:off", "sqlfluff-noqa"),
    ):
        assert rules(slop.scan(diff_adding(path, line), [path], [])) == {("block", rule)}
