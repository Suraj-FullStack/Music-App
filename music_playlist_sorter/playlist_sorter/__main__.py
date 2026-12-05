"""Allow ``python -m playlist_sorter`` to launch the console application."""

from __future__ import annotations

import sys

from .app import main

if __name__ == "__main__":  # pragma: no cover - exercised by manual runs
    sys.exit(main(sys.argv[1:]))
