"""Launcher for the SubagentStop usage hook."""

import sys

from factory.usage import main

if __name__ == "__main__":
    sys.exit(main(sys.stdin.read()))
