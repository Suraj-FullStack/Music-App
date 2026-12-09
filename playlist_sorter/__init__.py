"""Music Playlist Sorter - a console-based coursework project.

The program is split into small modules, each with one job:

=================  =========================================================
errors.py          the exceptions the program raises on purpose
utils.py           small helpers (tidying text, sorting, padding)
models.py          Song, Playlist, Library - the data and the rules
auth.py            checking the username and password, and the lock-out
storage.py         saving the library to a JSON file and loading it back
fileio.py          reading playlists from a file and exporting them
ui.py              everything that prints text or asks the user a question
app.py             the login screen and the numbered menu
=================  =========================================================

Run it with ``python -m playlist_sorter`` from the project folder.
"""

from .app import MusicPlaylistApp, main
from .auth import Login
from .errors import PlaylistError, ValidationError
from .models import Library, Playlist, Song

__all__ = [
    "MusicPlaylistApp",
    "main",
    "Login",
    "PlaylistError",
    "ValidationError",
    "Library",
    "Playlist",
    "Song",
]
