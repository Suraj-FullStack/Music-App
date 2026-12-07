"""Domain model: :class:`Song`, :class:`Playlist` and :class:`Library`.

The model is intentionally free of console, file-system and authentication
concerns: it can be unit-tested in isolation and is the single owner of the
rules that define *valid* music data.  Higher layers (services) orchestrate
these objects, while the storage layer only knows their ``to_dict`` /
``from_dict`` representation.

Invariants enforced here
------------------------
1. Every exposed text field is trimmed and non-empty.
2. A playlist may not contain the same song (same title + singer) twice.
3. Playlist names are unique across the library, compared case- and
   punctuation-insensitively (``"Road Trip!"`` collides with ``"road trip"``).
4. Adding or removing songs refreshes the playlist's ``updated_at`` stamp.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable, Iterator

from .errors import (
    DuplicatePlaylistError,
    DuplicateSongError,
    NotFoundError,
    ValidationError,
)
from .utils import normalize_text, sort_key, utc_now_iso

#: Maximum accepted length for any single text field (title, singer, genre).
MAX_FIELD_LENGTH = 120

#: Maximum accepted playlist name length.
MAX_PLAYLIST_NAME_LENGTH = 60

#: Handy genre examples shown by the "add song" prompt.  Users are *not*
#: restricted to this list - it is guidance only.
GENRE_SUGGESTIONS = (
    "Pop", "Rock", "Hip-Hop", "R&B", "Jazz", "Classical",
    "Electronic", "Country", "Reggae", "Afrobeats", "Soundtrack", "Other",
)


def clean_text(value: Any, label: str, max_length: int = MAX_FIELD_LENGTH) -> str:
    """Validate and normalise a free-text field.

    Parameters
    ----------
    value:
        Raw value supplied by a user, an importer or a JSON file.
    label:
        Field name used in the error message (e.g. ``"song name"``).
    max_length:
        Hard upper bound; longer input is rejected rather than truncated so a
        user typo is never silently swallowed.

    Returns
    -------
    str
        Trimmed text with internal whitespace runs collapsed to one space.

    Raises
    ------
    ValidationError
        If the value is missing, not text, or outside 1..``max_length`` chars.
    """
    if value is None:
        raise ValidationError(f"{label.capitalize()} is required.", field=label)
    if not isinstance(value, str):
        raise ValidationError(f"{label.capitalize()} must be text.", field=label)
    collapsed = " ".join(value.split())
    if not collapsed:
        raise ValidationError(f"{label.capitalize()} cannot be empty.", field=label)
    if len(collapsed) > max_length:
        raise ValidationError(
            f"{label.capitalize()} must be at most {max_length} characters "
            f"(received {len(collapsed)}).",
            field=label,
        )
    return collapsed


@dataclass
class Song:
    """A single track stored inside a playlist.

    Attributes
    ----------
    name:
        Song title, e.g. ``"Bohemian Rhapsody"``.
    singer:
        Performing artist, e.g. ``"Queen"``.
    genre:
        Song type/genre, e.g. ``"Rock"``.
    song_id:
        Short unique identifier used by reports and audit logs.
    added_at:
        UTC timestamp (``YYYY-MM-DD HH:MM:SS``) of insertion.
    """

    name: str
    singer: str
    genre: str
    song_id: str = ""
    added_at: str = ""

    def __post_init__(self) -> None:
        """Validate and canonicalise every field after construction."""
        self.name = clean_text(self.name, "song name")
        self.singer = clean_text(self.singer, "singer name")
        self.genre = clean_text(self.genre, "genre", max_length=40)
        if not self.song_id:
            # 10 hex chars ≈ 40 bits - ample for a single library, short enough
            # to keep report lines tidy.
            from uuid import uuid4

            self.song_id = uuid4().hex[:10]
        if not self.added_at:
            self.added_at = utc_now_iso()

    # -- identity ----------------------------------------------------------
    @property
    def comparison_key(self) -> tuple[str, str]:
        """Key used for duplicate detection: normalised title **and** singer.

        Genre is deliberately excluded: the same recording re-tagged as
        "Pop" instead of "Pop/Rock" is still the same song.
        """
        return (normalize_text(self.name), normalize_text(self.singer))

    def matches(self, query: str) -> bool:
        """Return ``True`` when ``query`` identifies this song.

        A song matches on its title alone, or on ``"title by singer"`` which
        disambiguates covers with identical titles.
        """
        needle = normalize_text(query)
        if not needle:
            return False
        return needle in {
            normalize_text(self.name),
            normalize_text(f"{self.name} by {self.singer}"),
            normalize_text(f"{self.name} - {self.singer}"),
        }

    def describe(self) -> str:
        """Return a one-line human readable summary."""
        return f"{self.name} — {self.singer} ({self.genre})"

    # -- serialisation -----------------------------------------------------
    def to_dict(self) -> dict[str, str]:
        """Return a JSON-serialisable representation of the song."""
        return {
            "song_id": self.song_id,
            "name": self.name,
            "singer": self.singer,
            "genre": self.genre,
            "added_at": self.added_at,
        }

    @classmethod
    def from_dict(cls, data: Any) -> "Song":
        """Rebuild a song from stored JSON, raising :class:`ValidationError`.

        Missing optional keys (``song_id``, ``added_at``) are regenerated so
        hand-written or legacy files remain importable.
        """
        if not isinstance(data, dict):
            raise ValidationError("A song record must be a JSON object.")
        try:
            name = data["name"]
            singer = data["singer"]
            genre = data.get("genre", "Unknown")
        except KeyError as missing:
            raise ValidationError(
                f"Song record is missing the required field {missing.args[0]!r}."
            ) from None
        song = cls(
            name=name,
            singer=singer,
            genre=genre,
            song_id=str(data.get("song_id", "")),
            added_at=str(data.get("added_at", "")),
        )
        return song


@dataclass
class Playlist:
    """An ordered collection of songs with a unique display name.

    Attributes
    ----------
    name:
        Display name shown to the user (unique, case-insensitive).
    songs:
        Songs in user-defined order; index 0 is the first track.
    created_at / updated_at:
        UTC timestamps maintained automatically.
    """

    name: str
    songs: list[Song] = field(default_factory=list)
    created_at: str = ""
    updated_at: str = ""

    def __post_init__(self) -> None:
        """Validate the name, timestamp and every song in the initial list."""
        self.name = clean_text(self.name, "playlist name", MAX_PLAYLIST_NAME_LENGTH)
        timestamp = utc_now_iso()
        self.created_at = self.created_at or timestamp
        self.updated_at = self.updated_at or self.created_at
        # Defensive copy plus validation of externally supplied songs.
        validated: list[Song] = []
        seen: set[tuple[str, str]] = set()
        for item in self.songs:
            song = item if isinstance(item, Song) else Song.from_dict(item)
            if song.comparison_key in seen:
                raise DuplicateSongError(
                    f"'{song.name}' by {song.singer} appears twice in "
                    f"playlist '{self.name}'."
                )
            seen.add(song.comparison_key)
            validated.append(song)
        self.songs = validated

    # -- container protocol ------------------------------------------------
    def __len__(self) -> int:
        """Number of songs in the playlist."""
        return len(self.songs)

    def __iter__(self) -> Iterator[Song]:
        """Iterate over songs in their stored order."""
        for song in self.songs:
            yield song

    def __bool__(self) -> bool:
        """A playlist is truthy even when empty (it exists)."""
        return True

    @property
    def normalised_name(self) -> str:
        """Name used for case-insensitive look-ups and uniqueness checks."""
        return normalize_text(self.name)

    # -- mutations ---------------------------------------------------------
    def touch(self) -> None:
        """Refresh the ``updated_at`` timestamp after a mutation."""
        self.updated_at = utc_now_iso()

    def add_song(self, song: Song) -> Song:
        """Append ``song`` if the playlist does not already contain it.

        Raises
        ------
        DuplicateSongError
            When title+singer already exist in *this* playlist.
        """
        if any(existing.comparison_key == song.comparison_key for existing in self.songs):
            raise DuplicateSongError(
                f"'{song.name}' by {song.singer} is already in playlist "
                f"'{self.name}'. Use 'Change song details' to edit it."
            )
        self.songs.append(song)
        self.touch()
        return song

    def remove_at(self, index: int) -> Song:
        """Remove and return the song at zero-based ``index``.

        Raises
        ------
        NotFoundError
            If ``index`` is outside the valid range.
        """
        if not 0 <= index < len(self.songs):
            raise NotFoundError(
                f"Playlist '{self.name}' has no song number {index + 1}."
            )
        removed = self.songs.pop(index)
        self.touch()
        return removed

    def find_indices(self, query: str) -> list[int]:
        """Return zero-based indices of songs matching ``query``."""
        return [index for index, song in enumerate(self.songs) if song.matches(query)]

    def sorted_by_name(self, reverse: bool = False) -> list[Song]:
        """Return songs ordered by title using natural, case-insensitive order."""
        return sorted(self.songs, key=lambda song: (sort_key(song.name), sort_key(song.singer)), reverse=reverse)

    def sort_songs(self, reverse: bool = False) -> None:
        """Sort the playlist in place by song title (A→Z by default)."""
        self.songs = self.sorted_by_name(reverse=reverse)
        self.touch()

    def shuffle(self, rng: Any = None) -> None:
        """Randomly permute the song order.

        Parameters
        ----------
        rng:
            Optional ``random.Random`` instance (or compatible object exposing
            ``shuffle``); injecting one makes tests reproducible.
        """
        if rng is None:
            import random as _random

            rng = _random
        rng.shuffle(self.songs)
        self.touch()

    def rename(self, new_name: str) -> None:
        """Change the display name after validating it."""
        self.name = clean_text(new_name, "playlist name", MAX_PLAYLIST_NAME_LENGTH)
        self.touch()

    # -- serialisation -----------------------------------------------------
    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serialisable representation of the playlist."""
        return {
            "name": self.name,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "songs": [song.to_dict() for song in self.songs],
        }

    @classmethod
    def from_dict(cls, data: Any) -> "Playlist":
        """Rebuild a playlist (and its songs) from stored JSON."""
        if not isinstance(data, dict):
            raise ValidationError("A playlist record must be a JSON object.")
        if "name" not in data:
            raise ValidationError("A playlist record is missing its 'name'.")
        raw_songs = data.get("songs", [])
        if not isinstance(raw_songs, list):
            raise ValidationError(
                f"Playlist '{data.get('name')}' has a non-list 'songs' value."
            )
        return cls(
            name=data["name"],
            songs=[Song.from_dict(item) for item in raw_songs],
            created_at=str(data.get("created_at", "")),
            updated_at=str(data.get("updated_at", "")),
        )


