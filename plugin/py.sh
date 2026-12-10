#!/bin/sh
# Run a factory script with Python 3.12+, whatever it is called on this machine:
# python3 (Linux, macOS), python or py (Windows), else uv's managed Python.
# Windows has a `python3` that only opens the Store, so every candidate is tried.
export PYTHONUTF8=1
for candidate in python3 python py; do
  if command -v "$candidate" > /dev/null 2>&1 &&
    "$candidate" -c 'import sys; sys.exit(sys.version_info < (3, 12))' > /dev/null 2>&1; then
    exec "$candidate" "$@"
  fi
done
if command -v uv > /dev/null 2>&1; then
  exec uv run --no-project --quiet --python 3.12 python "$@"
fi
echo "factory: Python 3.12 or newer not found. Install it (Windows: winget install Python.Python.3.12) or uv." >&2
exit 1
