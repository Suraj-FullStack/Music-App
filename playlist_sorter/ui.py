"""Everything that puts text on the screen and reads text from the keyboard.

Keeping the input and output in one small class means the rest of the program
can be tested without a keyboard: the tests pass in their own ``output`` and
``input`` functions and check what was printed.
"""

import os
import sys
from collections.abc import Callable, Iterable, Sequence
from typing import Any

from .errors import SessionTerminated
from .models import Playlist
from .utils import cell, plural

# What the password is replaced with as it is typed, so someone looking over
# the user's shoulder cannot read it.
MASK = "*"
# What is written when Backspace removes a character from the password.
ERASE = "\b \b"

# Colours are only switched on when the output is a real terminal, so a file
# full of odd escape codes is never created when the output is redirected.
COLOURS = {
    "bold": "\033[1m",
    "dim": "\033[2m",
    "red": "\033[31m",
    "green": "\033[32m",
    "yellow": "\033[33m",
    "cyan": "\033[36m",
    "magenta": "\033[35m",
    "reset": "\033[0m",
}

# Column widths for the song tables printed in the console.  These match the
# export table in ``fileio.py`` so the screen and the report line up, and are
# wide enough for realistic singer and genre names.
W_NUMBER = 4
W_TITLE = 30
W_SINGER = 26
W_GENRE = 16
LINE_WIDTH = 86


