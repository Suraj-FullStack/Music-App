"""Console presentation toolkit: safe I/O, formatting and prompt helpers.

Everything the user sees is produced here so the rest of the program can stay
free of ``print`` calls.  Splitting it out has three benefits:

* **Testability** - :class:`ConsoleUI` writes through injectable ``output`` /
  ``input_fn`` callables, so pytest can drive whole menu flows with a scripted
  list of answers and capture every rendered line.
* **Robustness** - every prompt validates its answer and re-asks on bad input,
  and ``EOFError``/``KeyboardInterrupt`` are converted into a clean exit rather
  than a traceback.
* **Consistency** - one place defines colours, rules, table widths and number
  formatting, so the whole application looks like one product.
"""

from __future__ import annotations

import sys
from typing import Callable, Sequence

from .errors import SessionTerminated, ValidationError
from .models import Playlist
from .utils import pad, pluralise

#: ANSI colour codes.  Disabled automatically when output is not a TTY (e.g.
#: when piped to a file or captured by pytest) and when ``--no-colour`` is used.
_COLOURS = {
    "reset": "\033[0m",
    "bold": "\033[1m",
    "dim": "\033[2m",
    "red": "\033[31m",
    "green": "\033[32m",
    "yellow": "\033[33m",
    "blue": "\033[34m",
    "magenta": "\033[35m",
    "cyan": "\033[36m",
    "white": "\033[37m",
}

#: Column widths for the playlist/song tables shown on screen.
_W_NUM = 4
_W_TITLE = 30
_W_SINGER = 20
_W_GENRE = 13

#: Width of the decorative rules.
_RULE_WIDTH = 74


