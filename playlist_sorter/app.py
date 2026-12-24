"""The console application: the login screen and the numbered menu.

``MusicPlaylistApp`` is the only class that talks to the user.  Each menu
option has its own small method, and every method follows the same pattern:

1. ask for the details it needs,
2. change the library,
3. save the library,
4. show the result.

Any ``PlaylistError`` raised along the way (a bad name, a missing playlist, a
file that cannot be read) is caught in one place and printed as a friendly
message, so the program never crashes and always returns to the menu.
"""

import argparse
import random
import time
from collections.abc import Callable
from pathlib import Path

from .auth import MAX_ATTEMPTS, USERNAME, Login
from .errors import AuthError, PlaylistError, SessionTerminated, ValidationError
from .fileio import export_library, read_playlist_file, render_text
from .models import GENRES, Library, Playlist, Song
from .storage import JsonStorage
from .ui import LINE_WIDTH, Console
from .utils import plural, safe_filename

# The menu.  Options 1-10 are the ten operations from the coursework brief,
# in the brief's own order, so the screen can be checked against the task
# sheet line by line.  Options 11-13 are extras that make the program easier
# to use, and 0 closes it.
MENU = [
    ("1", "Add a song to a playlist"),
    ("2", "Change song details (name, singer, genre)"),
    ("3", "Rename a playlist"),
    ("4", "Remove a playlist and all of its songs"),
    ("5", "Remove a song from a playlist"),
    ("6", "Find duplicated songs across playlists"),
    ("7", "Sort playlists by name (A-Z)"),
    ("8", "Sort songs in each playlist by name (A-Z)"),
    ("9", "Shuffle stored songs in each playlist"),
    ("10", "Export playlists and songs to a file"),
    ("11", "Show all playlists and songs"),
    ("12", "Import (download) a playlist from a file"),
    ("13", "Create an empty playlist"),
    ("0", "Sign out"),
]

# File formats offered by option 10.  The label is what the user sees and the
# value is what the export function expects.
EXPORT_FORMATS = [
    ("Plain text (.txt)", "text", ".txt"),
    ("CSV (.csv)", "csv", ".csv"),
    ("JSON (.json)", "json", ".json"),
]


