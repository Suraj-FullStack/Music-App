"""Reading playlists from files ("download") and writing readable reports.

Two directions are supported:

Import (:func:`parse_playlist_text`, :func:`parse_playlist_csv`,
:func:`parse_playlist_json`, :class:`PlaylistImporter`)
    Turn a user-supplied file into validated :class:`~playlist_sorter.models.Playlist`
    objects.  Every problem is reported with its line number instead of
    crashing, and recoverable problems (a duplicated line) are skipped and
    listed in the resulting :class:`ImportReport`.

Export (:class:`PlaylistExporter`)
    Produce a plain-text report that is easy to read on screen or in a text
    editor: a header block with totals, one clearly ruled section per playlist
    listing every song in a padded table, and a final one-line-per-playlist
    summary ("playlist name followed by the list of songs") as required by the
    brief.  CSV and JSON exports are provided for interoperability.

Text file grammar (``.txt`` / ``.playlist``)
-------------------------------------------
::

    # Lines starting with # are comments.
    # A playlist starts with a "Playlist:" header line.
    Playlist: Road Trip

    # Song lines are  song | singer | genre  (a tab also works as separator)
    Bohemian Rhapsody | Queen | Rock
    Hotel California | Eagles | Rock

    Playlist: Chill Vibes
    Sunset | The Midnight | Synthwave

Rules: a song line must have at least a title and a singer (genre defaults to
``Unknown``); blank lines are ignored; a song line before the first header is
placed in a playlist named after the file (``default_playlist``).
"""

from __future__ import annotations

import csv
import io
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Sequence

from .errors import ImportFileError, ValidationError
from .models import Library, Playlist, Song, clean_text
from .utils import pad, pluralise, sort_key, utc_now_iso

#: Characters accepted as field separators inside a song line.
FIELD_SEPARATORS = ("|", "\t")

#: How many characters of a column header/table to render.
_COL_RANK = 3
_COL_TITLE = 32
_COL_SINGER = 22
_COL_GENRE = 14

#: Width of the decorative rule used in the text report.
_RULE_CHAR = "-"
_RULE_WIDTH = 78


# ---------------------------------------------------------------------------
# Import report
# ---------------------------------------------------------------------------
@dataclass
class ImportIssue:
    """A recoverable problem found while importing one line of a file."""

    line_number: int
    message: str
    raw: str = ""

    def __str__(self) -> str:
        """Render as ``line 7: message``."""
        return f"line {self.line_number}: {self.message}"


@dataclass
class ImportReport:
    """Outcome of importing a file.

    Attributes
    ----------
    playlists:
        Validated playlists ready to be merged into the library.
    issues:
        Recoverable problems (skipped duplicate lines, blank titles, ...).
    source:
        File name the data came from, shown in the UI confirmation.
    """

    playlists: list[Playlist] = field(default_factory=list)
    issues: list[ImportIssue] = field(default_factory=list)
    source: str = ""

    @property
    def song_count(self) -> int:
        """Total number of songs successfully parsed."""
        return sum(len(playlist) for playlist in self.playlists)

    @property
    def playlist_count(self) -> int:
        """Number of playlists successfully parsed."""
        return len(self.playlists)

    @property
    def has_issues(self) -> bool:
        """Whether any recoverable problem was recorded."""
        return bool(self.issues)

    def summary(self) -> str:
        """One-line human summary of the import."""
        parts = [
            pluralise(self.playlist_count, "playlist"),
            pluralise(self.song_count, "song"),
        ]
        text = f"Read {', '.join(parts)} from '{self.source}'"
        if self.issues:
            text += f" ({pluralise(len(self.issues), 'line')} skipped)"
        return text + "."


# ---------------------------------------------------------------------------
# Parsing helpers
# ---------------------------------------------------------------------------
def _split_song_line(line: str) -> list[str]:
    """Split a song line on the first recognised separator.

    ``"A | B | C"`` → ``["A", "B", "C"]``; a tab separator is also accepted.
    Returns a single-element list when no separator is present so the caller
    can produce an informative error.
    """
    for separator in FIELD_SEPARATORS:
        if separator in line:
            return [part.strip() for part in line.split(separator)]
    return [line.strip()]


