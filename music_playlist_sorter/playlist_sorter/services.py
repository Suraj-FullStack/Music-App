"""Application services: the "verbs" of the playlist sorter.

The console user interface never touches model objects directly.  It calls the
:class:`PlaylistService`, which

* loads and saves the library through an injectable storage backend,
* validates and normalises input,
* resolves the user's plain-text references (playlist name, song name or song
  number) to concrete objects,
* and returns small result objects that the UI renders.

Each public method corresponds to exactly one menu option, which keeps the
mapping between the specification and the code easy to demonstrate.  All
expected failures are raised as :class:`~playlist_sorter.errors.PlaylistSorterError`
subclasses; unexpected exceptions are allowed to propagate so real bugs are
visible.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

from .clock import Clock, SystemClock
from .errors import (
    DuplicatePlaylistError,
    DuplicateSongError,
    ImportFileError,
    NotFoundError,
    PlaylistSorterError,
    ValidationError,
)
from .fileio import (
    ImportReport,
    MergeResult,
    PlaylistExporter,
    PlaylistImporter,
    parse_playlist_file,
    parse_playlist_text,
)
from .models import (
    GENRE_SUGGESTIONS,
    DuplicateGroup,
    Library,
    Playlist,
    Song,
    clean_text,
)
from .storage import JsonStorage, MemoryStorage
from .utils import safe_filename, sort_key, utc_now_iso

#: Type alias documenting what the service accepts as a storage backend.
StorageBackend = Any


@dataclass(frozen=True)
class OperationResult:
    """Uniform success envelope returned by mutating service methods.

    Attributes
    ----------
    message:
        Short, user-facing sentence describing what changed.
    details:
        Optional extra lines (e.g. the songs in the affected playlist) that the
        UI prints underneath the message.
    """

    message: str
    details: tuple[str, ...] = ()

    def __str__(self) -> str:
        """Render the message followed by indented detail lines."""
        if not self.details:
            return self.message
        return "\n".join([self.message, *("  " + line for line in self.details)])


@dataclass(frozen=True)
class DuplicateReport:
    """Result of duplicate detection.

    Attributes
    ----------
    groups:
        One entry per duplicated song with every playlist/position it appears
        in.
    playlists:
        Alphabetical list of playlist names that contain a duplicate.
    """

    groups: tuple[DuplicateGroup, ...] = ()
    playlists: tuple[str, ...] = field(default_factory=tuple)

    @property
    def has_duplicates(self) -> bool:
        """Whether any duplicate was found."""
        return bool(self.groups)

    def summary(self) -> str:
        """One-line summary suitable for the console."""
        if not self.groups:
            return "No duplicated songs were found across the playlists."
        return (
            f"Found {len(self.groups)} duplicated song"
            f"{'s' if len(self.groups) != 1 else ''} across "
            f"{len(self.playlists)} playlist{'s' if len(self.playlists) != 1 else ''}: "
            + ", ".join(self.playlists)
            + "."
        )


class PlaylistService:
    """High-level operations over a persisted :class:`Library`.

    Parameters
    ----------
    storage:
        Backend exposing ``load()`` and ``save(library)``.  Defaults to a
        :class:`~playlist_sorter.storage.JsonStorage` at ``data/library.json``.
    clock:
        Time source used for report headers (injected for deterministic tests).
    rng:
        Random number generator used by :meth:`shuffle_songs`; inject a seeded
        :class:`random.Random` to make shuffling reproducible.
    auto_save:
        Persist after every successful mutation.  Tests disable this to assert
        on in-memory state, then call :meth:`save` explicitly.
    """

    def __init__(
        self,
        storage: StorageBackend | None = None,
        *,
        clock: Clock | None = None,
        rng: random.Random | None = None,
        auto_save: bool = True,
    ) -> None:
        self._storage = storage or JsonStorage("data/library.json")
        self._clock = clock or SystemClock()
        self._rng = rng or random.Random()
        self._auto_save = auto_save
        self._library = self._storage.load()

    # -- lifecycle ---------------------------------------------------------
    @property
    def library(self) -> Library:
        """Read-only-ish access to the underlying library (used by the UI)."""
        return self._library

    @property
    def storage(self) -> StorageBackend:
        """The storage backend, exposed for diagnostics/tests."""
        return self._storage

    def reload(self) -> Library:
        """Discard in-memory state and re-read the library from storage."""
        self._library = self._storage.load()
        return self._library

    def save(self) -> None:
        """Persist the current library."""
        self._storage.save(self._library)

    def _commit(self) -> None:
        """Save when auto-save is enabled (called after every mutation)."""
        if self._auto_save:
            self.save()

    # -- queries -----------------------------------------------------------
    def list_playlists(self) -> list[Playlist]:
        """Return every playlist in display order."""
        return self._library.playlists

    def playlist_names(self) -> list[str]:
        """Return the display names of all playlists."""
        return self._library.names

    def get_playlist(self, name: str) -> Playlist:
        """Return a playlist by name or raise :class:`NotFoundError`."""
        return self._library.get_playlist(name)

    def library_stats(self) -> dict[str, int]:
        """Return headline counts used by the dashboard/status line."""
        return {
            "playlists": len(self._library),
            "songs": self._library.total_songs,
            "unique_songs": self._library.unique_song_count,
            "duplicates": len(self._library.find_duplicates()),
        }

    @staticmethod
    def genre_suggestions() -> tuple[str, ...]:
        """Return the genre hints shown by the "add song" prompt."""
        return GENRE_SUGGESTIONS

    # -- playlist operations ----------------------------------------------
    def create_playlist(self, name: str) -> OperationResult:
        """Create an empty playlist.

        Raises
        ------
        DuplicatePlaylistError
            When a playlist with the same normalised name already exists.
        ValidationError
            When the name is blank or too long.
        """
        playlist = self._library.create_playlist(name)
        self._commit()
        return OperationResult(f"Created playlist '{playlist.name}'.")

    def rename_playlist(self, old_name: str, new_name: str) -> OperationResult:
        """Rename an existing playlist; song contents are untouched."""
        playlist = self._library.rename_playlist(old_name, new_name)
        self._commit()
        return OperationResult(f"Renamed playlist to '{playlist.name}'.")

    def remove_playlist(self, name: str) -> OperationResult:
        """Delete a playlist and all of its songs."""
        removed = self._library.remove_playlist(name)
        self._commit()
        return OperationResult(
            f"Removed playlist '{removed.name}' and all of its songs.",
            details=(f"{len(removed)} song(s) deleted.",),
        )

    def sort_playlists(self, reverse: bool = False) -> OperationResult:
        """Sort playlists alphabetically by name (A→Z unless ``reverse``)."""
        if not len(self._library):
            raise NotFoundError("There are no playlists to sort yet.")
        ordered = self._library.sort_playlists(reverse=reverse)
        self._commit()
        direction = "Z→A" if reverse else "A→Z"
        return OperationResult(
            f"Sorted {len(ordered)} playlist(s) by name {direction}.",
            details=tuple(f"{i}. {pl.name}" for i, pl in enumerate(ordered, start=1)),
        )

    # -- song operations ---------------------------------------------------
    def add_song(
        self,
        playlist_name: str,
        song_name: str,
        singer: str,
        genre: str,
    ) -> OperationResult:
        """Add a song to the named playlist.

        Raises
        ------
        NotFoundError
            If the playlist does not exist.
        DuplicateSongError
            If the same title+singer is already in that playlist.
        ValidationError
            For blank/oversized fields.
        """
        playlist = self._library.get_playlist(playlist_name)
        song = Song(name=song_name, singer=singer, genre=genre)
        playlist.add_song(song)
        self._commit()
        return OperationResult(
            f"Added '{song.name}' by {song.singer} to playlist '{playlist.name}'.",
            details=(f"Playlist now contains {len(playlist)} song(s).",),
        )

    def find_song_index(self, playlist_name: str, reference: str | int) -> int:
        """Resolve a song reference to a zero-based index inside a playlist.

        ``reference`` may be a 1-based song number (``"2"``), an exact title or
        ``"Title by Singer"``.  When a title matches several songs (e.g. two
        covers) the ambiguity is reported rather than guessed.

        Raises
        ------
        NotFoundError
            When nothing matches, with the available songs listed.
        ValidationError
            When a title matches more than one song.
        """
        playlist = self._library.get_playlist(playlist_name)

        if isinstance(reference, int):
            number = reference
        else:
            text = str(reference).strip()
            if not text:
                raise ValidationError("Song reference cannot be empty.", field="song name")
            if text.isdigit():
                number = int(text)
                if not 1 <= number <= len(playlist):
                    raise NotFoundError(
                        f"Playlist '{playlist.name}' has songs numbered 1-{len(playlist)}; "
                        f"'{text}' is out of range."
                    )
                return number - 1
            matches = playlist.find_indices(text)
            if not matches:
                available = ", ".join(
                    f"{i}. {song.name}" for i, song in enumerate(playlist.songs, start=1)
                ) or "none"
                raise NotFoundError(
                    f"No song matching '{text}' in playlist '{playlist.name}'. "
                    f"Available: {available}."
                )
            if len(matches) > 1:
                options = ", ".join(
                    f"{index + 1}. {playlist.songs[index].describe()}" for index in matches
                )
                raise ValidationError(
                    f"'{text}' matches {len(matches)} songs ({options}). "
                    "Use the song number or 'Title by Singer'."
                )
            return matches[0]

        if not 1 <= number <= len(playlist):
            raise NotFoundError(
                f"Playlist '{playlist.name}' has songs numbered 1-{len(playlist)}."
            )
        return number - 1

    def change_song(
        self,
        playlist_name: str,
        reference: str | int,
        *,
        new_name: str | None = None,
        new_singer: str | None = None,
        new_genre: str | None = None,
    ) -> OperationResult:
        """Edit a song's title, singer and/or genre.

        Only the supplied fields are changed, which lets the UI offer
        "press Enter to keep the current value" prompts.  The resulting song is
        re-validated and the playlist's duplicate rule is re-checked, so editing
        a song so that it collides with another entry is rejected.
        """
        playlist = self._library.get_playlist(playlist_name)
        index = self.find_song_index(playlist_name, reference)
        original = playlist.songs[index]

        candidate_title = original.name if new_name is None else new_name
        candidate_singer = original.singer if new_singer is None else new_singer
        candidate_genre = original.genre if new_genre is None else new_genre

        if (new_name is None) and (new_singer is None) and (new_genre is None):
            raise ValidationError("No changes were supplied for the song.")

        updated = Song(
            name=candidate_title,
            singer=candidate_singer,
            genre=candidate_genre,
            song_id=original.song_id,
            added_at=original.added_at,
        )
        if updated.comparison_key != original.comparison_key:
            clash = any(
                other.comparison_key == updated.comparison_key
                for position, other in enumerate(playlist.songs)
                if position != index
            )
            if clash:
                raise DuplicateSongError(
                    f"'{updated.name}' by {updated.singer} already exists in "
                    f"playlist '{playlist.name}'."
                )

        playlist.songs[index] = updated
        playlist.touch()
        self._commit()
        changed = []
        if new_name is not None and new_name != original.name:
            changed.append(f"name: '{original.name}' → '{updated.name}'")
        if new_singer is not None and new_singer != original.singer:
            changed.append(f"singer: '{original.singer}' → '{updated.singer}'")
        if new_genre is not None and new_genre != original.genre:
            changed.append(f"genre: '{original.genre}' → '{updated.genre}'")
        return OperationResult(
            f"Updated song {index + 1} in playlist '{playlist.name}'.",
            details=tuple(changed) or ("Values were re-entered unchanged.",),
        )

    def remove_song(self, playlist_name: str, reference: str | int) -> OperationResult:
        """Remove one song from a playlist, identified by number/title."""
        playlist = self._library.get_playlist(playlist_name)
        index = self.find_song_index(playlist_name, reference)
        removed = playlist.remove_at(index)
        self._commit()
        return OperationResult(
            f"Removed '{removed.name}' by {removed.singer} from '{playlist.name}'.",
            details=(f"Playlist now contains {len(playlist)} song(s).",),
        )

    def sort_songs(self, playlist_name: str | None = None, reverse: bool = False) -> OperationResult:
        """Sort songs by title inside one playlist, or inside every playlist.

        Parameters
        ----------
        playlist_name:
            ``None`` (default) sorts every playlist in the library.
        """
        direction = "Z→A" if reverse else "A→Z"
        if playlist_name is not None:
            playlist = self._library.get_playlist(playlist_name)
            if not len(playlist):
                raise ValidationError(f"Playlist '{playlist.name}' has no songs to sort.")
            playlist.sort_songs(reverse=reverse)
            self._commit()
            return OperationResult(
                f"Sorted {len(playlist)} song(s) in '{playlist.name}' by name {direction}.",
                details=tuple(
                    f"{i}. {song.name}" for i, song in enumerate(playlist.songs, start=1)
                ),
            )

        if not self._library.total_songs:
            raise NotFoundError("There are no songs to sort yet.")
        touched = 0
        for playlist in self._library:
            if len(playlist):
                playlist.sort_songs(reverse=reverse)
                touched += 1
        self._commit()
        return OperationResult(
            f"Sorted songs by name {direction} in {touched} playlist(s)."
        )

    def shuffle_songs(self, playlist_name: str | None = None) -> OperationResult:
        """Randomly shuffle songs in one playlist or in every playlist."""
        if playlist_name is not None:
            playlist = self._library.get_playlist(playlist_name)
            if len(playlist) < 2:
                raise ValidationError(
                    f"Playlist '{playlist.name}' needs at least 2 songs to shuffle."
                )
            before = [song.song_id for song in playlist.songs]
            playlist.shuffle(self._rng)
            # With very small playlists a shuffle can legitimately be a no-op;
            # retry a bounded number of times so the demo always shows change.
            attempts = 0
            while [song.song_id for song in playlist.songs] == before and attempts < 8:
                playlist.shuffle(self._rng)
                attempts += 1
            self._commit()
            return OperationResult(
                f"Shuffled {len(playlist)} song(s) in '{playlist.name}'.",
                details=tuple(
                    f"{i}. {song.name}" for i, song in enumerate(playlist.songs, start=1)
                ),
            )

        if not self._library.total_songs:
            raise NotFoundError("There are no songs to shuffle yet.")
        shuffled = 0
        for playlist in self._library:
            if len(playlist) >= 2:
                playlist.shuffle(self._rng)
                shuffled += 1
        self._commit()
        return OperationResult(f"Shuffled songs in {shuffled} playlist(s).")

    def move_song(
        self, playlist_name: str, reference: str | int, new_position: int
    ) -> OperationResult:
        """Move a song to a different 1-based position within its playlist."""
        playlist = self._library.get_playlist(playlist_name)
        index = self.find_song_index(playlist_name, reference)
        if not 1 <= new_position <= len(playlist):
            raise ValidationError(
                f"Position must be between 1 and {len(playlist)}."
            )
        song = playlist.songs.pop(index)
        playlist.songs.insert(new_position - 1, song)
        playlist.touch()
        self._commit()
        return OperationResult(
            f"Moved '{song.name}' to position {new_position} in '{playlist.name}'."
        )

    # -- duplicate detection ----------------------------------------------
    def find_duplicates(self) -> DuplicateReport:
        """Return every song that appears in more than one playlist."""
        groups = self._library.find_duplicates()
        names = sorted(
            {name for group in groups for name in group.playlist_names}, key=sort_key
        )
        return DuplicateReport(groups=tuple(groups), playlists=tuple(names))

    def find_song_everywhere(self, query: str) -> list[tuple[str, int, Song]]:
        """Return ``(playlist, 1-based position, song)`` for every match.

        This powers the "where is this song?" helper and the richer duplicate
        output.
        """
        clean_text(query, "song name")
        hits: list[tuple[str, int, Song]] = []
        for playlist in self._library:
            for position, song in enumerate(playlist.songs, start=1):
                if song.matches(query):
                    hits.append((playlist.name, position, song))
        return hits

    # -- import / export ---------------------------------------------------
    def import_from_file(self, path: str | Path) -> tuple[ImportReport, MergeResult]:
        """Download/import a playlist file and merge it into the library.

        Returns
        -------
        tuple[ImportReport, MergeResult]
            The parsed report and a description of the merged changes.
        """
        report = parse_playlist_file(path)
        importer = PlaylistImporter(self._library)
        merged = importer.merge(report)
        self._commit()
        return report, merged

    def import_from_text(self, content: str, source_name: str = "pasted-text") -> tuple[ImportReport, MergeResult]:
        """Import playlist text supplied directly (used by tests/demo)."""
        report = parse_playlist_text(content, source_name=source_name)
        importer = PlaylistImporter(self._library)
        merged = importer.merge(report)
        self._commit()
        return report, merged

    def export_to_file(
        self,
        path: str | Path | None = None,
        *,
        fmt: str = "text",
        playlist_name: str | None = None,
    ) -> Path:
        """Export one or all playlists to ``path``.

        Parameters
        ----------
        path:
            Destination file.  Defaults to
            ``exports/playlists_<timestamp>.txt`` under the current directory.
        fmt:
            ``"text"`` (default), ``"csv"``, ``"json"`` or ``"auto"``.
        playlist_name:
            Export only this playlist instead of the whole library.
        """
        exporter = PlaylistExporter(self._library)
        selection: Iterable[Playlist] = self._library.playlists
        if playlist_name is not None:
            selection = [self._library.get_playlist(playlist_name)]
        selection = list(selection)

        if not selection:
            raise NotFoundError("There are no playlists to export.")

        if path is None:
            extension = {"csv": ".csv", "json": ".json"}.get(fmt.casefold(), ".txt")
            stem = safe_filename(playlist_name) if playlist_name else "playlists"
            stamp = self._clock.now().strftime("%Y%m%d-%H%M%S")
            path = Path("exports") / f"{stem}_{stamp}{extension}"

        return exporter.export_to_file(path, fmt=fmt, playlists=selection)

    def preview_export(self, playlist_name: str | None = None) -> str:
        """Return the text report as a string (for on-screen preview)."""
        exporter = PlaylistExporter(self._library)
        selection = (
            [self._library.get_playlist(playlist_name)]
            if playlist_name is not None
            else self._library.playlists
        )
        return exporter.to_text(
            selection, generated_at=self._clock.now().strftime("%Y-%m-%d %H:%M:%S")
        )

    # -- testing / demo support -------------------------------------------
    @classmethod
    def in_memory(
        cls,
        *,
        clock: Clock | None = None,
        rng: random.Random | None = None,
        seed: int | None = 1234,
    ) -> "PlaylistService":
        """Build a service backed by :class:`MemoryStorage` (no file I/O).

        Useful for pytest fixtures and for ``--ephemeral`` demo runs.
        """
        return cls(
            MemoryStorage(),
            clock=clock or SystemClock(),
            rng=rng or random.Random(seed),
            auto_save=False,
        )

    def reset_data(self) -> None:
        """Delete every playlist (used by tests and ``--reset``)."""
        self._library = Library()
        self._commit()


def build_service(path: str | Path | None = None, **kwargs) -> PlaylistService:
    """Construct a :class:`PlaylistService` over a JSON file.

    Parameters
    ----------
    path:
        Data file location; ``None`` uses ``data/library.json``.
    **kwargs:
        Forwarded to :class:`PlaylistService` (``clock``, ``rng``, ``auto_save``).
    """
    storage = JsonStorage(path or "data/library.json")
    return PlaylistService(storage, **kwargs)
