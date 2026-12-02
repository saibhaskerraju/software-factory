#!/usr/bin/env bash
# PostToolUse hook: run pytest quietly after every Edit/Write.
# - Exits 0 when there are no tests yet (or pytest is unavailable).
# - On failures, prints a short summary to stderr and exits 2 so Claude sees it.
cd "${CLAUDE_PROJECT_DIR:-.}" || exit 0

if ! find . -path ./.git -prune -o \( -name 'test_*.py' -o -name '*_test.py' \) -print -quit | grep -q .; then
  exit 0
fi
python3 -m pytest --version >/dev/null 2>&1 || exit 0

output=$(PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q --no-header -p no:cacheprovider 2>&1)
status=$?

case $status in
  0|5) exit 0 ;;  # 0 = all passed, 5 = no tests collected
  *)
    echo "pytest failed (exit $status):" >&2
    echo "$output" | tail -n 30 >&2
    exit 2
    ;;
esac
