"""Small helper functions that are used by more than one module.

Nothing here reads a file or prints anything, so each function is easy to test
on its own.
"""

import re
from datetime import datetime

_EXTRA_SPACES = re.compile(r"\s+")
_PUNCTUATION = re.compile(r"[^\w\s]")
_NUMBER = re.compile(r"(\d+)")
_UNSAFE = re.compile(r"[^A-Za-z0-9._-]+")


def normalise(text: str) -> str:
    """Return a version of ``text`` that is easy to compare.

    ``text`` is lower-cased and its punctuation and extra spaces are removed,
    so "Africa!" and "  africa " both become "africa".  This is what makes the
    duplicate check ignore capital letters and punctuation.
    """
    text = str(text).casefold()
    text = _PUNCTUATION.sub(" ", text)
    return _EXTRA_SPACES.sub(" ", text).strip()


def sort_key(text: str) -> list[tuple[int, int, str]]:
    """Return a key for sorting names the way a person would read them.

    Numbers inside ``text`` are compared as numbers, so "Track 2" is listed
    before "Track 10" instead of after it.  Each piece of the text becomes a
    tuple: numbers and words are tagged differently so they never get compared
    with each other.
    """
    key: list[tuple[int, int, str]] = []
    for part in _NUMBER.split(str(text).casefold()):
        if part.isdigit():
            key.append((1, int(part), ""))
        else:
            key.append((0, 0, part))
    return key


def cell(text: str, width: int, align: str = "left") -> str:
    """Return ``text`` shortened and padded to exactly ``width`` characters.

    Long values are cut and end with "...", which keeps the tables in the
    console and in the export file lined up.  ``align`` is "left" to pad on
    the right (the usual case) or "right" for numbers, which reads better at
    the right-hand edge of a column.
    """
    text = str(text)
    if len(text) > width:
        text = text[: max(0, width - 3)] + "..."
    if align == "right":
        return text.rjust(width)
    return text.ljust(width)


def now_text() -> str:
    """Return the current date and time as "YYYY-MM-DD HH:MM:SS"."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def safe_filename(name: str, fallback: str = "playlists") -> str:
    """Turn text into a file name that works on every operating system.

    ``name`` is the text to convert, and ``fallback`` is returned when nothing
    usable is left (for example when the name was only punctuation).
    """
    cleaned = _UNSAFE.sub("_", str(name)).strip("._-")
    return cleaned[:60] or fallback


def plural(count: int, word: str, plural_word: str | None = None) -> str:
    """Return "1 song" or "3 songs".

    ``count`` decides which form is used.  ``word`` is the singular form and
    ``plural_word`` the plural, which is only needed for words that do not
    simply add an "s" (for example "1 duplicate" / "2 duplicates").
    """
    if count == 1:
        return f"1 {word}"
    return f"{count} {plural_word or word + 's'}"