class MusicPlaylistApp:
    """Run the login screen and then the menu.

    ``storage`` can be left out (nothing is saved), which is useful in the
    tests.  ``login``, ``ui`` and ``rng`` can also be replaced, again mainly
    so the tests can feed in answers and a fixed random seed.
    """

    def __init__(
        self,
        library: Library | None = None,
        storage: JsonStorage | None = None,
        login: Login | None = None,
        ui: Console | None = None,
        rng: random.Random | None = None,
        sleep: Callable[[float], None] | None = None,
    ) -> None:
        """Set up the application, one collaborator at a time.

        Every argument has a sensible default, so the program itself only has
        to pass ``library``, ``storage`` and ``ui``.  The tests pass their own
        ``ui`` (to feed in answers), ``rng`` (for a repeatable shuffle), their
        own ``login`` when they want a fake clock, and their own ``sleep`` so
        the lock-out timer can be checked without waiting five real minutes.
        """
        self.library = library or Library()
        self.storage = storage
        self.login = login or Login()
        self.ui = ui or Console()
        self.rng = rng or random.Random()
        # ``time.sleep`` is only used by the lock-out timer below.
        self.sleep = sleep or time.sleep

    # -- starting and saving -----------------------------------------------
    def run(self) -> int:
        """Show the login screen, then the menu.  Returns an exit code."""
        try:
            if not self.login_screen():
                return 1
            self.menu_loop()
            return 0
        except SessionTerminated as message:
            self.ui.blank()
            self.ui.info(str(message))
            return 0

    def save(self) -> None:
        """Save the library, if the program was given somewhere to save it."""
        if self.storage is not None:
            self.storage.save(self.library)

    # -- login -------------------------------------------------------------
    def login_screen(self) -> bool:
        """Ask for the username and password until they are right.

        Returns True once the user is signed in, or False if the account has
        been locked after too many failed attempts.
        """
        self.ui.blank()
        self.ui.title("Music Playlist Sorter", "Please sign in to continue")
        # The account details are deliberately not printed here: the password
        # is only ever stored as a hash, so showing it on screen would defeat
        # the point.  They are written in the README instead.
        self.ui.hint(f"{MAX_ATTEMPTS} failed attempts lock the account for 5 minutes.")
        self.ui.blank()

        while True:
            username = self.ui.ask("  Username: ")
            password = self.read_password()
            try:
                self.login.attempt(username, password)
            except AuthError as error:
                self.ui.error(str(error))
                if self.login.locked:
                    # The last failure has just started the lock, so there is
                    # no point asking for the details again: show the timer
                    # and wait for it to run out.
                    self.ui.blank()
                    self.ui.warn("The account is now locked for 5 minutes.")
                    self.ui.blank()
                    self.wait_out_lock()
                    if self.login.locked:
                        self.ui.blank()
                        self.ui.warn(
                            "Please try again once the timer has finished."
                        )
                        return False
                    self.ui.blank()
                    self.ui.success("The lock has ended. Please sign in again.")
                    self.ui.blank()
                    continue
                left = MAX_ATTEMPTS - self.login.failed_attempts
                self.ui.warn(f"{plural(left, 'attempt')} left before the account is locked.")
                self.ui.blank()
                continue

            self.ui.blank()
            self.ui.success(f"Welcome, {username.strip()}.")
            return True

    def read_password(self) -> str:
        """Read the password, showing a ``*`` for each character typed."""
        return self.ui.ask_password()

    def wait_out_lock(self) -> None:
        """Show the lock-out timer counting down and wait for it to finish.

        The seconds left are read from the login each time, so the timer ends
        exactly when the lock does.  ``self.sleep`` is passed in so the tests
        can use a fake one instead of waiting for real time to pass.
        """
        self.ui.warn("The account is locked. Please wait for the timer to finish.")
        self.ui.countdown(self.login.seconds_locked, self.sleep)

    # -- menu --------------------------------------------------------------
    def menu_loop(self) -> None:
        """Show the menu and run the chosen option until the user signs out."""
        handlers = {
            "1": self.add_song,
            "2": self.change_song,
            "3": self.rename_playlist,
            "4": self.remove_playlist,
            "5": self.remove_song,
            "6": self.find_duplicates,
            "7": self.sort_playlists,
            "8": self.sort_songs,
            "9": self.shuffle_songs,
            "10": self.export_playlists,
            "11": self.show_everything,
            "12": self.import_playlist,
            "13": self.create_playlist,
        }

        while True:
            self.show_menu()
            choice = self.ui.ask("  Option (1-13, 0 to sign out): ").strip()
            if choice in ("0", "q", "quit", "exit"):
                self.ui.blank()
                self.ui.info("Signed out. Goodbye!")
                break

            handler = handlers.get(choice)
            if handler is None:
                self.ui.error("Please choose a number from the menu.")
                continue

            try:
                handler()
            except SessionTerminated:
                raise
            except PlaylistError as error:
                self.ui.error(str(error))
            self.ui.pause()

    def show_menu(self) -> None:
        """Print the status line and the list of options."""
        duplicates = len(self.library.find_duplicates())
        self.ui.blank()
        self.ui.status_bar(USERNAME, len(self.library), self.library.song_count, duplicates)
        for number, text in MENU:
            self.ui.write(f"   {number.rjust(2)}. {text}")
        self.ui.write(self.ui.colourise("-" * LINE_WIDTH, "dim"))

    # -- asking which playlist / song --------------------------------------
    def choose_playlist(self) -> Playlist:
        """Ask for a playlist by number or by name and return it."""
        if not len(self.library):
            raise ValidationError(
                "There are no playlists yet. Use option 13 to create one, "
                "or option 12 to import a file."
            )
        self.ui.info("Playlists: " + ", ".join(self.library.names))
        while True:
            answer = self.ui.ask_text("Playlist name or number", max_length=60)
            if answer.isdigit():
                number = int(answer)
                if 1 <= number <= len(self.library):
                    return self.library.playlists[number - 1]
                self.ui.error(f"Please type a number from 1 to {len(self.library)}.")
                continue
            try:
                return self.library.get(answer)
            except PlaylistError as error:
                self.ui.error(str(error))

    def choose_song(self, playlist: Playlist) -> str:
        """Show the playlist's songs and ask which one the user means."""
        if not playlist.songs:
            raise ValidationError(f"Playlist '{playlist.name}' has no songs.")
        self.ui.show_playlist(playlist)
        self.ui.hint("Type the song number, or the song name, or 'name by singer'.")
        return self.ui.ask_text("Song", max_length=120)

    # -- 1. add a song -----------------------------------------------------
    def add_song(self) -> None:
        """Add a song (name, singer and genre) to a playlist."""
        if not len(self.library):
            name = self.ui.ask_text("New playlist name", max_length=60)
            playlist = self.library.create(name)
            self.ui.success(f"Created playlist '{playlist.name}'.")
        else:
            playlist = self.choose_playlist()

        self.ui.section(f"New song for '{playlist.name}'")
        name = self.ui.ask_text("Song name")
        singer = self.ui.ask_text("Singer name")
        self.ui.hint("Genre examples: " + ", ".join(GENRES))
        genre = self.ui.ask_text("Genre", default="Unknown", max_length=40)

        song = Song(name, singer, genre)
        playlist.add_song(song)
        self.save()
        self.ui.success(f"Added '{song.name}' by {song.singer} to '{playlist.name}'.")
        self.ui.show_playlist(playlist)

    # -- 2. change song details --------------------------------------------
    def change_song(self) -> None:
        """Change a song's name, singer and/or genre."""
        playlist = self.choose_playlist()
        reference = self.choose_song(playlist)
        index = playlist.index_of(reference)
        song = playlist.songs[index]

        self.ui.section("Change the details (press Enter to keep a value)")
        name = self.ui.ask_text("Song name", default=song.name)
        singer = self.ui.ask_text("Singer name", default=song.singer)
        genre = self.ui.ask_text("Genre", default=song.genre, max_length=40)

        # The playlist checks for a clash, so the rule stays in one place.
        updated = Song(name, singer, genre, song.song_id)
        playlist.replace_song(index, updated)
        self.save()
        self.ui.success(f"Updated song {index + 1} in '{playlist.name}'.")
        self.ui.show_playlist(playlist)

    # -- 3. rename a playlist ----------------------------------------------
    def rename_playlist(self) -> None:
        """Rename a playlist."""
        playlist = self.choose_playlist()
        new_name = self.ui.ask_text("New playlist name", max_length=60)
        self.library.rename(playlist.name, new_name)
        self.save()
        self.ui.success(f"Renamed the playlist to '{self.library.get(new_name).name}'.")

    # -- 4. remove a playlist ----------------------------------------------
    def remove_playlist(self) -> None:
        """Remove a playlist together with all of its songs."""
        playlist = self.choose_playlist()
        if not self.ui.ask_yes_no(
            f"Delete '{playlist.name}' and its {plural(len(playlist), 'song')}?", default=False
        ):
            self.ui.info("Nothing was removed.")
            return
        self.library.remove(playlist.name)
        self.save()
        self.ui.success(f"Removed '{playlist.name}' and {plural(len(playlist), 'song')}.")

    # -- 5. remove a song --------------------------------------------------
    def remove_song(self) -> None:
        """Remove one song from a playlist."""
        playlist = self.choose_playlist()
        reference = self.choose_song(playlist)
        index = playlist.index_of(reference)
        song = playlist.remove(index)
        self.save()
        self.ui.success(f"Removed '{song.name}' by {song.singer} from '{playlist.name}'.")
        self.ui.show_playlist(playlist)

    # -- 6. duplicated songs -----------------------------------------------
    def find_duplicates(self) -> None:
        """Show every song that appears in more than one playlist."""
        duplicates = self.library.find_duplicates()
        self.ui.section("Duplicated songs")
        if not duplicates:
            self.ui.info("No song appears in more than one playlist.")
            return

        self.ui.warn(f"Found {plural(len(duplicates), 'repeated song')}.")
        self.ui.blank()
        names = []
        for group in duplicates:
            self.ui.write(
                self.ui.colourise(f"  {group.song.name}", "bold")
                + self.ui.colourise(f" by {group.song.singer}", "dim")
            )
            for playlist_name, number in group.places:
                self.ui.write(f"      playlist '{playlist_name}', song {number}")
                if playlist_name not in names:
                    names.append(playlist_name)
        self.ui.blank()
        self.ui.info("Playlists containing a repeated song: " + ", ".join(names))

    # -- 7. sort playlists -------------------------------------------------
    def sort_playlists(self) -> None:
        """Sort the playlists alphabetically by name."""
        playlists = self.library.sort_by_name()
        self.save()
        self.ui.success(f"Sorted {plural(len(playlists), 'playlist')} by name.")
        self.ui.write_lines([f"  {number}. {p.name}" for number, p in enumerate(playlists, 1)])

    # -- 8. sort songs -----------------------------------------------------
    def sort_songs(self) -> None:
        """Sort songs by name, in every playlist or in one chosen playlist."""
        if not self.library.song_count:
            raise ValidationError("There are no songs to sort yet.")

        if self.ui.choose("Sort songs in", ["All playlists", "One playlist"]) == "All playlists":
            count = 0
            for playlist in self.library:
                if playlist.songs:
                    playlist.sort_by_name()
                    count += 1
            self.save()
            self.ui.success(f"Sorted the songs in {plural(count, 'playlist')}.")
            self.ui.show_library(self.library.playlists)
        else:
            playlist = self.choose_playlist()
            if not playlist.songs:
                raise ValidationError(f"Playlist '{playlist.name}' has no songs to sort.")
            playlist.sort_by_name()
            self.save()
            self.ui.success(f"Sorted {plural(len(playlist), 'song')} in '{playlist.name}'.")
            self.ui.show_playlist(playlist)

    # -- 9. shuffle --------------------------------------------------------
    def shuffle_songs(self) -> None:
        """Shuffle the song order, in every playlist or in one chosen playlist."""
        if not self.library.song_count:
            raise ValidationError("There are no songs to shuffle yet.")

        if self.ui.choose("Shuffle songs in", ["All playlists", "One playlist"]) == "All playlists":
            count = 0
            for playlist in self.library:
                if len(playlist) > 1:
                    playlist.shuffle(self.rng)
                    count += 1
            self.save()
            self.ui.success(f"Shuffled the songs in {plural(count, 'playlist')}.")
            self.ui.show_library(self.library.playlists)
        else:
            playlist = self.choose_playlist()
            if len(playlist) < 2:
                raise ValidationError(
                    f"Playlist '{playlist.name}' needs at least two songs to shuffle."
                )
            playlist.shuffle(self.rng)
            self.save()
            self.ui.success(f"Shuffled {plural(len(playlist), 'song')} in '{playlist.name}'.")
            self.ui.show_playlist(playlist)

    # -- 10. export --------------------------------------------------------
    def export_playlists(self) -> None:
        """Export the playlists and their songs to a readable file."""
        if not len(self.library):
            raise ValidationError("There are no playlists to export.")

        if self.ui.choose("Export", ["All playlists", "One playlist"]) == "All playlists":
            playlists = self.library.playlists
            file_stem = "playlists"
        else:
            playlist = self.choose_playlist()
            playlists = [playlist]
            file_stem = playlist.name

        labels = [label for label, _, _ in EXPORT_FORMATS]
        chosen_label = self.ui.choose("File format", labels)
        label, fmt, extension = next(item for item in EXPORT_FORMATS if item[0] == chosen_label)

        default_path = f"exports/{safe_filename(file_stem)}{extension}"
        path = Path(self.ui.ask_text("Output file path", default=default_path, max_length=200))

        self.ui.section("Preview of the text report")
        self.ui.write(render_text(playlists).rstrip())
        self.ui.blank()

        written = export_library(playlists, path, fmt)
        self.ui.success(f"Exported to '{written}' in {label.lower()} format.")

    # -- 11. show everything -----------------------------------------------
    def show_everything(self) -> None:
        """Show every playlist with its songs and the totals."""
        self.ui.section("Library")
        self.ui.show_library(self.library.playlists)
        self.ui.blank()
        self.ui.info(
            f"{plural(len(self.library), 'playlist')}, "
            f"{plural(self.library.song_count, 'song')}."
        )

    # -- 12. import --------------------------------------------------------
    def import_playlist(self) -> None:
        """Download (import) playlists from a text, CSV or JSON file.

        An imported playlist whose name already exists is merged into the
        existing one, and songs that are already there are skipped, so nothing
        is ever overwritten.
        """
        self.ui.section("Import a playlist from a file")
        self.ui.hint("Text, CSV or JSON. For example: samples/road_trip.txt")
        path = self.ui.ask_text("File path", max_length=200)

        playlists = read_playlist_file(path)
        added = 0
        skipped = 0
        for incoming in playlists:
            if self.library.has(incoming.name):
                target = self.library.get(incoming.name)
            else:
                target = self.library.create(incoming.name)
            for song in incoming:
                try:
                    target.add_song(Song(song.name, song.singer, song.genre))
                    added += 1
                except ValidationError:
                    skipped += 1

        self.save()
        self.ui.success(
            f"Read {plural(len(playlists), 'playlist')} from '{path}'."
        )
        self.ui.info(f"{plural(added, 'song')} added, {plural(skipped, 'duplicate')} skipped.")
        self.ui.show_library(self.library.playlists)

    # -- 13. create a playlist ---------------------------------------------
    def create_playlist(self) -> None:
        """Create a new, empty playlist."""
        name = self.ui.ask_text("New playlist name", max_length=60)
        playlist = self.library.create(name)
        self.save()
        self.ui.success(f"Created playlist '{playlist.name}'.")


