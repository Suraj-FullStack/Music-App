"""Lets the program be started with ``python -m playlist_sorter``."""

import sys

from .app import main

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
