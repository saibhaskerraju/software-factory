"""Launcher for factoryctl; its folder puts the factory package on the import path."""

import sys

from factory.cli import main

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