class Console:
    """A small helper for printing messages and asking questions."""

    def __init__(
        self,
        output: Callable[[str], None] | None = None,
        input_fn: Callable[[str], str] | None = None,
        colour: str | bool = "auto",
    ) -> None:
        """Set up the console.

        ``output`` and ``input_fn`` can be swapped out so the tests can feed
        in answers and read back what was printed, without a real keyboard.
        ``colour`` is normally left as "auto", which turns colour on only when
        the output is a real terminal; True and False force it either way.
        """
        self._output = output or print
        self._input = input_fn or input
        # When a different input function is supplied (as the tests do) nobody
        # is watching the screen, so the "press Enter" pauses are skipped.
        self.interactive = input_fn is None
        if colour == "auto":
            colour = getattr(sys.stdout, "isatty", lambda: False)()
        self.colour = bool(colour)

    @property
    def live(self) -> bool:
        """True when a person is typing at a real terminal.

        The animated parts - a timer counting down, keys read one at a time so
        a password can be shown as ``*`` - only make sense at a real terminal.
        When input is piped in, or a test is driving the program, they fall
        back to plain line-by-line behaviour.
        """
        if not self.interactive:
            return False
        return bool(getattr(sys.stdin, "isatty", lambda: False)())

    # -- printing ----------------------------------------------------------
    def write(self, text: str = "") -> None:
        """Print ``text`` as one line, exactly as it is."""
        self._output(text)

    def write_lines(self, lines: Iterable[str]) -> None:
        """Print each line in ``lines``, one after another."""
        for line in lines:
            self._output(line)

    def blank(self, count: int = 1) -> None:
        """Print ``count`` empty lines."""
        for _ in range(count):
            self._output("")

    def colourise(self, text: str, *styles: str) -> str:
        """Add colour codes to ``text``, or return it unchanged if colour is off.

        ``styles`` are names from ``COLOURS`` such as "bold" or "red"; more
        than one can be given and they are applied together.
        """
        if not self.colour:
            return text
        start = "".join(COLOURS.get(style, "") for style in styles)
        return f"{start}{text}{COLOURS['reset']}"

    def rule(self, char: str = "-", width: int = LINE_WIDTH) -> str:
        """Return a horizontal line made of ``char``, ``width`` characters long."""
        return char * width

    def title(self, text: str, subtitle: str | None = None) -> None:
        """Print a heading in a box made of '=' signs.

        ``text`` is the heading and ``subtitle`` is an optional smaller line
        printed underneath it.
        """
        self.write(self.colourise("=" * LINE_WIDTH, "dim"))
        self.write(self.colourise(f"  {text}", "bold", "cyan"))
        if subtitle:
            self.write(self.colourise(f"  {subtitle}", "dim"))
        self.write(self.colourise("=" * LINE_WIDTH, "dim"))

    def section(self, text: str) -> None:
        """Print a smaller heading line with ``text`` in the middle of it."""
        self.write("")
        self.write(self.colourise(f"-- {text} " + "-" * (LINE_WIDTH - len(text) - 4), "dim"))

    def success(self, text: str) -> None:
        """Print ``text`` as a message about something that worked."""
        self.write(self.colourise(f"  [OK] {text}", "green"))

    def info(self, text: str) -> None:
        """Print ``text`` as a general information message."""
        self.write(self.colourise(f"  {text}", "cyan"))

    def warn(self, text: str) -> None:
        """Print ``text`` as a warning."""
        self.write(self.colourise(f"  [!] {text}", "yellow"))

    def error(self, text: str) -> None:
        """Print ``text`` as an error message."""
        self.write(self.colourise(f"  [X] {text}", "red"))

    def hint(self, text: str) -> None:
        """Print ``text`` as a dimmed hint under a prompt."""
        self.write(self.colourise(f"      {text}", "dim"))

    # -- asking ------------------------------------------------------------
    def ask(self, prompt: str) -> str:
        """Read one line of text, treating Ctrl-D and Ctrl-C as "quit".

        ``prompt`` is shown before the cursor.  Raises ``SessionTerminated``
        when the input stream ends or the user interrupts, so every caller
        gets the same clean way out.
        """
        try:
            return self._input(prompt)
        except EOFError:
            raise SessionTerminated("Input closed (Ctrl-D).") from None
        except KeyboardInterrupt:
            self.write("")
            raise SessionTerminated("Stopped by the user (Ctrl-C).") from None

    def ask_password(self, prompt: str = "  Password: ") -> str:
        """Ask for a password, showing ``*`` instead of the characters typed.

        ``prompt`` is shown before the cursor.  On a real terminal the keys are
        read one at a time so the password itself never appears on the screen,
        only a ``*`` for each character.  When nobody is typing (the scripted
        tests, or input piped from a file) the answer is read a line at a time
        in the usual way.
        """
        if not self.live:
            return self.ask(prompt)
        return read_masked(prompt, _read_key)

    def lock_line(self, seconds: int) -> str:
        """Return the lock-out timer line for ``seconds`` of lock left."""
        return f"  Account locked. Try again in {seconds // 60}:{seconds % 60:02d}"

    def countdown(
        self,
        left: Callable[[], int],
        sleep: Callable[[float], None],
        step: float = 1.0,
    ) -> None:
        """Show the lock-out timer and wait until it reaches zero.

        ``left`` is called to find out how many seconds are still on the lock,
        and ``sleep`` waits ``step`` seconds between one redraw and the next.
        Both are passed in so the tests can use a fake clock instead of waiting
        five real minutes.  The timer is redrawn on the same line, so the
        number counts down in place.
        """
        if not self.live:
            # Nobody is watching a terminal (piped input or a test), so do not
            # sit sleeping for five minutes: print the time left and let the
            # lock file keep the account locked from the next run onwards.
            if left() > 0:
                self.write(self.lock_line(left()))
            return
        while True:
            seconds = left()
            if seconds <= 0:
                break
            self._rewrite(self.lock_line(seconds))
            sleep(step)
        self._rewrite("")
        self.write("")

    def _rewrite(self, text: str) -> None:
        """Replace the line the cursor is on with ``text``."""
        sys.stdout.write("\r" + text.ljust(LINE_WIDTH - 1))
        sys.stdout.flush()

    def ask_text(
        self,
        prompt: str,
        default: str | None = None,
        max_length: int = 120,
        allow_blank: bool = False,
    ) -> str:
        """Ask for some text and keep asking until the answer is usable.

        ``prompt`` is the question.  If ``default`` is given, pressing Enter
        keeps that value.  ``max_length`` caps the answer, and ``allow_blank``
        decides whether an empty answer is accepted.
        """
        suffix = f" [{default}]" if default is not None else ""
        while True:
            raw = self.ask(f"  {prompt}{suffix}: ")
            text = " ".join(raw.split())
            if not text:
                if default is not None:
                    return default
                if allow_blank:
                    return ""
                self.error("This cannot be empty.")
                continue
            if len(text) > max_length:
                self.error(f"Please use {max_length} characters or fewer.")
                continue
            return text

    def ask_number(self, prompt: str, lowest: int, highest: int) -> int:
        """Ask for a whole number from ``lowest`` to ``highest`` inclusive.

        ``prompt`` is the question.  Anything that is not a number in that
        range is reported and asked again.
        """
        while True:
            raw = self.ask(f"  {prompt}: ").strip()
            if not raw.isdigit():
                self.error("Please type a number.")
                continue
            number = int(raw)
            if not lowest <= number <= highest:
                self.error(f"Please type a number from {lowest} to {highest}.")
                continue
            return number

    def ask_yes_no(self, prompt: str, default: bool = False) -> bool:
        """Ask a yes/no question and return True or False.

        ``prompt`` is the question.  Pressing Enter gives ``default``, which is
        also the answer shown in the "[y/N]" marker.
        """
        marker = "[Y/n]" if default else "[y/N]"
        while True:
            answer = self.ask(f"  {prompt} {marker}: ").strip().lower()
            if not answer:
                return default
            if answer in ("y", "yes"):
                return True
            if answer in ("n", "no"):
                return False
            self.error("Please answer y or n.")

    def choose(self, prompt: str, options: Sequence[Any]) -> Any:
        """Show ``options`` as a numbered list and return the one chosen.

        ``prompt`` is the question and ``options`` is anything that can be
        listed; the chosen item itself (not its number) is returned.
        """
        for number, option in enumerate(options, start=1):
            self.write(f"  {number}. {option}")
        index = self.ask_number(prompt, 1, len(options))
        return options[index - 1]

    def pause(self) -> None:
        """Wait for the user to press Enter before showing the menu again.

        Nothing happens when the console is not interactive, which keeps the
        scripted tests from blocking.
        """
        if not self.interactive:
            return
        try:
            self._input("Press Enter to continue...")
        except (EOFError, KeyboardInterrupt):
            self.write("")

    # -- showing playlists -------------------------------------------------
    def song_table(self, playlist: Playlist) -> list[str]:
        """Return the lines of a table listing the songs in ``playlist``."""
        lines = [self.colourise(f"  {playlist.name} ({plural(len(playlist), 'song')})", "bold")]
        if not playlist.songs:
            lines.append(self.colourise("    (no songs yet)", "dim"))
            return lines

        lines.append(table_line("#", "SONG", "SINGER", "GENRE"))
        for number, song in enumerate(playlist.songs, start=1):
            lines.append(table_line(number, song.name, song.singer, song.genre))
        return lines

    def show_playlist(self, playlist: Playlist) -> None:
        """Print one playlist and its songs."""
        self.write_lines(self.song_table(playlist))

    def show_library(self, playlists: Iterable[Playlist]) -> None:
        """Print every playlist in ``playlists``, or say there are none."""
        playlists = list(playlists)
        if not playlists:
            self.info("There are no playlists yet.")
            return
        for playlist in playlists:
            self.write("")
            self.write_lines(self.song_table(playlist))

    def status_bar(
        self, username: str, playlists: int, songs: int, duplicates: int
    ) -> None:
        """Print the line shown at the top of the menu.

        ``username`` is the signed-in account and the three numbers are the
        counts shown next to it: playlists, songs and repeated songs.
        """
        self.write(self.colourise("=" * LINE_WIDTH, "dim"))
        self.write(
            self.colourise("  MUSIC PLAYLIST SORTER", "bold", "cyan")
            + self.colourise("  (console edition)", "dim")
        )
        self.write(self.colourise("=" * LINE_WIDTH, "dim"))
        self.write(
            f"  Signed in as {self.colourise(username, 'bold')}   "
            + self.colourise(
                f"playlists: {playlists} | songs: {songs} | repeated songs: {duplicates}",
                "dim",
            )
        )
        self.write(self.colourise("=" * LINE_WIDTH, "dim"))


