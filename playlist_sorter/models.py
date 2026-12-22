"""The data classes for the playlist sorter.

There are three main classes:

``Song``      one track: name, singer and genre
``Playlist``  an ordered list of songs with a unique name
``Library``   every playlist the program knows about

They hold the rules about what a valid song or playlist is, and they know how
to turn themselves into plain dictionaries so they can be saved as JSON.
They know nothing about menus, files or the keyboard.
"""

from collections.abc import Iterator
from dataclasses import dataclass, field
from random import Random
from uuid import uuid4

from .errors import NotFoundError, PlaylistError, ValidationError
from .utils import normalise, now_text, sort_key

# Longest text allowed in a field.  Rejecting long input is friendlier than
# quietly chopping it in half.
MAX_TEXT = 120
MAX_NAME = 60

# Shown as examples when the user adds a song.  Any genre text is accepted.
GENRES = (
    "Pop", "Rock", "Hip-Hop", "R&B", "Jazz", "Classical", "Electronic",
    "Country", "Reggae", "Afrobeats", "Soundtrack", "Other",
)


def clean(value: str, label: str, limit: int = MAX_TEXT) -> str:
    """Check that ``value`` is usable text and return it tidied up.

    Extra spaces are removed, and empty or over-long input raises a
    ``ValidationError``.  ``label`` is the name of the field and is used in
    the message, for example "Song name cannot be empty"; ``limit`` is the
    longest text allowed (120 characters unless a shorter one is given).
    """
    if not isinstance(value, str):
        raise ValidationError(f"{label[0].upper()}{label[1:]} is required.")
    text = " ".join(value.split())
    if not text:
        raise ValidationError(f"{label[0].upper()}{label[1:]} cannot be empty.")
    if len(text) > limit:
        raise ValidationError(
            f"{label[0].upper()}{label[1:]} must be {limit} characters or fewer."
        )
    return text