def main(argv: list[str] | None = None) -> int:
    """Start the program from the command line.

    ``--data PATH``  use a different data file (default ``data/library.json``)
    ``--no-colour``  turn off the colours (useful when recording the demo)

    The lock file is kept beside the data file (so ``data/lock.txt`` by
    default), which means closing the program during a lock-out does not give
    a fresh set of three attempts.
    """
    parser = argparse.ArgumentParser(
        prog="playlist-sorter",
        description="Console-based music playlist sorter.",
    )
    parser.add_argument(
        "--data", default="data/library.json", help="where to save the playlists"
    )
    parser.add_argument(
        "--no-colour", "--no-color", dest="no_colour", action="store_true",
        help="do not print colours",
    )
    args = parser.parse_args(argv)

    ui = Console(colour=False if args.no_colour else "auto")
    storage = JsonStorage(args.data)
    try:
        library = storage.load()
    except PlaylistError as error:
        ui.error(str(error))
        return 2

    # The lock file sits beside the data file, so ``data/library.json`` gets
    # ``data/lock.txt``.  A lock left by an earlier run is picked up here.
    lock_file = Path(args.data).with_name("lock.txt")
    login = Login(lock_file=str(lock_file))
    app = MusicPlaylistApp(library=library, storage=storage, login=login, ui=ui)
    return app.run()
