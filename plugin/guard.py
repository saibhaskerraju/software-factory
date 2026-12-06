"""Launcher for the PreToolUse guard hook."""

import sys

from factory.guard import main

if __name__ == "__main__":
    sys.exit(main(sys.stdin.read()))
