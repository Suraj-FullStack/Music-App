"""The errors the program raises on purpose.

They all inherit from ``PlaylistError`` so the menu code can catch one base
class, print the message and carry on instead of crashing.
"""


class PlaylistError(Exception):
    """Base class for every problem the program can explain to the user."""


class ValidationError(PlaylistError):
    """Raised when input, or something read from a file, is not valid."""

    def __init__(self, message, field=None):
        """Store the message, and optionally which field caused the problem."""
        super().__init__(message)
        self.field = field


class NotFoundError(PlaylistError):
    """Raised when a playlist or song the user asked for does not exist."""


class FileError(PlaylistError):
    """Raised when a file cannot be read or written."""


class AuthError(PlaylistError):
    """Raised when a login attempt fails."""


class SessionTerminated(Exception):
    """Raised when the user presses Ctrl-D or Ctrl-C to leave the program.

    This is deliberately not a ``PlaylistError``: the menu catches
    ``PlaylistError`` to show a message, and quitting should not be treated as
    an error.
    """