def read_masked(prompt: str, read_key: Callable[[], str]) -> str:
    """Read a password one key at a time and show ``*`` for each character.

    ``prompt`` is printed first.  ``read_key`` returns one key press as a
    string, so the tests can feed in the keys they like; the program passes
    ``_read_key``, which reads from the real keyboard.  Enter finishes the
    input, Backspace rubs out the last ``*``, and Ctrl-C or Ctrl-D stop the
    session, just as they do at any other prompt.
    """
    typed: list[str] = []
    write = sys.stdout.write
    write(prompt)
    sys.stdout.flush()
    try:
        while True:
            char = read_key()
            if char in ("\r", "\n"):
                break
            if char in ("\x7f", "\b"):
                # Backspace: take the last character off and rub out its '*'.
                if typed:
                    typed.pop()
                    write(ERASE)
                    sys.stdout.flush()
                continue
            if char == "\x03":
                raise KeyboardInterrupt
            if char == "\x04":
                raise EOFError
            if char < " ":
                # Any other control key (arrows, Tab) is simply ignored.
                continue
            typed.append(char)
            write(MASK)
            sys.stdout.flush()
    except KeyboardInterrupt:
        write("\n")
        raise SessionTerminated("Stopped by the user (Ctrl-C).") from None
    except EOFError:
        write("\n")
        raise SessionTerminated("Input closed (Ctrl-D).") from None
    write("\n")
    sys.stdout.flush()
    return "".join(typed)


def _read_key() -> str:  # pragma: no cover - needs a real terminal
    """Read one key press straight from the keyboard, without waiting for Enter.

    ``termios`` and ``tty`` are used on macOS and Linux to turn off the usual
    line-by-line input; on Windows the C runtime's ``msvcrt`` does the same
    job.  This is only ever called when the program is attached to a real
    terminal, so there is nothing sensible to do with it in the tests.
    """
    if os.name == "nt":
        import msvcrt

        return msvcrt.getwch()

    import termios
    import tty

    fd = sys.stdin.fileno()
    saved = termios.tcgetattr(fd)
    try:
        tty.setraw(fd)
        return sys.stdin.read(1)
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, saved)


def table_line(number: Any, song: str, singer: str, genre: str) -> str:
    """Build one padded row for a song table.

    ``number`` is the row number, and ``song``, ``singer`` and ``genre`` are
    the three columns.  Each value is padded to the shared column widths so
    rows line up under their headings.
    """
    return (
        "  "
        + cell(number, W_NUMBER, "right")
        + "  "
        + cell(song, W_TITLE)
        + "  "
        + cell(singer, W_SINGER)
        + "  "
        + cell(genre, W_GENRE)
    )
