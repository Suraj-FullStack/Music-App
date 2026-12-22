"""Reading playlists from a file and writing them back out again.

Import
    ``read_playlist_file`` reads a ``.txt``, ``.csv`` or ``.json`` file and
    returns a list of ``Playlist`` objects.  The text format is the easiest to
    make by hand::

        Playlist: Road Trip
        Bohemian Rhapsody | Queen | Rock
        Hotel California | Eagles | Rock

    A line with ``Playlist:`` starts a new playlist.  Song lines are written as
    ``name | singer | genre`` (a comma or a tab works too).  Blank lines and
    lines starting with ``#`` are ignored.

Export
    ``export_library`` writes a readable plain-text report.  It lists each
    playlist with its songs in a table, then finishes with a summary where each
    line is "playlist name: song, song, song" as the brief asks for.  CSV and
    JSON are also available.
"""

import csv
import io
import json
from collections.abc import Iterable
from pathlib import Path

from .errors import FileError, ValidationError
from .models import Playlist, Song
from .utils import cell, now_text, plural

# Widths of the columns in the exported table.  The singer and genre columns
# are wide enough for realistic values such as "Electric Light Orchestra" and
# "Psychedelic Rock", so the report does not cut names short.
W_NUMBER = 3
W_TITLE = 30
W_SINGER = 26
W_GENRE = 16
LINE_WIDTH = 86


# ---------------------------------------------------------------------------
# Importing
# ---------------------------------------------------------------------------
def read_playlist_file(path: str | Path) -> list[Playlist]:
    """Read ``path`` and return the playlists it contains.

    ``path`` may be given as a string or a ``Path``.  The file type is chosen
    from the file extension: ``.csv`` and ``.json`` have their own readers,
    and anything else is read as the text format.
    """
    path = Path(path)
    if not path.exists():
        raise FileError(f"The file '{path}' does not exist.")
    if path.is_dir():
        raise FileError(f"'{path}' is a folder, not a file.")

    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        raise FileError(
            f"'{path}' is not a text file. Please save it as UTF-8."
        ) from None
    except OSError as error:
        raise FileError(f"Could not read '{path}': {error}") from error

    suffix = path.suffix.lower()
    if suffix == ".csv":
        return read_csv(text, path.name)
    if suffix == ".json":
        return read_json(text, path.name)
    return read_text(text, path.stem)


def read_text(text: str, default_name: str = "Imported Playlist") -> list[Playlist]:
    """Read the plain-text playlist format described at the top of this file.

    ``text`` is the whole file as one string.  ``default_name`` is used when a
    file starts with song lines and has no ``Playlist:`` line, so those songs
    still have somewhere to go.
    """
    playlists = []
    current = None

    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue

        if line.lower().startswith("playlist:"):
            name = line.split(":", 1)[1].strip()
            if not name:
                continue
            try:
                new_playlist = Playlist(name)
            except ValidationError:
                # The name is too long or otherwise unusable.  Skip the header
                # rather than aborting the whole file, so one bad line does not
                # throw away everything else that was read correctly.
                current = None
                continue
            # The same playlist can be named more than once in one file; keep
            # adding to the first one instead of creating a duplicate.
            existing = next((p for p in playlists if p.key == new_playlist.key), None)
            if existing is not None:
                current = existing
            else:
                current = new_playlist
                playlists.append(current)
            continue

        fields = _split_fields(line)
        if len(fields) < 2:
            # Not enough information on this line, so skip it rather than stop.
            continue
        name, singer = fields[0], fields[1]
        genre = fields[2] if len(fields) > 2 else "Unknown"

        try:
            song = Song(name, singer, genre)
        except ValidationError:
            continue

        if current is None:
            # Songs before the first "Playlist:" line go into a playlist named
            # after the file.
            current = Playlist(default_name or "Imported Playlist")
            playlists.append(current)

        try:
            current.add_song(song)
        except ValidationError:
            # Most likely a repeated line, so ignore it.
            continue

    playlists = [playlist for playlist in playlists if len(playlist) > 0]
    if not playlists:
        raise FileError(
            "No songs could be read from that file. Song lines look like: "
            "Africa | Toto | Rock"
        )
    return playlists


def _split_fields(line: str) -> list[str]:
    """Split a song line into its parts on ``|``, a tab or a comma."""
    for separator in ("|", "\t", ","):
        if separator in line:
            return [part.strip() for part in line.split(separator)]
    return [line.strip()]


def _cell(row: list[str], index: int | None) -> str:
    """Return the cell at ``index`` in ``row``, or "" if the row is too short.

    ``index`` is the column position, or None when the file has no such
    column.  Short rows are common in hand-written CSV, so they are tolerated
    instead of raising an index error.
    """
    if index is None or index >= len(row):
        return ""
    return row[index].strip()


