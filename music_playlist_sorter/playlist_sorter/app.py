"""The interactive console application: login screen and 11-option menu.

The class :class:`MusicPlaylistApp` wires four collaborating components
together and contains **no** music logic of its own - it only translates menu
choices into service calls and service results into screen output:

    LoginManager ──► gates access
    PlaylistService ──► performs every operation
    ConsoleUI ──► renders/questions
    PlaylistExporter ──► previews

Design notes
------------
* **Single responsibility per handler** - there is one ``_handle_*`` method per
  menu option, named after the specification item it implements.
* **Uniform error handling** - :meth:`_dispatch` wraps every handler in a
  ``try/except PlaylistSorterError`` so a recoverable problem (typo, missing
  playlist, bad file) prints a friendly message and returns to the menu instead
  of terminating the program.  Unexpected exceptions are not swallowed.
* **Guarded prompts** - :meth:`_choose_playlist` lists existing playlists and
  re-asks until a real one is chosen, so the user is never asked for a name
  that cannot succeed.
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from .auth import EXPECTED_USERNAME, LoginManager, MAX_FAILED_ATTEMPTS
from .console import ConsoleUI
from .errors import (
    AccountLockedError,
    AuthenticationError,
    PlaylistSorterError,
    SessionTerminated,
    ValidationError,
)
from .services import PlaylistService

#: The menu, ordered to match the coursework brief's numbered task list.
#: Options 1-10 are the specification's operations *in the brief's own order*
#: (1 = add song ... 10 = export), so a marker can cross-reference the screen
#: against the task sheet directly. Options 11-14 are supporting operations.
MENU_ITEMS: tuple[tuple[str, str], ...] = (
    ("1", "Add a song to a playlist"),
    ("2", "Change song details (name, singer, genre)"),
    ("3", "Rename a playlist"),
    ("4", "Remove a playlist and all of its songs"),
    ("5", "Remove a song from a playlist"),
    ("6", "Find duplicated songs across playlists"),
    ("7", "Sort playlists by name (A→Z)"),
    ("8", "Sort songs in each playlist by name (A→Z)"),
    ("9", "Shuffle stored songs in each playlist"),
    ("10", "Export playlists and songs to a file"),
    ("11", "Show all playlists and songs"),
    ("12", "Import / download a playlist from a file"),
    ("13", "Create an empty playlist"),
    ("14", "Load the demo library (presentation helper)"),
    ("0", "Sign out"),
)

#: Export formats offered by option 10, mapped explicitly from the label shown
#: on screen to the exporter's format key. An explicit mapping avoids parsing
#: user-facing text, which would break the moment the wording is reworded.
EXPORT_FORMATS: tuple[tuple[str, str], ...] = (
    ("Plain text (.txt) — recommended", "text"),
    ("CSV (.csv)", "csv"),
    ("JSON (.json)", "json"),
)

#: File extension used for each export format when suggesting a default path.
FORMAT_EXTENSIONS: dict[str, str] = {"text": ".txt", "csv": ".csv", "json": ".json"}

#: Menu item used by tests and the demo to request a clean shutdown.
QUIT_KEY = "q"


class MusicPlaylistApp:
    """Top-level application controller.

    Parameters
    ----------
    service:
        Data/domain façade the handlers call.
    login:
        Authentication manager (inject a manual clock to test lock-outs).
    ui:
        Console toolkit (inject scripted input to test whole flows).
    max_login_attempts:
        Attempts allowed before the account locks (default 3).
    """

    def __init__(
        self,
        service: PlaylistService,
        login: LoginManager | None = None,
        ui: ConsoleUI | None = None,
    ) -> None:
        self.service = service
        self.login = login or LoginManager()
        self.ui = ui or ConsoleUI()
        self._running = False

    # -- entry points ------------------------------------------------------
    def run(self) -> int:
        """Start the application: login, then menu loop. Returns exit code."""
        try:
            if not self._login_screen():
                return 1
            self._menu_loop()
            return 0
        except SessionTerminated as exc:
            self.ui.blank()
            self.ui.info(str(exc))
            return 0

    def _login_screen(self) -> bool:
        """Prompt for credentials until success, lock-out, or EOF.

        Returns
        -------
        bool
            ``True`` when the user is authenticated and may use the menu.
        """
        self.ui.blank()
        self.ui.header("Music Playlist Sorter", "Please sign in to continue")
        self.ui.hint(f"Coursework account: {EXPECTED_USERNAME} / Givemetheykey123")
        self.ui.hint(f"After {MAX_FAILED_ATTEMPTS} failed attempts the account locks for 5 minutes.")
        self.ui.blank()

        while True:
            username = self.ui.ask("  Username: ").strip()
            # ``getpass`` is used when available so the password is not echoed;
            # in a captured/scripted console (tests) we fall back to a prompt.
            password = self._read_password()
            try:
                attempt = self.login.authenticate(username, password)
            except AccountLockedError as exc:
                self.ui.blank()
                self.ui.error(str(exc))
                self.ui.warn("Restart the program after the lock period, or wait and try again.")
                return False
            except AuthenticationError as exc:
                self.ui.error(str(exc))
                if self.login.is_locked:
                    # The third failure has just triggered the lock: report it
                    # immediately instead of asking for credentials that cannot
                    # be accepted.
                    self.ui.blank()
                    self.ui.warn(
                        f"Account locked for 5 minutes after {MAX_FAILED_ATTEMPTS} "
                        "failed attempts. Please restart the program later."
                    )
                    return False
                remaining = self.login.remaining_attempts
                if remaining:
                    self.ui.warn(
                        f"{remaining} attempt{'' if remaining == 1 else 's'} remaining "
                        "before the account is locked."
                    )
                self.ui.blank()
                continue
            # Success.
            self.ui.blank()
            self.ui.success(f"Welcome, {attempt.username}. Login successful at {attempt.timestamp} UTC.")
            return True

    def _read_password(self) -> str:
        """Read a password without echo when running in a real terminal."""
        import sys

        if getattr(sys.stdin, "isatty", lambda: False)():
            import getpass

            try:
                return getpass.getpass("  Password: ")
            except (EOFError, KeyboardInterrupt):
                # Fall through to the generic handler which raises cleanly.
                pass
        return self.ui.ask("  Password: ")

    def _menu_loop(self) -> None:
        """Display the menu and dispatch choices until the user signs out."""
        self._running = True
        handlers: dict[str, Callable[[], None]] = {
            "1": self._handle_add_song,
            "2": self._handle_change_song,
            "3": self._handle_rename_playlist,
            "4": self._handle_remove_playlist,
            "5": self._handle_remove_song,
            "6": self._handle_find_duplicates,
            "7": self._handle_sort_playlists,
            "8": self._handle_sort_songs,
            "9": self._handle_shuffle_songs,
            "10": self._handle_export,
            "11": self._handle_show_all,
            "12": self._handle_import,
            "13": self._handle_create_playlist,
            "14": self._handle_demo_data,
        }

        while self._running:
            self._show_menu()
            choice = self.ui.ask("  Select an option (1-14, 0 to sign out): ").strip().casefold()
            if choice in {"0", "q", "quit", "exit"}:
                self._running = False
                self.ui.blank()
                self.ui.info("Signed out. Goodbye!")
                break
            handler = handlers.get(choice)
            if handler is None:
                self.ui.error("Unknown option. Please choose a number from the menu.")
                continue
            self._dispatch(handler)

    def _show_menu(self) -> None:
        """Render the banner and the numbered option list."""
        self.ui.blank()
        self.ui.banner(self.service.library_stats(), EXPECTED_USERNAME)
        for key, title in MENU_ITEMS:
            number = key.rjust(2)
            self.ui.write(f"   {number}. {title}")
        self.ui.rule()

    def _dispatch(self, handler: Callable[[], None]) -> None:
        """Run one handler, converting expected errors into a printed message."""
        try:
            handler()
        except SessionTerminated:
            raise
        except PlaylistSorterError as exc:
            self.ui.error(str(exc))
        except ValueError as exc:  # defensive: bad numeric conversion
            self.ui.error(f"Invalid value: {exc}")
        self.ui.pause()

    # -- shared prompt helpers --------------------------------------------
    def _playlist_names(self) -> list[str]:
        """Return playlist names or raise a friendly error when there are none."""
        names = self.service.playlist_names()
        if not names:
            raise ValidationError(
                "There are no playlists yet. Use option 13 to create one, "
                "option 2 to add a song, or option 12 to import a file."
            )
        return names

    def _choose_playlist(self, prompt: str = "  Playlist name") -> str:
        """Ask for an existing playlist, offering a numbered list first."""
        names = self._playlist_names()
        self.ui.info(f"Existing playlists: {', '.join(names)}")
        while True:
            choice = self.ui.ask_text(prompt, max_length=60)
            if choice.isdigit() and 1 <= int(choice) <= len(names):
                return names[int(choice) - 1]
            try:
                playlist = self.service.get_playlist(choice)
            except PlaylistSorterError as exc:
                self.ui.error(str(exc))
                continue
            return playlist.name

    def _choose_song_reference(self, playlist_name: str) -> str:
        """Show the playlist's songs and ask which one to act on."""
        playlist = self.service.get_playlist(playlist_name)
        if not playlist.songs:
            raise ValidationError(f"Playlist '{playlist.name}' has no songs.")
        self.ui.section(f"Songs in '{playlist.name}'")
        self.ui.write_lines(self.ui.render_playlist(playlist))
        self.ui.hint("Enter the song number, its title, or 'Title by Singer'.")
        return self.ui.ask_text("  Song", max_length=120)

    # -- handlers ----------------------------------------------------------
    def _handle_show_all(self) -> None:
        """Option 11: display every playlist with its songs and totals."""
        playlists = self.service.list_playlists()
        self.ui.section("Library contents")
        self.ui.render_library(playlists)
        if playlists:
            stats = self.service.library_stats()
            self.ui.blank()
            self.ui.info(
                f"{stats['playlists']} playlist(s), {stats['songs']} song(s), "
                f"{stats['unique_songs']} unique title(s)."
            )

    def _handle_add_song(self) -> None:
        """Option 1: add a song (name, singer, genre) to a playlist."""
        if not self.service.playlist_names():
            playlist_name = self.ui.ask_text("  New playlist name", max_length=60)
            self.service.create_playlist(playlist_name)
            self.ui.success(f"Created playlist '{playlist_name}'.")
        else:
            playlist_name = self._choose_playlist()

        self.ui.section("New song details")
        song_name = self.ui.ask_text("  Song name", max_length=120)
        singer = self.ui.ask_text("  Singer name", max_length=120)
        self.ui.hint("Genre examples: " + ", ".join(self.service.genre_suggestions()))
        genre = self.ui.ask_text("  Genre (type)", default="Unknown", max_length=40)

        result = self.service.add_song(playlist_name, song_name, singer, genre)
        self.ui.success(result.message)
        self.ui.write_lines(self.ui.render_playlist(self.service.get_playlist(playlist_name)))

    def _handle_change_song(self) -> None:
        """Option 2: edit a song's title, singer and/or genre."""
        playlist_name = self._choose_playlist()
        reference = self._choose_song_reference(playlist_name)
        song = self.service.get_playlist(playlist_name).songs[
            self.service.find_song_index(playlist_name, reference)
        ]
        self.ui.section("Edit song (press Enter to keep the current value)")
        new_name = self.ui.ask_text("  Song name", default=song.name, max_length=120)
        new_singer = self.ui.ask_text("  Singer name", default=song.singer, max_length=120)
        new_genre = self.ui.ask_text("  Genre", default=song.genre, max_length=40)
        result = self.service.change_song(
            playlist_name,
            reference,
            new_name=new_name if new_name != song.name else None,
            new_singer=new_singer if new_singer != song.singer else None,
            new_genre=new_genre if new_genre != song.genre else None,
        )
        self.ui.success(result.message)
        self.ui.write_lines(result.details)

    def _handle_rename_playlist(self) -> None:
        """Option 3: rename a playlist."""
        old_name = self._choose_playlist()
        new_name = self.ui.ask_text("  New playlist name", max_length=60)
        result = self.service.rename_playlist(old_name, new_name)
        self.ui.success(result.message)

    def _handle_remove_playlist(self) -> None:
        """Option 4: delete a playlist together with all its songs."""
        name = self._choose_playlist()
        playlist = self.service.get_playlist(name)
        if not self.ui.ask_yes_no(
            f"  Delete '{playlist.name}' and its {len(playlist)} song(s)? This cannot be undone.",
            default=False,
        ):
            self.ui.info("Cancelled - playlist was not removed.")
            return
        result = self.service.remove_playlist(name)
        self.ui.success(result.message)
        self.ui.write_lines(result.details)

    def _handle_remove_song(self) -> None:
        """Option 5: remove one song from a chosen playlist."""
        playlist_name = self._choose_playlist()
        reference = self._choose_song_reference(playlist_name)
        result = self.service.remove_song(playlist_name, reference)
        self.ui.success(result.message)
        self.ui.write_lines(self.ui.render_playlist(self.service.get_playlist(playlist_name)))

    def _handle_find_duplicates(self) -> None:
        """Option 6: report duplicated songs and the playlists containing them."""
        report = self.service.find_duplicates()
        self.ui.section("Duplicate song report")
        if not report.has_duplicates:
            self.ui.info(report.summary())
            return
        self.ui.warn(report.summary())
        self.ui.blank()
        for index, group in enumerate(report.groups, start=1):
            self.ui.write(
                self.ui.style(f"  {index}. {group.song.name}", "bold")
                + self.ui.style(f" — {group.song.singer}", "dim")
                + self.ui.style(f"  ({group.count} playlists)", "yellow")
            )
            for occurrence in group.occurrences:
                self.ui.write(
                    f"       • playlist '{occurrence.playlist}', song #{occurrence.position}"
                )
        self.ui.blank()
        self.ui.info("Playlists containing a duplicated song: " + ", ".join(report.playlists))

    def _handle_sort_playlists(self) -> None:
        """Option 7: sort playlists alphabetically by name."""
        result = self.service.sort_playlists()
        self.ui.success(result.message)
        self.ui.write_lines(result.details)

    def _handle_sort_songs(self) -> None:
        """Option 8: sort songs by title, in all playlists or just one."""
        scope = self.ui.choose(
            "  Sort songs in which playlist?",
            ["All playlists", "One playlist"],
        )
        if scope == "All playlists":
            result = self.service.sort_songs()
            self.ui.success(result.message)
        else:
            name = self._choose_playlist()
            result = self.service.sort_songs(name)
            self.ui.success(result.message)
            self.ui.write_lines(result.details)

    def _handle_shuffle_songs(self) -> None:
        """Option 9: shuffle song order, in all playlists or just one."""
        scope = self.ui.choose(
            "  Shuffle songs in which playlist?",
            ["All playlists", "One playlist"],
        )
        if scope == "All playlists":
            result = self.service.shuffle_songs()
            self.ui.success(result.message)
            self.ui.render_library(self.service.list_playlists())
        else:
            name = self._choose_playlist()
            result = self.service.shuffle_songs(name)
            self.ui.success(result.message)
            self.ui.write_lines(result.details)

    def _handle_export(self) -> None:
        """Option 10: export playlists and songs to a readable text file."""
        names = self.service.playlist_names()
        if not names:
            raise ValidationError("There are no playlists to export.")
        scope = self.ui.choose(
            "  Export what?",
            ["All playlists", "One playlist"],
        )
        playlist_name = None if scope == "All playlists" else self._choose_playlist()

        fmt_label = self.ui.choose("  File format", [label for label, _ in EXPORT_FORMATS])
        # Explicit label → format-key mapping; never parse user-facing text.
        fmt_key = dict(EXPORT_FORMATS)[fmt_label]

        extension = FORMAT_EXTENSIONS[fmt_key]
        default_path = (
            f"exports/playlists{extension}"
            if playlist_name is None
            else f"exports/{playlist_name}{extension}"
        )
        path_text = self.ui.ask_text(
            "  Output file path", default=default_path, max_length=200
        )
        path = Path(path_text).expanduser()

        self.ui.section("Preview")
        self.ui.write(self.service.preview_export(playlist_name).rstrip())
        self.ui.blank()
        exported = self.service.export_to_file(path, fmt=fmt_key, playlist_name=playlist_name)
        self.ui.success(f"Exported to '{exported}' ({fmt_key} format).")
        self.ui.hint("Open the file in any text editor to verify the layout.")

    def _handle_import(self) -> None:
        """Option 12: download/import playlists from a text, CSV or JSON file."""
        self.ui.section("Import a playlist file")
        self.ui.hint("Supported: .txt / .playlist (Song | Singer | Genre), .csv, .json")
        self.ui.hint("Try the bundled sample: samples/road_trip.txt")
        path_text = self.ui.ask_text("  File path", max_length=200)
        report, merged = self.service.import_from_file(path_text)
        self.ui.success(report.summary())
        self.ui.write_lines([f"  • {issue}" for issue in merged.issues])
        self.ui.info(merged.summary())
        if merged.created:
            self.ui.write(f"    new playlists      : {', '.join(merged.created)}")
        if merged.updated:
            self.ui.write(f"    merged into        : {', '.join(merged.updated)}")

    def _handle_create_playlist(self) -> None:
        """Option 13: create an empty playlist."""
        name = self.ui.ask_text("  New playlist name", max_length=60)
        result = self.service.create_playlist(name)
        self.ui.success(result.message)

    def _handle_demo_data(self) -> None:
        """Option 14: load a realistic demo library (idempotent)."""
        from .demo_data import populate_demo_library

        created = populate_demo_library(self.service)
        if created:
            self.ui.success("Loaded demo library: " + ", ".join(created) + ".")
        else:
            self.ui.info("Demo playlists already exist - nothing was changed.")
        self.ui.render_library(self.service.list_playlists())


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point used by ``python -m playlist_sorter``.

    Supports three convenience flags used for marking/demonstration:

    ``--data PATH``   use an alternative JSON data file
    ``--ephemeral``   run against an in-memory library (nothing is saved)
    ``--no-colour``   disable ANSI colours (useful when recording a demo)
    """
    import argparse

    parser = argparse.ArgumentParser(
        prog="playlist-sorter",
        description="Console-based music playlist sorter (coursework edition).",
    )
    parser.add_argument("--data", default="data/library.json", help="path to the JSON data file")
    parser.add_argument("--ephemeral", action="store_true", help="keep all data in memory only")
    parser.add_argument("--no-colour", "--no-color", dest="no_colour", action="store_true", help="disable ANSI colour output")
    args = parser.parse_args(argv)

    ui = ConsoleUI(colour=False if args.no_colour else "auto")
    try:
        # Constructing the service reads the data file, which can legitimately
        # fail (unreadable file, corrupted JSON).  Keep it inside the handler so
        # the user gets a clean message and exit code 2 instead of a traceback.
        if args.ephemeral:
            service = PlaylistService.in_memory()
        else:
            from .services import build_service

            service = build_service(args.data)

        app = MusicPlaylistApp(service=service, ui=ui)
        return app.run()
    except PlaylistSorterError as exc:  # e.g. data file unreadable at start-up
        ui.error(str(exc))
        return 2
    except SessionTerminated as exc:  # Ctrl-C before the login screen finished
        ui.info(str(exc))
        return 0
