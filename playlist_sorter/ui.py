"""Everything that puts text on the screen and reads text from the keyboard.

Keeping the input and output in one small class means the rest of the program
can be tested without a keyboard: the tests pass in their own ``output`` and
``input`` functions and check what was printed.
"""

import sys

from .errors import SessionTerminated
from .utils import cell, plural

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

    def __init__(self, output=None, input_fn=None, colour="auto"):
        """Set up the console.

        ``output`` and ``input_fn`` can be swapped out so the tests can feed
        in answers and read back what was printed, without a real keyboard.
        ``colour`` is normally left as "auto", which turns colour on only when
        the output is a real terminal.
        """
        self._output = output or print
        self._input = input_fn or input
        # When a different input function is supplied (as the tests do) nobody
        # is watching the screen, so the "press Enter" pauses are skipped.
        self.interactive = input_fn is None
        if colour == "auto":
            colour = getattr(sys.stdout, "isatty", lambda: False)()
        self.colour = bool(colour)

    # -- printing ----------------------------------------------------------
    def write(self, text=""):
        """Print one line exactly as it is."""
        self._output(text)

    def write_lines(self, lines):
        """Print each line in ``lines``."""
        for line in lines:
            self._output(line)

    def blank(self, count=1):
        """Print ``count`` empty lines."""
        for _ in range(count):
            self._output("")

    def colourise(self, text, *styles):
        """Add colour codes to ``text``, or return it unchanged if colour is off."""
        if not self.colour:
            return text
        start = "".join(COLOURS.get(style, "") for style in styles)
        return f"{start}{text}{COLOURS['reset']}"

    def rule(self, char="-", width=LINE_WIDTH):
        """Return a horizontal line."""
        return char * width

    def title(self, text, subtitle=None):
        """Print a heading in a box made of '=' signs."""
        self.write(self.colourise("=" * LINE_WIDTH, "dim"))
        self.write(self.colourise(f"  {text}", "bold", "cyan"))
        if subtitle:
            self.write(self.colourise(f"  {subtitle}", "dim"))
        self.write(self.colourise("=" * LINE_WIDTH, "dim"))

    def section(self, text):
        """Print a smaller heading."""
        self.write("")
        self.write(self.colourise(f"-- {text} " + "-" * (LINE_WIDTH - len(text) - 4), "dim"))

    def success(self, text):
        """Print a message about something that worked."""
        self.write(self.colourise(f"  [OK] {text}", "green"))

    def info(self, text):
        """Print a general information message."""
        self.write(self.colourise(f"  {text}", "cyan"))

    def warn(self, text):
        """Print a warning."""
        self.write(self.colourise(f"  [!] {text}", "yellow"))

    def error(self, text):
        """Print an error message."""
        self.write(self.colourise(f"  [X] {text}", "red"))

    def hint(self, text):
        """Print a dimmed hint under a prompt."""
        self.write(self.colourise(f"      {text}", "dim"))

    # -- asking ------------------------------------------------------------
    def ask(self, prompt):
        """Read one line of text, treating Ctrl-D and Ctrl-C as "quit"."""
        try:
            return self._input(prompt)
        except EOFError:
            raise SessionTerminated("Input closed (Ctrl-D).") from None
        except KeyboardInterrupt:
            self.write("")
            raise SessionTerminated("Stopped by the user (Ctrl-C).") from None

    def ask_text(self, prompt, default=None, max_length=120, allow_blank=False):
        """Ask for some text and keep asking until the answer is usable.

        If ``default`` is given, pressing Enter keeps that value.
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

    def ask_number(self, prompt, lowest, highest):
        """Ask for a whole number between ``lowest`` and ``highest``."""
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

    def ask_yes_no(self, prompt, default=False):
        """Ask a yes/no question.  Pressing Enter gives ``default``."""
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

    def choose(self, prompt, options):
        """Show ``options`` as a numbered list and return the one chosen."""
        for number, option in enumerate(options, start=1):
            self.write(f"  {number}. {option}")
        index = self.ask_number(prompt, 1, len(options))
        return options[index - 1]

    def pause(self):
        """Wait for the user to press Enter before showing the menu again."""
        if not self.interactive:
            return
        try:
            self._input("Press Enter to continue...")
        except (EOFError, KeyboardInterrupt):
            self.write("")

    # -- showing playlists -------------------------------------------------
    def song_table(self, playlist):
        """Return the lines of a table listing one playlist's songs."""
        lines = [self.colourise(f"  {playlist.name} ({plural(len(playlist), 'song')})", "bold")]
        if not playlist.songs:
            lines.append(self.colourise("    (no songs yet)", "dim"))
            return lines

        lines.append(table_line("#", "SONG", "SINGER", "GENRE"))
        for number, song in enumerate(playlist.songs, start=1):
            lines.append(table_line(number, song.name, song.singer, song.genre))
        return lines

    def show_playlist(self, playlist):
        """Print one playlist and its songs."""
        self.write_lines(self.song_table(playlist))

    def show_library(self, playlists):
        """Print every playlist in the library."""
        if not playlists:
            self.info("There are no playlists yet.")
            return
        for playlist in playlists:
            self.write("")
            self.write_lines(self.song_table(playlist))

    def status_bar(self, username, playlists, songs, duplicates):
        """Print the line shown at the top of the menu."""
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


def table_line(number, song, singer, genre):
    """Build one padded row for a song table."""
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
