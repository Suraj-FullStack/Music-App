"""Music Playlist Sorter - a console-based playlist management application.

Documented coursework project (Python 3.10+).  The package is split into
shallow, single-purpose modules so each concern can be tested in isolation:

======================  ===================================================
Module                  Responsibility
======================  ===================================================
``errors``              Exception hierarchy shared by every layer
``utils``               Pure helper functions (normalisation, natural sort)
``clock``               Injectable time source (real vs manual)
``models``              ``Song``, ``Playlist``, ``Library`` domain objects
``auth``                Credential verification and 3-attempt lock-out
``storage``             Atomic JSON persistence and corruption recovery
``fileio``              Playlist import parsing and readable export reports
``services``            Use-case façade (one method per menu option)
``console``             Presentation toolkit (colours, tables, prompts)
``app``                 Login screen + 11-option menu controller
``demo_data``           Realistic demo library used by the demo and tests
======================  ===================================================

Typical programmatic use::

    from playlist_sorter import PlaylistService, build_service

    service = build_service("data/library.json")
    service.add_song("Road Trip", "Africa", "Toto", "Rock")
    service.export_to_file("exports/report.txt")
"""

from __future__ import annotations

from .auth import EXPECTED_USERNAME, LoginManager
from .console import ConsoleUI
from .demo_data import build_demo_playlists, populate_demo_library
from .errors import (
    AccountLockedError,
    AuthenticationError,
    DuplicatePlaylistError,
    DuplicateSongError,
    ImportFileError,
    NotFoundError,
    PlaylistSorterError,
    StorageError,
    ValidationError,
)
from .fileio import PlaylistExporter, PlaylistImporter, parse_playlist_file
from .models import Library, Playlist, Song
from .services import PlaylistService, build_service
from .storage import JsonStorage, MemoryStorage

#: Single source of truth for the released version (also shown in the banner).
__version__ = "1.0.0"

__all__ = [
    "AccountLockedError",
    "AuthenticationError",
    "ConsoleUI",
    "DuplicatePlaylistError",
    "DuplicateSongError",
    "EXPECTED_USERNAME",
    "ImportFileError",
    "JsonStorage",
    "Library",
    "LoginManager",
    "MemoryStorage",
    "NotFoundError",
    "Playlist",
    "PlaylistExporter",
    "PlaylistImporter",
    "PlaylistSorterError",
    "PlaylistService",
    "Song",
    "StorageError",
    "ValidationError",
    "__version__",
    "build_demo_playlists",
    "build_service",
    "parse_playlist_file",
    "populate_demo_library",
]
