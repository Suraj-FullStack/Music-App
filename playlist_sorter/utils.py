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


def normalise(text):
    """Return a version of ``text`` that is easy to compare.

    Everything is lower-cased and punctuation and extra spaces are removed, so
    "Africa!" and "  africa " both become "africa".  This is what makes the
    duplicate check ignore capital letters and punctuation.
    """
    text = str(text).casefold()
    text = _PUNCTUATION.sub(" ", text)
    return _EXTRA_SPACES.sub(" ", text).strip()


def sort_key(text):
    """Return a key for sorting names the way a person would read them.

    Numbers inside the text are compared as numbers, so "Track 2" is listed
    before "Track 10" instead of after it.
    """
    key = []
    for part in _NUMBER.split(str(text).casefold()):
        if part.isdigit():
            key.append((1, int(part), ""))
        else:
            key.append((0, 0, part))
    return key


def cell(text, width, align="left"):
    """Return ``text`` shortened and padded to exactly ``width`` characters.

    Long values are cut and end with "...", which keeps the tables in the
    console and in the export file lined up.
    """
    text = str(text)
    if len(text) > width:
        text = text[: max(0, width - 3)] + "..."
    if align == "right":
        return text.rjust(width)
    return text.ljust(width)


def now_text():
    """Return the current date and time as "YYYY-MM-DD HH:MM:SS"."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def safe_filename(name, fallback="playlists"):
    """Turn text into a file name that works on every operating system."""
    cleaned = _UNSAFE.sub("_", str(name)).strip("._-")
    return cleaned[:60] or fallback


def plural(count, word, plural_word=None):
    """Return "1 song" or "3 songs"."""
    if count == 1:
        return f"1 {word}"
    return f"{count} {plural_word or word + 's'}"