@dataclass(frozen=True)
class SongOccurrence:
    """Where a particular song appears: playlist, 1-based position, song."""

    playlist: str
    position: int
    song: Song


@dataclass(frozen=True)
class DuplicateGroup:
    """A song that occurs in two or more different playlists."""

    occurrence_key: tuple[str, str]
    occurrences: tuple[SongOccurrence, ...]

    @property
    def song(self) -> Song:
        """Representative song record (the first occurrence found)."""
        return self.occurrences[0].song

    @property
    def playlist_names(self) -> tuple[str, ...]:
        """Names of every playlist containing the duplicated song."""
        return tuple(occurrence.playlist for occurrence in self.occurrences)

    @property
    def count(self) -> int:
        """How many playlists contain the song."""
        return len(self.occurrences)


class Library:
    """The complete set of playlists owned by the application.

    Playlists are stored in a ``dict`` keyed by their normalised name, which
    gives O(1) look-ups while Python's insertion order preserves the order in
    which playlists were created (or last sorted).
    """

    def __init__(self, playlists: Iterable[Playlist] | None = None) -> None:
        self._playlists: dict[str, Playlist] = {}
        for playlist in playlists or ():
            self._register(playlist)

    # -- internals ---------------------------------------------------------
    def _register(self, playlist: Playlist) -> None:
        """Insert a playlist, enforcing case-insensitive name uniqueness."""
        key = playlist.normalised_name
        if key in self._playlists:
            raise DuplicatePlaylistError(
                f"A playlist named '{playlist.name}' already exists."
            )
        self._playlists[key] = playlist

    # -- queries -----------------------------------------------------------
    @property
    def playlists(self) -> list[Playlist]:
        """Playlists in current display order."""
        return list(self._playlists.values())

    @property
    def names(self) -> list[str]:
        """Display names of all playlists in current order."""
        return [playlist.name for playlist in self._playlists.values()]

    @property
    def total_songs(self) -> int:
        """Total number of song entries across every playlist."""
        return sum(len(playlist) for playlist in self._playlists.values())

    @property
    def unique_song_count(self) -> int:
        """Number of distinct title+singer pairs in the library."""
        keys = {
            song.comparison_key
            for playlist in self._playlists.values()
            for song in playlist.songs
        }
        return len(keys)

    def __len__(self) -> int:
        """Number of playlists in the library."""
        return len(self._playlists)

    def __iter__(self) -> Iterator[Playlist]:
        """Iterate over playlists in display order."""
        for playlist in self._playlists.values():
            yield playlist

    def has_playlist(self, name: str) -> bool:
        """Return ``True`` if a playlist with a matching name exists."""
        return normalize_text(name) in self._playlists

    def get_playlist(self, name: str) -> Playlist:
        """Return the playlist matching ``name``.

        Raises
        ------
        NotFoundError
            When no playlist matches; the message lists available names to
            help the user recover without leaving the operation.
        """
        key = normalize_text(name)
        if not key:
            raise ValidationError("Playlist name cannot be empty.", field="playlist name")
        try:
            return self._playlists[key]
        except KeyError:
            available = ", ".join(self.names) or "none yet"
            raise NotFoundError(
                f"No playlist named '{name}' was found. Available playlists: {available}."
            ) from None

    def create_playlist(self, name: str) -> Playlist:
        """Create and register a new empty playlist (raises if name taken)."""
        playlist = Playlist(name=name)
        self._register(playlist)
        return playlist

    def rename_playlist(self, old_name: str, new_name: str) -> Playlist:
        """Rename a playlist while keeping library-wide uniqueness.

        Renaming to a different case of the same name (``"rock"`` → ``"Rock"``)
        is allowed and simply restyles the display name.
        """
        playlist = self.get_playlist(old_name)
        cleaned = clean_text(new_name, "playlist name", MAX_PLAYLIST_NAME_LENGTH)
        new_key = normalize_text(cleaned)
        old_key = playlist.normalised_name
        if new_key != old_key and new_key in self._playlists:
            raise DuplicatePlaylistError(
                f"A playlist named '{cleaned}' already exists."
            )
        # Re-key the dict entry to keep look-ups consistent with the new name.
        if new_key != old_key:
            del self._playlists[old_key]
            playlist.rename(cleaned)
            self._playlists[new_key] = playlist
        else:
            playlist.rename(cleaned)
        return playlist

    def remove_playlist(self, name: str) -> Playlist:
        """Remove a playlist and every song it contains; return the removed object."""
        playlist = self.get_playlist(name)
        del self._playlists[playlist.normalised_name]
        return playlist

    # -- operations --------------------------------------------------------
    def sort_playlists(self, reverse: bool = False) -> list[Playlist]:
        """Sort playlists alphabetically in place and return the new order.

        Parameters
        ----------
        reverse:
            ``False`` (default) gives A→Z, ``True`` gives Z→A.
        """
        self._playlists = dict(
            sorted(
                self._playlists.items(),
                key=lambda item: sort_key(item[1].name),
                reverse=reverse,
            )
        )
        return self.playlists

    def find_duplicates(self) -> list[DuplicateGroup]:
        """Find songs that appear in more than one playlist.

        Returns
        -------
        list[DuplicateGroup]
            One group per duplicated song, ordered alphabetically by title.
            Each group lists every playlist and 1-based position where the
            song occurs, so the UI can print full evidence.
        """
        index: dict[tuple[str, str], list[SongOccurrence]] = {}
        for playlist in self._playlists.values():
            for position, song in enumerate(playlist.songs, start=1):
                index.setdefault(song.comparison_key, []).append(
                    SongOccurrence(playlist=playlist.name, position=position, song=song)
                )
        groups = [
            DuplicateGroup(occurrence_key=key, occurrences=tuple(occurrences))
            for key, occurrences in index.items()
            if len({occ.playlist for occ in occurrences}) > 1
        ]
        return sorted(groups, key=lambda group: (sort_key(group.song.name), sort_key(group.song.singer)))

    def playlists_with_duplicates(self) -> list[str]:
        """Names of playlists that contain at least one duplicated song."""
        names: set[str] = set()
        for group in self.find_duplicates():
            names.update(group.playlist_names)
        return sorted(names, key=sort_key)

    # -- serialisation -----------------------------------------------------
    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serialisable snapshot of the whole library."""
        return {
            "schema_version": 1,
            "saved_at": utc_now_iso(),
            "playlists": [playlist.to_dict() for playlist in self._playlists.values()],
        }

    @classmethod
    def from_dict(cls, data: Any) -> "Library":
        """Rebuild a library from a stored JSON document.

        Raises
        ------
        ValidationError
            If the document structure is not a valid library snapshot.
        """
        if not isinstance(data, dict):
            raise ValidationError("The data file must contain a JSON object.")
        raw_playlists = data.get("playlists")
        if raw_playlists is None:
            raise ValidationError("The data file is missing the 'playlists' list.")
        if not isinstance(raw_playlists, list):
            raise ValidationError("The 'playlists' value must be a list.")
        playlists = [Playlist.from_dict(item) for item in raw_playlists]
        try:
            return cls(playlists)
        except DuplicatePlaylistError as duplicate:
            raise ValidationError(str(duplicate)) from None