def _song_from_fields(fields: Sequence[str], line_number: int) -> Song:
    """Build a :class:`Song` from parsed fields or raise with line context."""
    if len(fields) < 2 or not fields[0] or not fields[1]:
        raise ValidationError(
            "expected 'song name | singer | genre'", field=f"line {line_number}"
        )
    if len(fields) > 3:
        raise ValidationError(
            "too many '|' separated values (expected title | singer | genre)",
            field=f"line {line_number}",
        )
    title, singer = fields[0], fields[1]
    genre = fields[2] if len(fields) == 3 and fields[2] else "Unknown"
    return Song(name=title, singer=singer, genre=genre)


def parse_playlist_text(
    content: str,
    *,
    source_name: str = "<text>",
    default_playlist: str | None = None,
) -> ImportReport:
    """Parse the documented plain-text playlist format.

    Parameters
    ----------
    content:
        Full file text.
    source_name:
        Used in messages and as the fallback playlist name.
    default_playlist:
        Playlist that receives song lines appearing before any ``Playlist:``
        header.  Defaults to the file stem (``source_name`` without extension).

    Returns
    -------
    ImportReport
        Parsed playlists plus a list of skipped-line issues.

    Raises
    ------
    ImportFileError
        If no playlists/songs could be read at all, or a playlist header is
        empty.
    """
    report = ImportReport(source=source_name)
    stem = Path(source_name).stem
    # A pseudo-name such as "<text>" is not a sensible playlist title, so fall
    # back to a friendly default in that case.
    if not stem or stem.startswith("<"):
        stem = "Imported Playlist"
    fallback = default_playlist or stem
    current: Playlist | None = None

    for line_number, raw_line in enumerate(content.splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue

        # Playlist header ---------------------------------------------------
        # ``Playlist:`` is matched case-insensitively and allows extra spaces.
        if line.casefold().startswith("playlist:"):
            header_value = line.split(":", 1)[1].strip()
            if not header_value:
                report.issues.append(
                    ImportIssue(line_number, "empty playlist name after 'Playlist:'", line)
                )
                current = None
                continue
            try:
                current = Playlist(name=header_value)
            except ValidationError as exc:
                report.issues.append(ImportIssue(line_number, str(exc), line))
                current = None
                continue
            report.playlists.append(current)
            continue

        # Song line ---------------------------------------------------------
        target = current
        if target is None:
            # Songs before any header go to the fallback playlist, created
            # lazily so files with headers never gain an empty extra playlist.
            target = next(
                (pl for pl in report.playlists if pl.name == fallback), None
            )
            if target is None:
                target = Playlist(name=fallback)
                report.playlists.append(target)
                current = target

        try:
            song = _song_from_fields(_split_song_line(line), line_number)
        except ValidationError as exc:
            report.issues.append(ImportIssue(line_number, str(exc), line))
            continue

        try:
            target.add_song(song)
        except ValidationError as exc:
            report.issues.append(ImportIssue(line_number, str(exc), line))

    # Drop playlists that ended up empty because every song line failed.
    report.playlists = [pl for pl in report.playlists if len(pl) > 0]
    if not report.playlists:
        detail = f" ({report.issues[0]})" if report.issues else ""
        raise ImportFileError(
            f"No playlists could be read from '{source_name}'{detail}. "
            "Expected lines such as 'Song name | Singer | Genre'."
        )
    return report


def parse_playlist_csv(content: str, *, source_name: str = "<csv>") -> ImportReport:
    """Parse a CSV file with ``playlist,song,singer,genre`` columns.

    The header row is optional but, when present, may use any capitalisation;
    columns are located by name.  Rows missing a playlist name inherit the
    previous row's playlist, which makes hand-edited spreadsheets convenient.
    """
    report = ImportReport(source=source_name)
    reader = csv.reader(io.StringIO(content))
    rows = list(reader)
    if not rows:
        raise ImportFileError(f"'{source_name}' is empty.")

    header = [cell.strip().casefold() for cell in rows[0]]
    known = {"playlist", "song", "title", "singer", "artist", "genre", "type"}
    if not known.intersection(header):
        raise ImportFileError(
            f"'{source_name}' has no recognisable header row. Expected columns "
            "such as: playlist, song, singer, genre."
        )

    def column(*names: str) -> int | None:
        """Return the index of the first header matching ``names``."""
        for index, cell in enumerate(header):
            if cell in names:
                return index
        return None

    idx_playlist = column("playlist")
    idx_song = column("song", "title")
    idx_singer = column("singer", "artist")
    idx_genre = column("genre", "type")
    if idx_song is None or idx_singer is None:
        raise ImportFileError(
            f"'{source_name}' must contain 'song' (or 'title') and 'singer' columns."
        )

    named: dict[str, Playlist] = {}
    current_name = ""
    for row_number, row in enumerate(rows[1:], start=2):
        if not row or not any(cell.strip() for cell in row):
            continue
        cells = [cell.strip() for cell in row]

        def cell_at(index: int | None) -> str:
            """Safely read a cell, tolerating short rows."""
            if index is None or index >= len(cells):
                return ""
            return cells[index]

        playlist_name = cell_at(idx_playlist) or current_name
        if not playlist_name:
            report.issues.append(
                ImportIssue(row_number, "row has no playlist name", ",".join(cells))
            )
            continue

        try:
            if playlist_name not in named:
                named[playlist_name] = Playlist(name=playlist_name)
                report.playlists.append(named[playlist_name])
            current_name = named[playlist_name].name
            song = Song(
                name=cell_at(idx_song),
                singer=cell_at(idx_singer),
                genre=cell_at(idx_genre) or "Unknown",
            )
            named[playlist_name].add_song(song)
        except ValidationError as exc:
            report.issues.append(ImportIssue(row_number, str(exc), ",".join(cells)))

    report.playlists = [pl for pl in report.playlists if len(pl) > 0]
    if not report.playlists:
        raise ImportFileError(f"No usable rows were found in '{source_name}'.")
    return report


def parse_playlist_json(content: str, *, source_name: str = "<json>") -> ImportReport:
    """Parse a JSON snapshot (the format produced by the JSON exporter).

    Accepts either a full library document ``{"playlists": [...]}`` or a bare
    list of playlist objects.
    """
    try:
        document = json.loads(content)
    except json.JSONDecodeError as exc:
        raise ImportFileError(
            f"'{source_name}' is not valid JSON (line {exc.lineno}, column {exc.colno})."
        ) from exc

    if isinstance(document, dict):
        raw_playlists = document.get("playlists")
    else:
        raw_playlists = document
    if not isinstance(raw_playlists, list):
        raise ImportFileError(
            f"'{source_name}' must contain a 'playlists' list."
        )

    report = ImportReport(source=source_name)
    for index, item in enumerate(raw_playlists, start=1):
        try:
            playlist = Playlist.from_dict(item)
        except ValidationError as exc:
            report.issues.append(ImportIssue(index, str(exc)))
            continue
        report.playlists.append(playlist)

    if not report.playlists:
        raise ImportFileError(f"'{source_name}' contained no valid playlists.")
    return report


def parse_playlist_file(path: str | Path, **kwargs) -> ImportReport:
    """Read ``path`` and dispatch to the parser matching its extension.

    Supported extensions: ``.txt`` / ``.playlist`` / ``.md`` (text grammar),
    ``.csv`` (CSV), ``.json`` (JSON snapshot).  Anything else is tried as text.
    """
    file_path = Path(path)
    try:
        content = file_path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise ImportFileError(f"File '{file_path}' does not exist.") from exc
    except IsADirectoryError as exc:
        raise ImportFileError(f"'{file_path}' is a folder, not a file.") from exc
    except UnicodeDecodeError as exc:
        raise ImportFileError(
            f"'{file_path}' is not UTF-8 text; please save it as UTF-8."
        ) from exc
    except OSError as exc:
        raise ImportFileError(f"Cannot read '{file_path}': {exc}") from exc

    suffix = file_path.suffix.casefold()
    kwargs.setdefault("source_name", file_path.name)
    if suffix == ".csv":
        return parse_playlist_csv(content, **kwargs)
    if suffix == ".json":
        return parse_playlist_json(content, **kwargs)
    return parse_playlist_text(content, **kwargs)


@dataclass
class MergeResult:
    """What happened when imported playlists were merged into the library."""

    created: list[str] = field(default_factory=list)
    updated: list[str] = field(default_factory=list)
    songs_added: int = 0
    songs_skipped: int = 0
    issues: list[str] = field(default_factory=list)

    def summary(self) -> str:
        """One-line summary of the merge."""
        parts = [
            pluralise(len(self.created), "new playlist"),
            pluralise(len(self.updated), "existing playlist"),
            pluralise(self.songs_added, "song") + " added",
        ]
        if self.songs_skipped:
            parts.append(pluralise(self.songs_skipped, "duplicate song") + " skipped")
        return ", ".join(parts) + "."


class PlaylistImporter:
    """Merge :class:`ImportReport` results into a live :class:`Library`.

    Importing never destroys data: an imported playlist whose name already
    exists is **merged** (new songs appended, duplicates skipped) rather than
    overwriting the user's playlist.
    """

    def __init__(self, library: Library) -> None:
        self._library = library

    def merge(self, report: ImportReport) -> MergeResult:
        """Apply ``report`` to the library and describe what changed."""
        result = MergeResult()
        for incoming in report.playlists:
            if self._library.has_playlist(incoming.name):
                target = self._library.get_playlist(incoming.name)
                result.updated.append(target.name)
            else:
                target = self._library.create_playlist(incoming.name)
                result.created.append(target.name)
            for song in incoming:
                try:
                    target.add_song(Song(
                        name=song.name,
                        singer=song.singer,
                        genre=song.genre,
                        added_at=song.added_at,
                    ))
                    result.songs_added += 1
                except ValidationError:
                    result.songs_skipped += 1
        result.issues = [str(issue) for issue in report.issues]
        return result


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------
class PlaylistExporter:
    """Render a library (or a subset) as a readable text report or CSV/JSON."""

    def __init__(self, library: Library) -> None:
        self._library = library

    # -- helpers -----------------------------------------------------------
    @staticmethod
    def _rule(char: str = _RULE_CHAR, width: int = _RULE_WIDTH) -> str:
        """Return a horizontal rule of the requested character and width."""
        return char * width

    def _song_table(self, playlist: Playlist) -> list[str]:
        """Build the padded table rows for one playlist."""
        rows = [
            "  "
            + pad("#", _COL_RANK, "right")
            + "  "
            + pad("SONG", _COL_TITLE)
            + "  "
            + pad("SINGER", _COL_SINGER)
            + "  "
            + pad("GENRE", _COL_GENRE),
            "  "
            + pad("-" * _COL_RANK, _COL_RANK, "right")
            + "  "
            + pad("-" * _COL_TITLE, _COL_TITLE)
            + "  "
            + pad("-" * _COL_SINGER, _COL_SINGER)
            + "  "
            + pad("-" * _COL_GENRE, _COL_GENRE),
        ]
        for position, song in enumerate(playlist.songs, start=1):
            rows.append(
                "  "
                + pad(str(position), _COL_RANK, "right")
                + "  "
                + pad(song.name, _COL_TITLE)
                + "  "
                + pad(song.singer, _COL_SINGER)
                + "  "
                + pad(song.genre, _COL_GENRE)
            )
        if not playlist.songs:
            rows.append("  (no songs in this playlist)")
        return rows

    def _one_line_summary(self, playlist: Playlist) -> str:
        """Render ``Playlist: song 1, song 2, ...`` on a single line."""
        if not playlist.songs:
            listing = "(empty)"
        else:
            listing = ", ".join(f"{song.name} — {song.singer}" for song in playlist.songs)
        return f"{playlist.name}: {listing}"

    # -- text --------------------------------------------------------------
    def to_text(
        self,
        playlists: Iterable[Playlist] | None = None,
        *,
        include_summary: bool = True,
        generated_at: str | None = None,
    ) -> str:
        """Return the human-readable text report.

        Parameters
        ----------
        playlists:
            Subset to export; defaults to every playlist in the library.
        include_summary:
            Append the one-line-per-playlist summary block.
        generated_at:
            Override the "Generated" timestamp (tests pass a fixed value).
        """
        selection = list(playlists) if playlists is not None else self._library.playlists
        song_total = sum(len(pl) for pl in selection)
        lines: list[str] = [
            self._rule("="),
            " MUSIC PLAYLIST SORTER — PLAYLIST EXPORT",
            self._rule("="),
            f" Generated  : {generated_at or utc_now_iso()} UTC",
            f" Playlists  : {len(selection)}",
            f" Songs      : {song_total}",
            "",
        ]

        if not selection:
            lines += [" No playlists to export.", self._rule("="), ""]
            return "\n".join(lines)

        for index, playlist in enumerate(selection, start=1):
            lines += [
                self._rule(),
                f" PLAYLIST {index}/{len(selection)} : {playlist.name}",
                f" Created: {playlist.created_at} | Updated: {playlist.updated_at} "
                f"| Songs: {len(playlist)}",
                self._rule(),
                *self._song_table(playlist),
                "",
            ]

        if include_summary:
            lines += [self._rule("="), " SUMMARY — each line is one playlist", self._rule("=")]
            lines += [self._one_line_summary(pl) for pl in selection]
            lines += [self._rule("="), ""]
        return "\n".join(lines)

    # -- csv ---------------------------------------------------------------
    def to_csv(self, playlists: Iterable[Playlist] | None = None) -> str:
        """Return a CSV with columns ``playlist,position,song,singer,genre``."""
        selection = list(playlists) if playlists is not None else self._library.playlists
        buffer = io.StringIO()
        writer = csv.writer(buffer, lineterminator="\n")
        writer.writerow(["playlist", "position", "song", "singer", "genre"])
        for playlist in selection:
            if not playlist.songs:
                writer.writerow([playlist.name, 0, "", "", ""])
                continue
            for position, song in enumerate(playlist.songs, start=1):
                writer.writerow([playlist.name, position, song.name, song.singer, song.genre])
        return buffer.getvalue()

    # -- json --------------------------------------------------------------
    def to_json(self, playlists: Iterable[Playlist] | None = None) -> str:
        """Return a JSON snapshot that :func:`parse_playlist_json` can re-read."""
        selection = list(playlists) if playlists is not None else self._library.playlists
        document = {
            "schema_version": 1,
            "exported_at": utc_now_iso(),
            "playlists": [playlist.to_dict() for playlist in selection],
        }
        return json.dumps(document, indent=2, ensure_ascii=False) + "\n"

    # -- file writing ------------------------------------------------------
    def export_to_file(
        self,
        path: str | Path,
        *,
        fmt: str = "text",
        playlists: Iterable[Playlist] | None = None,
    ) -> Path:
        """Write the report to ``path`` and return it.

        Parameters
        ----------
        fmt:
            ``"text"`` (default), ``"csv"`` or ``"json"``.  If ``"auto"``, the
            format is inferred from the file extension.

        Raises
        ------
        ImportFileError
            When the path cannot be written (used for both directions because
            the message is about the file, not the data).
        """
        target = Path(path)
        chosen = fmt.casefold()
        if chosen == "auto":
            # Infer from the extension; anything unrecognised falls back to text.
            suffix = target.suffix.casefold()
            chosen = {".csv": "csv", ".json": "json"}.get(suffix, "text")
        if chosen == "text":
            content = self.to_text(playlists)
        elif chosen == "csv":
            content = self.to_csv(playlists)
        elif chosen == "json":
            content = self.to_json(playlists)
        else:
            raise ImportFileError(f"Unknown export format '{fmt}'.")

        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
        except OSError as exc:
            raise ImportFileError(f"Cannot write '{target}': {exc}") from exc
        return target


def sort_playlists_by_name(playlists: Iterable[Playlist]) -> list[Playlist]:
    """Return ``playlists`` sorted alphabetically by display name."""
    return sorted(playlists, key=lambda playlist: sort_key(playlist.name))