class ConsoleUI:
    """Renders messages and asks validated questions.

    Parameters
    ----------
    output:
        Callable receiving one line (or block) of text; defaults to ``print``.
    input_fn:
        Callable returning a raw answer string; defaults to :func:`input`.
    colour:
        Whether to emit ANSI colour codes.  The default is "auto", which
        enables colour only when ``output`` is the real terminal.
    """

    def __init__(
        self,
        output: Callable[[str], None] | None = None,
        input_fn: Callable[[str], str] | None = None,
        colour: bool | str = "auto",
    ) -> None:
        self._output = output or print
        self._input = input_fn or input
        if colour == "auto":
            self._colour = bool(getattr(sys.stdout, "isatty", lambda: False)())
        else:
            self._colour = bool(colour)

    # -- low level ---------------------------------------------------------
    def write(self, text: str = "") -> None:
        """Print one string exactly as given (no wrapping/colouring)."""
        self._output(text)

    def write_lines(self, lines: Sequence[str]) -> None:
        """Print each line in ``lines``."""
        for line in lines:
            self._output(line)

    def style(self, text: str, *styles: str) -> str:
        """Wrap ``text`` in ANSI styles when colour is enabled."""
        if not self._colour or not styles:
            return text
        prefix = "".join(_COLOURS.get(style, "") for style in styles)
        return f"{prefix}{text}{_COLOURS['reset']}"

    def rule(self, char: str = "-", width: int = _RULE_WIDTH) -> str:
        """Return a horizontal rule."""
        return self.style(char * width, "dim")

    def blank(self, count: int = 1) -> None:
        """Print ``count`` blank lines."""
        for _ in range(count):
            self._output("")

    # -- semantic messages -------------------------------------------------
    def header(self, title: str, subtitle: str | None = None) -> None:
        """Print a boxed section header."""
        self._output(self.rule("="))
        self._output(self.style(f" {title.upper()}", "bold", "cyan"))
        if subtitle:
            self._output(self.style(f" {subtitle}", "dim"))
        self._output(self.rule("="))

    def section(self, title: str) -> None:
        """Print a smaller section divider used inside a screen."""
        self._output("")
        self._output(self.style(f"── {title} " + "─" * max(0, _RULE_WIDTH - len(title) - 4), "dim"))

    def success(self, message: str) -> None:
        """Print a green success line with a tick."""
        self._output(self.style(f"  ✔ {message}", "green"))

    def info(self, message: str) -> None:
        """Print an informational line."""
        self._output(self.style(f"  ℹ {message}", "cyan"))

    def warn(self, message: str) -> None:
        """Print a yellow warning line."""
        self._output(self.style(f"  ⚠ {message}", "yellow"))

    def error(self, message: str) -> None:
        """Print a red error line."""
        self._output(self.style(f"  ✖ {message}", "red"))

    def hint(self, message: str) -> None:
        """Print a dim helper line (e.g. "press Enter to keep value")."""
        self._output(self.style(f"    {message}", "dim"))

    # -- prompts -----------------------------------------------------------
    def ask(self, prompt: str) -> str:
        """Read one raw line, converting Ctrl-D/Ctrl-C into a clean shutdown."""
        try:
            return self._input(prompt)
        except EOFError as exc:  # Ctrl-D ends the input stream
            raise SessionTerminated("Input stream closed (Ctrl-D).") from exc
        except KeyboardInterrupt as exc:  # Ctrl-C
            self._output("")
            raise SessionTerminated("Interrupted by user (Ctrl-C).") from exc

    def ask_text(
        self,
        prompt: str,
        *,
        allow_blank: bool = False,
        default: str | None = None,
        max_length: int = 120,
        validators: Sequence[Callable[[str], None]] = (),
    ) -> str:
        """Ask for free text until it passes basic and custom validation.

        Parameters
        ----------
        allow_blank:
            When ``True`` an empty answer returns ``default`` (or ``""``).
        default:
            Value used for a blank answer; shown in the prompt as ``[default]``.
        max_length:
            Reject answers longer than this without re-prompting forever.
        validators:
            Extra callables raising :class:`ValidationError` for bad input.
        """
        suffix = f" [{default}]" if default is not None else ""
        while True:
            raw = self.ask(f"{prompt}{suffix}: ")
            value = " ".join(raw.split())
            if not value:
                if default is not None:
                    return default
                if allow_blank:
                    return ""
                self.error("This field cannot be empty.")
                continue
            if len(value) > max_length:
                self.error(f"Please use at most {max_length} characters.")
                continue
            try:
                for validator in validators:
                    validator(value)
            except ValidationError as exc:
                self.error(str(exc))
                continue
            return value

    def ask_int(
        self,
        prompt: str,
        *,
        minimum: int | None = None,
        maximum: int | None = None,
        allow_blank: bool = False,
    ) -> int | None:
        """Ask for an integer within an inclusive range.

        Returns ``None`` for a blank answer when ``allow_blank`` is true.
        """
        while True:
            raw = self.ask(f"{prompt}: ").strip()
            if not raw:
                if allow_blank:
                    return None
                self.error("Please enter a number.")
                continue
            try:
                value = int(raw)
            except ValueError:
                self.error(f"'{raw}' is not a whole number.")
                continue
            if minimum is not None and value < minimum:
                self.error(f"Please enter {minimum} or more.")
                continue
            if maximum is not None and value > maximum:
                self.error(f"Please enter {maximum} or less.")
                continue
            return value

    def ask_yes_no(self, prompt: str, *, default: bool = False) -> bool:
        """Ask a yes/no question; blank input returns ``default``."""
        marker = "[Y/n]" if default else "[y/N]"
        while True:
            raw = self.ask(f"{prompt} {marker}: ").strip().casefold()
            if not raw:
                return default
            if raw in {"y", "yes"}:
                return True
            if raw in {"n", "no"}:
                return False
            self.error("Please answer 'y' or 'n'.")

    def choose(
        self,
        prompt: str,
        options: Sequence[str],
        *,
        allow_blank: bool = False,
    ) -> str | None:
        """Ask the user to pick one of ``options`` by number.

        Returns the chosen option string, or ``None`` when the user submitted a
        blank answer and ``allow_blank`` is true.
        """
        for index, option in enumerate(options, start=1):
            self._output(f"  {index}. {option}")
        while True:
            raw = self.ask(f"{prompt}: ").strip()
            if not raw and allow_blank:
                return None
            if not raw.isdigit():
                self.error("Enter the number of your choice.")
                continue
            index = int(raw)
            if not 1 <= index <= len(options):
                self.error(f"Choose a number between 1 and {len(options)}.")
                continue
            return options[index - 1]

    def pause(self, message: str = "Press Enter to continue…") -> None:
        """Wait for the user to acknowledge before returning to the menu."""
        try:
            self._input(message)
        except (EOFError, KeyboardInterrupt):
            # A pause should never terminate the session by itself.
            self._output("")

    # -- data rendering ----------------------------------------------------
    def table_header(self) -> list[str]:
        """Return the column headings for the song table."""
        return [
            "  "
            + pad("#", _W_NUM, "right")
            + "  "
            + pad("SONG", _W_TITLE)
            + "  "
            + pad("SINGER", _W_SINGER)
            + "  "
            + pad("GENRE", _W_GENRE)
        ]

    def render_playlist(self, playlist: Playlist, *, show_ids: bool = False) -> list[str]:
        """Render one playlist as a heading plus a padded song table."""
        heading = (
            f"  {self.style(playlist.name, 'bold')}  "
            + self.style(f"({pluralise(len(playlist), 'song')})", "dim")
        )
        lines = [heading]
        if not playlist.songs:
            lines.append(self.style("    (empty playlist)", "dim"))
            return lines
        lines.append("  " + pad("-" * _W_NUM, _W_NUM, "right")
                     + "  " + pad("-" * _W_TITLE, _W_TITLE)
                     + "  " + pad("-" * _W_SINGER, _W_SINGER)
                     + "  " + pad("-" * _W_GENRE, _W_GENRE))
        for position, song in enumerate(playlist.songs, start=1):
            row = (
                "  "
                + pad(str(position), _W_NUM, "right")
                + "  "
                + pad(song.name, _W_TITLE)
                + "  "
                + pad(song.singer, _W_SINGER)
                + "  "
                + pad(song.genre, _W_GENRE)
            )
            if show_ids:
                row += "  " + self.style(song.song_id, "dim")
            lines.append(row)
        return lines

    def render_library(self, playlists: Sequence[Playlist], *, limit: int | None = None) -> None:
        """Print every playlist; ``limit`` caps the number shown."""
        if not playlists:
            self.info("No playlists yet. Choose option 1 to add a song, or 10 to import a file.")
            return
        shown = playlists if limit is None else playlists[:limit]
        for index, playlist in enumerate(shown, start=1):
            self._output("")
            self._output(self.style(f"Playlist {index}/{len(playlists)}", "magenta"))
            self.write_lines(self.render_playlist(playlist))
        if limit is not None and len(playlists) > limit:
            self.info(f"{len(playlists) - limit} more playlist(s) not shown.")

    # -- banners -----------------------------------------------------------
    def banner(self, stats: dict[str, int], username: str) -> None:
        """Print the post-login dashboard banner with live library counts."""
        self._output(self.rule("="))
        self._output(self.style("  MUSIC PLAYLIST SORTER", "bold", "cyan")
                     + self.style("  —  console edition", "dim"))
        self._output(self.rule("="))
        self._output(
            f"  Signed in as {self.style(username, 'bold')}   "
            + self.style(
                f"playlists: {stats['playlists']}  |  songs: {stats['songs']}  "
                f"|  duplicated titles: {stats['duplicates']}",
                "dim",
            )
        )
        self._output(self.rule("="))
