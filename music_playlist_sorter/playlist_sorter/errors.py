"""Exception hierarchy for the Music Playlist Sorter.

A single, shallow hierarchy is used so that the user interface can translate
*any* expected failure into a friendly console message while unexpected
programming errors (``TypeError``, ``KeyError`` ...) still surface as bugs::

    PlaylistSorterError
    ├── ValidationError          invalid user input / malformed data
    │   └── DuplicateSongError   the same song would exist twice in a playlist
    ├── NotFoundError            playlist or song does not exist
    │   └── DuplicatePlaylistError  playlist name already taken
    ├── StorageError             the JSON data file cannot be read or written
    ├── ImportFileError          the "download playlist" source file is bad
    ├── AuthenticationError      wrong username or password
    │   └── AccountLockedError   too many failures, temporary lock-out
    └── SessionTerminated        the user closed the input stream (Ctrl-D)
"""

from __future__ import annotations


class PlaylistSorterError(Exception):
    """Base class for every *expected* error raised by the application."""


class ValidationError(PlaylistSorterError):
    """User input or imported data violates a business rule.

    Parameters
    ----------
    message:
        Human readable explanation shown to the user.
    field:
        Optional name of the offending input field; useful for tests and for
        the user interface to highlight which prompt to repeat.
    """

    def __init__(self, message: str, field: str | None = None) -> None:
        super().__init__(message)
        self.field = field


class DuplicateSongError(ValidationError):
    """Raised when adding/changing a song would duplicate an existing entry."""


class NotFoundError(PlaylistSorterError):
    """Raised when a requested playlist or song cannot be located."""


class DuplicatePlaylistError(ValidationError):
    """Raised when creating/renaming a playlist to a name already in use."""


class StorageError(PlaylistSorterError):
    """Raised when the persistence layer cannot read or write its data file."""


class ImportFileError(PlaylistSorterError):
    """Raised when a playlist source file is missing, unreadable or malformed."""


class AuthenticationError(PlaylistSorterError):
    """Raised when the supplied credentials are not valid."""


class AccountLockedError(AuthenticationError):
    """Raised while the account is temporarily locked after failed attempts.

    Parameters
    ----------
    message:
        Human readable explanation including the remaining lock time.
    remaining_seconds:
        Number of seconds the caller must wait before trying again.
    """

    def __init__(self, message: str, remaining_seconds: int) -> None:
        super().__init__(message)
        self.remaining_seconds = remaining_seconds


class SessionTerminated(PlaylistSorterError):
    """Raised internally when the input stream ends (e.g. Ctrl-D / EOF)."""
