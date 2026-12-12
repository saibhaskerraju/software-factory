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