@dataclass
class Song:
    """One song: its name, who sings it, and its genre."""

    name: str
    singer: str
    genre: str = "Unknown"
    song_id: str = ""

    def __post_init__(self) -> None:
        """Check and tidy the fields the moment a Song is created.

        Dataclasses call this automatically after ``__init__``, which means a
        Song can never exist in an invalid state anywhere in the program.
        """
        self.name = clean(self.name, "song name")
        self.singer = clean(self.singer, "singer name")
        # Genre is optional; an empty one is stored as "Unknown".
        self.genre = clean(self.genre or "Unknown", "genre", 40)
        if not self.song_id:
            self.song_id = uuid4().hex[:8]

    @property
    def key(self) -> tuple[str, str]:
        """The pair (name, singer) used to spot duplicate songs.

        Genre is left out on purpose: re-tagging a song does not make it a
        different song.
        """
        return (normalise(self.name), normalise(self.singer))

    def matches(self, text: str) -> bool:
        """Return True if ``text`` refers to this song.

        Both "Africa" and "Africa by Toto" are accepted, so the user does not
        have to type the singer every time.
        """
        wanted = normalise(text)
        if not wanted:
            return False
        choices = {
            normalise(self.name),
            normalise(f"{self.name} by {self.singer}"),
        }
        return wanted in choices

    def describe(self) -> str:
        """Return a short one-line description of the song."""
        return f"{self.name} by {self.singer} ({self.genre})"

    def to_dict(self) -> dict:
        """Return the song as a dictionary so it can be saved as JSON."""
        return {
            "name": self.name,
            "singer": self.singer,
            "genre": self.genre,
            "song_id": self.song_id,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Song":
        """Build a Song from saved JSON.

        ``data`` is the dictionary that was stored for one song.  Raises
        ``ValidationError`` if it is not a dictionary or has no name/singer.
        """
        if not isinstance(data, dict):
            raise ValidationError("Each song in the data file must be a JSON object.")
        if "name" not in data or "singer" not in data:
            raise ValidationError("A saved song is missing its name or singer.")
        return cls(
            name=data["name"],
            singer=data["singer"],
            genre=data.get("genre", "Unknown"),
            song_id=data.get("song_id", ""),
        )


class Playlist:
    """An ordered list of songs that has its own name."""

    def __init__(self, name: str, songs: list[Song] | None = None) -> None:
        """Create a playlist, checking the name and adding any given songs."""
        self.name = clean(name, "playlist name", MAX_NAME)
        self.songs = []
        self.created = now_text()
        self.updated = self.created
        for song in songs or []:
            self.add_song(song)

    def __len__(self) -> int:
        """Support ``len(playlist)``, which gives the number of songs."""
        return len(self.songs)

    def __iter__(self) -> Iterator[Song]:
        """Support ``for song in playlist``, in the order the songs are stored."""
        return iter(self.songs)

    @property
    def key(self) -> str:
        """Normalised name, used for case-insensitive look-ups."""
        return normalise(self.name)

    def add_song(self, song: Song) -> None:
        """Add ``song`` unless the playlist already holds the same one."""
        if self.find(song.name, song.singer) is not None:
            raise ValidationError(
                f"'{song.name}' by {song.singer} is already in playlist "
                f"'{self.name}'."
            )
        self.songs.append(song)
        self.updated = now_text()

    def find(self, name: str, singer: str | None = None) -> Song | None:
        """Return the song matching ``name`` (and ``singer``), or None."""
        for song in self.songs:
            if singer is None:
                if song.matches(name):
                    return song
            elif song.key == (normalise(name), normalise(singer)):
                return song
        return None

    def index_of(self, text: str) -> int:
        """Turn what the user typed into a position in the list.

        ``text`` is the answer typed at the prompt.  It accepts a song number
        ("2"), a title ("Africa") or a title and singer ("Africa by Toto").
        Raises ``NotFoundError`` if nothing matches and ``ValidationError`` if
        the title matches more than one song, so the program never edits the
        wrong track by accident.
        """
        text = str(text).strip()
        if not text:
            raise ValidationError("Please type a song number or song name.")
        if text.isdigit():
            number = int(text)
            if not 1 <= number <= len(self.songs):
                raise NotFoundError(
                    f"'{self.name}' has song numbers 1 to {len(self.songs)}."
                )
            return number - 1

        matches = [i for i, song in enumerate(self.songs) if song.matches(text)]
        if not matches:
            raise NotFoundError(f"No song called '{text}' in playlist '{self.name}'.")
        if len(matches) > 1:
            raise ValidationError(
                f"'{text}' matches {len(matches)} songs. Type the song number instead."
            )
        return matches[0]

    def remove(self, index: int) -> Song:
        """Remove the song at ``index`` and return it."""
        if not 0 <= index < len(self.songs):
            raise NotFoundError("That song number does not exist.")
        song = self.songs.pop(index)
        self.updated = now_text()
        return song

    def replace_song(self, index: int, song: Song) -> Song:
        """Put ``song`` in the place of the song at ``index``, and return the old song.

        This is how "change song details" works: the edited song keeps its
        position in the playlist.  The change is refused if the new name and
        singer are the same as another song already in the playlist, so
        editing a song can never create a duplicate.
        """
        if not 0 <= index < len(self.songs):
            raise NotFoundError("That song number does not exist.")
        old = self.songs[index]
        clash = self.find(song.name, song.singer)
        if clash is not None and clash is not old:
            raise ValidationError(
                f"'{song.name}' by {song.singer} is already in this playlist."
            )
        self.songs[index] = song
        self.updated = now_text()
        return old

    def sort_by_name(self) -> None:
        """Sort the songs alphabetically by their name."""
        self.songs.sort(key=lambda song: (sort_key(song.name), sort_key(song.singer)))
        self.updated = now_text()

    def shuffle(self, rng: Random) -> None:
        """Shuffle the song order, making sure it differs when it possibly can.

        A plain ``rng.shuffle`` can, by chance, leave a short playlist in
        exactly the same order, which looks to the user as if nothing
        happened.  Re-shuffling until the order actually changes avoids that.
        """
        before = [song.key for song in self.songs]
        # A playlist with fewer than two different songs cannot change order.
        if len(set(before)) > 1:
            # Keep shuffling until the order differs from the old one.
            while [song.key for song in self.songs] == before:
                rng.shuffle(self.songs)
        self.updated = now_text()

    def rename(self, new_name: str) -> None:
        """Change the playlist's name to ``new_name``."""
        self.name = clean(new_name, "playlist name", MAX_NAME)
        self.updated = now_text()

    def to_dict(self) -> dict:
        """Return the playlist, and its songs, as a dictionary for saving."""
        return {
            "name": self.name,
            "created": self.created,
            "updated": self.updated,
            "songs": [song.to_dict() for song in self.songs],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Playlist":
        """Build a Playlist, and its songs, from the saved JSON in ``data``."""
        if not isinstance(data, dict) or "name" not in data:
            raise ValidationError("Each saved playlist must have a name.")
        songs = [Song.from_dict(item) for item in data.get("songs", [])]
        playlist = cls(name=data["name"], songs=songs)
        playlist.created = data.get("created", playlist.created)
        playlist.updated = data.get("updated", playlist.updated)
        return playlist


@dataclass
class Duplicate:
    """A song that appears in more than one playlist.

    ``places`` holds one ``(playlist name, song number)`` pair for each place
    the song was found.
    """

    song: Song
    places: list = field(default_factory=list)

    @property
    def playlists(self) -> list[str]:
        """The names of the playlists that contain this song."""
        return [name for name, _ in self.places]


class Library:
    """All of the user's playlists, looked up by their normalised name."""

    def __init__(self, playlists: list[Playlist] | None = None) -> None:
        """Build a library, optionally from a list of playlists to start with."""
        self._items: dict[str, Playlist] = {}
        for playlist in playlists or []:
            self._add(playlist)

    def __len__(self) -> int:
        """Support ``len(library)``, which gives the number of playlists."""
        return len(self._items)

    def __iter__(self) -> Iterator[Playlist]:
        """Support ``for playlist in library``, in display order."""
        return iter(self._items.values())

    # -- looking things up -------------------------------------------------
    @property
    def playlists(self) -> list[Playlist]:
        """Every playlist, in the order they are currently displayed."""
        return list(self._items.values())

    @property
    def names(self) -> list[str]:
        """Every playlist name, in display order."""
        return [playlist.name for playlist in self._items.values()]

    @property
    def song_count(self) -> int:
        """How many songs there are in total, counting duplicates."""
        return sum(len(playlist) for playlist in self._items.values())

    def has(self, name: str) -> bool:
        """Return True if a playlist with this name exists."""
        return normalise(name) in self._items

    def get(self, name: str) -> Playlist:
        """Return the named playlist, or raise ``NotFoundError``."""
        key = normalise(name)
        if not key:
            raise ValidationError("Playlist name cannot be empty.")
        if key not in self._items:
            known = ", ".join(self.names) or "none yet"
            raise NotFoundError(
                f"There is no playlist called '{name}'. Playlists: {known}."
            )
        return self._items[key]

    # -- changing things ---------------------------------------------------
    def _add(self, playlist: Playlist) -> None:
        """Store a playlist, refusing a name that is already taken."""
        if playlist.key in self._items:
            raise ValidationError(f"A playlist called '{playlist.name}' already exists.")
        self._items[playlist.key] = playlist

    def create(self, name: str) -> Playlist:
        """Create a new, empty playlist called ``name`` and return it."""
        playlist = Playlist(name)
        self._add(playlist)
        return playlist

    def rename(self, old_name: str, new_name: str) -> Playlist:
        """Rename the playlist called ``old_name`` to ``new_name``.

        The new name must not be taken by a different playlist.  The renamed
        playlist is returned so the caller can show it.
        """
        playlist = self.get(old_name)
        cleaned = clean(new_name, "playlist name", MAX_NAME)
        new_key = normalise(cleaned)
        if new_key != playlist.key and new_key in self._items:
            raise ValidationError(f"A playlist called '{cleaned}' already exists.")
        del self._items[playlist.key]
        playlist.rename(cleaned)
        self._items[playlist.key] = playlist
        return playlist

    def remove(self, name: str) -> Playlist:
        """Delete the playlist called ``name`` and all of its songs."""
        playlist = self.get(name)
        del self._items[playlist.key]
        return playlist

    def sort_by_name(self) -> list[Playlist]:
        """Sort the playlists alphabetically by name."""
        if not self._items:
            raise PlaylistError("There are no playlists to sort yet.")
        self._items = dict(
            sorted(self._items.items(), key=lambda item: sort_key(item[1].name))
        )
        return self.playlists

    # -- duplicates --------------------------------------------------------
    def find_duplicates(self) -> list[Duplicate]:
        """Return every song that appears in more than one playlist.

        Songs are compared with ``Song.key``, which ignores capitals and
        punctuation, so "Africa" and "africa!" count as the same song.
        """
        seen = {}
        for playlist in self._items.values():
            for number, song in enumerate(playlist.songs, start=1):
                seen.setdefault(song.key, []).append((playlist.name, number, song))

        duplicates = []
        for places in seen.values():
            playlist_names = {name for name, _, _ in places}
            if len(playlist_names) > 1:
                song = places[0][2]
                duplicates.append(
                    Duplicate(song=song, places=[(name, number) for name, number, _ in places])
                )
        duplicates.sort(key=lambda group: sort_key(group.song.name))
        return duplicates

    # -- saving ------------------------------------------------------------
    def to_dict(self) -> dict:
        """Return the whole library as a dictionary ready to be saved as JSON."""
        return {"playlists": [playlist.to_dict() for playlist in self._items.values()]}

    @classmethod
    def from_dict(cls, data: dict) -> "Library":
        """Rebuild the library from the saved JSON in ``data``."""
        if not isinstance(data, dict):
            raise ValidationError("The data file must contain a JSON object.")
        raw = data.get("playlists")
        if not isinstance(raw, list):
            raise ValidationError("The data file is missing its 'playlists' list.")
        return cls([Playlist.from_dict(item) for item in raw])