def read_csv(text: str, source: str = "the CSV file") -> list[Playlist]:
    """Read a CSV file with playlist, song, singer and genre columns.

    ``text`` is the whole file as one string and ``source`` is the name used
    in error messages.  The first row must be a header; the columns are found
    by name, so their order does not matter.
    """
    rows = list(csv.reader(io.StringIO(text)))
    if not rows:
        raise FileError(f"'{source}' is empty.")

    header = [title.strip().lower() for title in rows[0]]
    if "song" not in header and "title" not in header:
        raise FileError(
            f"'{source}' needs a header row such as: playlist,song,singer,genre"
        )

    def column(*names):
        """Return the position of the first column with one of these names."""
        for position, title in enumerate(header):
            if title in names:
                return position
        return None

    i_playlist = column("playlist")
    i_song = column("song", "title")
    i_singer = column("singer", "artist")
    i_genre = column("genre", "type")

    playlists = {}
    last_name = ""
    for row in rows[1:]:
        if not any(field.strip() for field in row):
            continue

        name = _cell(row, i_playlist) or last_name
        if not name:
            continue
        last_name = name

        try:
            if name not in playlists:
                playlists[name] = Playlist(name)
            song = Song(_cell(row, i_song), _cell(row, i_singer), _cell(row, i_genre) or "Unknown")
            playlists[name].add_song(song)
        except ValidationError:
            continue

    result = [playlist for playlist in playlists.values() if len(playlist) > 0]
    if not result:
        raise FileError(f"No songs could be read from '{source}'.")
    return result


def read_json(text: str, source: str = "the JSON file") -> list[Playlist]:
    """Read a JSON playlist file produced by the JSON export.

    ``text`` is the whole file as one string and ``source`` is the name used
    in error messages.
    """
    try:
        data = json.loads(text)
    except json.JSONDecodeError as error:
        raise FileError(
            f"'{source}' is not valid JSON (line {error.lineno})."
        ) from error

    if isinstance(data, dict):
        data = data.get("playlists")
    if not isinstance(data, list):
        raise FileError(f"'{source}' must contain a list of playlists.")

    playlists = []
    for item in data:
        try:
            playlists.append(Playlist.from_dict(item))
        except ValidationError:
            continue
    if not playlists:
        raise FileError(f"'{source}' did not contain any valid playlists.")
    return playlists


# ---------------------------------------------------------------------------
# Exporting
# ---------------------------------------------------------------------------
def render_text(playlists: Iterable[Playlist]) -> str:
    """Return the readable text report for ``playlists``."""
    playlists = list(playlists)
    lines = [
        "=" * LINE_WIDTH,
        " MUSIC PLAYLIST SORTER - PLAYLIST EXPORT",
        "=" * LINE_WIDTH,
        f" Generated : {now_text()}",
        f" Playlists : {len(playlists)}",
        f" Songs     : {sum(len(playlist) for playlist in playlists)}",
        "",
    ]

    for number, playlist in enumerate(playlists, start=1):
        lines.append("-" * LINE_WIDTH)
        lines.append(f" PLAYLIST {number}/{len(playlists)}: {playlist.name}")
        lines.append(f" {plural(len(playlist), 'song')}")
        lines.append("-" * LINE_WIDTH)
        lines.extend(render_table(playlist))
        lines.append("")

    # The summary is the format the brief asks for: one line per playlist,
    # with the playlist name followed by the list of songs.
    lines.append("=" * LINE_WIDTH)
    lines.append(" SUMMARY - one line per playlist")
    lines.append("=" * LINE_WIDTH)
    for playlist in playlists:
        if playlist.songs:
            songs = ", ".join(song.name for song in playlist.songs)
        else:
            songs = "(no songs)"
        lines.append(f"{playlist.name}: {songs}")
    lines.append("=" * LINE_WIDTH)
    return "\n".join(lines) + "\n"


def render_table(playlist: Playlist) -> list[str]:
    """Return the rows of the song table for ``playlist``."""
    header = (
        "  "
        + cell("#", W_NUMBER, "right")
        + "  "
        + cell("SONG", W_TITLE)
        + "  "
        + cell("SINGER", W_SINGER)
        + "  "
        + cell("GENRE", W_GENRE)
    )
    rows = [header, "  " + "-" * (W_NUMBER + W_TITLE + W_SINGER + W_GENRE + 6)]
    if not playlist.songs:
        rows.append("  (this playlist has no songs)")
        return rows

    for number, song in enumerate(playlist.songs, start=1):
        rows.append(
            "  "
            + cell(number, W_NUMBER, "right")
            + "  "
            + cell(song.name, W_TITLE)
            + "  "
            + cell(song.singer, W_SINGER)
            + "  "
            + cell(song.genre, W_GENRE)
        )
    return rows


def render_csv(playlists: Iterable[Playlist]) -> str:
    """Return the playlists as CSV text."""
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["playlist", "position", "song", "singer", "genre"])
    for playlist in playlists:
        if not playlist.songs:
            writer.writerow([playlist.name, 0, "", "", ""])
        for number, song in enumerate(playlist.songs, start=1):
            writer.writerow([playlist.name, number, song.name, song.singer, song.genre])
    return output.getvalue()


def render_json(playlists: Iterable[Playlist]) -> str:
    """Return the playlists as JSON text that ``read_json`` can load again."""
    data = {"playlists": [playlist.to_dict() for playlist in playlists]}
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def export_library(
    playlists: Iterable[Playlist], path: str | Path, fmt: str = "text"
) -> Path:
    """Write ``playlists`` to ``path`` and return the path that was written.

    ``path`` is the file to create and ``fmt`` is "text", "csv" or "json".
    If ``fmt`` is "auto", the format is chosen from the file extension.
    """
    path = Path(path)
    fmt = fmt.lower()
    if fmt == "auto":
        fmt = {".csv": "csv", ".json": "json"}.get(path.suffix.lower(), "text")

    if fmt == "text":
        text = render_text(playlists)
    elif fmt == "csv":
        text = render_csv(playlists)
    elif fmt == "json":
        text = render_json(playlists)
    else:
        raise FileError(f"Unknown export format '{fmt}'.")

    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    except OSError as error:
        raise FileError(f"Could not write '{path}': {error}") from error
    return path
