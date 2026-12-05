"""Stateless helper functions shared by the domain, storage and UI layers.

The helpers deliberately avoid any I/O so they are trivially unit-testable:

* :func:`normalize_text` - canonical form used for case/punctuation
  insensitive comparisons (duplicate detection, playlist look-ups).
* :func:`sort_key` - human friendly ("natural") sort key so that
  ``Track 2`` sorts before ``Track 10``.
* :func:`display_width` / :func:`pad` - Unicode aware column padding used by
  the plain-text exporter so exported reports line up neatly.
* :func:`utc_now_iso` - single source of timestamps for records and reports.
* :func:`safe_filename` - turns arbitrary text into a portable file name.
"""

from __future__ import annotations

import re
import unicodedata
from datetime import datetime, timezone

#: Collapses any run of whitespace (spaces, tabs, newlines) into one space.
_WHITESPACE_RE = re.compile(r"\s+")

#: Matches characters that should not participate in fuzzy comparison.
#: ``\w`` keeps letters, digits and underscore; everything else is replaced.
_PUNCTUATION_RE = re.compile(r"[^\w\s]", re.UNICODE)

#: Leading articles ignored when sorting so "The Beatles" files under "B".
_LEADING_ARTICLE_RE = re.compile(r"^(?:the|a|an)\s+", re.IGNORECASE)

#: Characters that are unsafe in cross-platform file names.
_UNSAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")

#: Splits a string into text and number chunks (used for natural sorting).
_DIGIT_CHUNK_RE = re.compile(r"(\d+)")


def normalize_text(value: str) -> str:
    """Return a comparison-friendly form of ``value``.

    The transformation is: Unicode case-fold, remove punctuation, collapse
    whitespace and trim.  ``"  Hey  Jude! "`` and ``"hey jude"`` both become
    ``"hey jude"``, which is how duplicate songs are detected.

    Parameters
    ----------
    value:
        Raw text supplied by the user or read from a file.

    Returns
    -------
    str
        The normalised text (possibly an empty string).
    """
    if value is None:
        return ""
    folded = str(value).casefold()
    without_punctuation = _PUNCTUATION_RE.sub(" ", folded)
    return _WHITESPACE_RE.sub(" ", without_punctuation).strip()


def sort_key(value: str) -> tuple[tuple[int, int, str], ...]:
    """Build a natural, case-insensitive sort key for titles and names.

    Numbers embedded in the text are compared numerically (``2`` < ``10``) and
    a leading article ("The", "A", "An") is ignored so that alphabetical
    listings behave like a librarian would expect.

    Parameters
    ----------
    value:
        Playlist name, song title or singer name.

    Returns
    -------
    tuple
        A tuple of homogeneous ``(kind, number, text)`` triples that Python
        can compare without raising ``TypeError``.
    """
    cleaned = _LEADING_ARTICLE_RE.sub("", normalize_text(value))
    key: list[tuple[int, int, str]] = []
    for chunk in _DIGIT_CHUNK_RE.split(cleaned):
        if not chunk:
            continue
        if chunk.isdigit():
            # kind 1 sorts after kind 0 only when text and numbers mix, which
            # keeps the comparison total and deterministic.
            key.append((1, int(chunk), ""))
        else:
            key.append((0, 0, chunk))
    return tuple(key)


def display_width(text: str) -> int:
    """Return the number of terminal columns ``text`` occupies.

    East-Asian wide characters count as two columns and combining marks as
    zero, which keeps exported tables aligned for non-Latin titles.
    """
    width = 0
    for char in text:
        if unicodedata.combining(char):
            continue
        width += 2 if unicodedata.east_asian_width(char) in {"W", "F"} else 1
    return width


def truncate(text: str, width: int) -> str:
    """Shorten ``text`` to at most ``width`` display columns.

    A single-character ellipsis (``…``) is appended when truncation occurs so
    the reader knows data was elided.  ``width`` must be at least 1.
    """
    if width <= 0:
        return ""
    if display_width(text) <= width:
        return text
    if width == 1:
        return "…"
    limit = width - 1
    result = []
    used = 0
    for char in text:
        char_width = 0 if unicodedata.combining(char) else (
            2 if unicodedata.east_asian_width(char) in {"W", "F"} else 1
        )
        if used + char_width > limit:
            break
        result.append(char)
        used += char_width
    return "".join(result) + "…"


def pad(text: str, width: int, align: str = "left") -> str:
    """Pad ``text`` to ``width`` display columns.

    Parameters
    ----------
    text:
        Cell content; it is truncated with :func:`truncate` when too long.
    width:
        Target column width in terminal columns.
    align:
        ``"left"`` (default), ``"right"`` or ``"center"``.
    """
    text = truncate(str(text), width)
    missing = max(0, width - display_width(text))
    if align == "right":
        return " " * missing + text
    if align == "center":
        left = missing // 2
        return " " * left + text + " " * (missing - left)
    return text + " " * missing


def utc_now_iso() -> str:
    """Return the current UTC time as ``YYYY-MM-DD HH:MM:SS``.

    Stored timestamps use UTC (and are labelled as such in reports) so a data
    file produced on one machine is unambiguous on another.
    """
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def safe_filename(name: str, fallback: str = "playlists") -> str:
    """Convert arbitrary text into a conservative, portable base file name.

    Runs of unusual characters collapse to a single underscore, leading and
    trailing dots/underscores are removed, and an empty result falls back to
    ``fallback``.  The extension is *not* added by this function.
    """
    cleaned = _UNSAFE_FILENAME_RE.sub("_", name).strip("._-")
    cleaned = cleaned[:60]
    return cleaned or fallback


def pluralise(count: int, singular: str, plural: str | None = None) -> str:
    """Return ``"1 song"`` / ``"3 songs"`` style text for user messages."""
    word = singular if count == 1 else (plural or f"{singular}s")
    return f"{count} {word}"


def format_seconds_as_clock(total_seconds: float) -> str:
    """Format a duration as ``M:SS`` (or ``H:MM:SS`` beyond one hour)."""
    total = int(max(0, round(total_seconds)))
    hours, remainder = divmod(total, 3600)
    minutes, seconds = divmod(remainder, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{seconds:02d}"
    return f"{minutes}:{seconds:02d}"
