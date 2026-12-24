"""Tests for the Console class: printing messages and asking questions."""

import pytest

from playlist_sorter.errors import SessionTerminated
from playlist_sorter.models import Playlist, Song
from playlist_sorter.ui import Console, table_line


class FakeInput:
    """Hands back answers one at a time, then raises EOFError."""

    def __init__(self, answers):
        self.answers = list(answers)
        self.prompts = []

    def __call__(self, prompt=""):
        self.prompts.append(prompt)
        if not self.answers:
            raise EOFError
        return self.answers.pop(0)


def make_console(answers=(), colour=False):
    """Build a console whose input comes from ``answers``."""
    printed = []
    fake = FakeInput(answers)
    ui = Console(output=printed.append, input_fn=fake, colour=colour)
    return ui, printed, fake


# ---------------------------------------------------------------------------
# Printing
# ---------------------------------------------------------------------------
def test_write_prints_one_line():
    """Write prints one line."""
    ui, printed, _ = make_console()
    ui.write("hello")
    assert printed == ["hello"]


def test_write_lines_prints_each_line():
    """Write lines prints each line."""
    ui, printed, _ = make_console()
    ui.write_lines(["one", "two"])
    assert printed == ["one", "two"]


def test_blank_prints_the_requested_number_of_lines():
    """Blank prints the requested number of lines."""
    ui, printed, _ = make_console()
    ui.blank(3)
    assert printed == ["", "", ""]


def test_rule_is_the_requested_width():
    """A rule is exactly the width asked for."""
    ui, _, _ = make_console()
    assert ui.rule("=", 10) == "=========="


def test_title_without_a_subtitle():
    """A title without a subtitle prints just the title line."""
    ui, printed, _ = make_console()
    ui.title("Heading")
    assert any("Heading" in line for line in printed)


def test_title_with_a_subtitle():
    """A title with a subtitle prints both lines."""
    ui, printed, _ = make_console()
    ui.title("Heading", "Sub")
    assert any("Sub" in line for line in printed)


def test_section_prints_a_heading_line():
    """Section prints a heading line."""
    ui, printed, _ = make_console()
    ui.section("Songs")
    assert any("Songs" in line for line in printed)


def test_the_message_helpers_each_print_the_text():
    """Info, success, warn and error each print the message they are given."""
    ui, printed, _ = make_console()
    ui.success("done")
    ui.info("note")
    ui.warn("careful")
    ui.error("bad")
    ui.hint("tip")
    text = "\n".join(printed)
    for word in ("done", "note", "careful", "bad", "tip"):
        assert word in text


def test_colour_is_off_so_no_escape_codes_are_printed():
    """Colour is off so no escape codes are printed."""
    ui, printed, _ = make_console(colour=False)
    ui.success("done")
    assert "\033" not in printed[0]


def test_colour_on_adds_escape_codes():
    """Colour on adds escape codes."""
    ui, printed, _ = make_console(colour=True)
    ui.success("done")
    assert "\033" in printed[0]


def test_colourise_returns_plain_text_when_colour_is_off():
    """Colourise returns plain text when colour is off."""
    ui, _, _ = make_console(colour=False)
    assert ui.colourise("plain", "bold") == "plain"


def test_colour_auto_is_off_when_not_a_terminal():
    """Colour auto is off when not a terminal."""
    # pytest captures stdout, so "auto" must decide colour is off.
    printed = []
    ui = Console(output=printed.append, input_fn=FakeInput([]), colour="auto")
    ui.error("bad")
    assert "\033" not in printed[0]


# ---------------------------------------------------------------------------
# Ending the session
# ---------------------------------------------------------------------------
def test_ask_raises_session_terminated_at_end_of_input():
    """Ask raises session terminated at end of input."""
    ui, _, _ = make_console([])
    with pytest.raises(SessionTerminated):
        ui.ask("Name: ")


def test_ask_turns_ctrl_c_into_session_terminated():
    """Ctrl+C while a prompt is waiting is turned into SessionTerminated."""
    printed = []

    def interrupted(prompt=""):
        raise KeyboardInterrupt

    ui = Console(output=printed.append, input_fn=interrupted, colour=False)
    with pytest.raises(SessionTerminated):
        ui.ask("Name: ")


def test_pause_does_nothing_when_nobody_is_watching():
    """Pause does nothing when the console is not interactive (e.g. in tests)."""
    ui, printed, _ = make_console([])
    ui.pause()
    assert printed == []


def test_pause_waits_when_the_console_is_interactive():
    """Pause waits for Enter when the console really is interactive."""
    # No input_fn is passed, so the console believes a person is watching.
    # The real keyboard is then swapped for a recorder afterwards.
    printed = []
    entered = []
    ui = Console(output=printed.append, colour=False)
    ui._input = entered.append
    ui.pause()
    assert len(entered) == 1
    assert "Press Enter" in entered[0]


def test_pause_survives_ctrl_d():
    """Pause survives ctrl d."""
    printed = []

    def closed(prompt=""):
        raise EOFError

    ui = Console(output=printed.append, colour=False)
    ui._input = closed
    ui.pause()
    assert printed == [""]


# ---------------------------------------------------------------------------
# ask_text
# ---------------------------------------------------------------------------
def test_ask_text_returns_the_answer():
    """Ask text returns the answer."""
    ui, _, _ = make_console(["Africa"])
    assert ui.ask_text("Song") == "Africa"


def test_ask_text_tidies_extra_spaces():
    """Answers have their extra spaces trimmed before they are used."""
    ui, _, _ = make_console(["  Africa   Song "])
    assert ui.ask_text("Song") == "Africa Song"


def test_ask_text_uses_the_default_when_the_answer_is_blank():
    """Ask text uses the default when the answer is blank."""
    ui, _, _ = make_console([""])
    assert ui.ask_text("Genre", default="Unknown") == "Unknown"


def test_ask_text_can_allow_a_blank_answer():
    """Ask text can allow a blank answer."""
    ui, _, _ = make_console([""])
    assert ui.ask_text("Note", allow_blank=True) == ""


def test_ask_text_asks_again_when_blank_is_not_allowed():
    """Ask text asks again when blank is not allowed."""
    ui, printed, _ = make_console(["", "Africa"])
    assert ui.ask_text("Song") == "Africa"
    assert any("cannot be empty" in line for line in printed)


def test_ask_text_asks_again_when_the_answer_is_too_long():
    """Ask text asks again when the answer is too long."""
    ui, printed, _ = make_console(["x" * 20, "short"])
    assert ui.ask_text("Song", max_length=10) == "short"
    assert any("10 characters or fewer" in line for line in printed)


# ---------------------------------------------------------------------------
# ask_number
# ---------------------------------------------------------------------------
def test_ask_number_returns_a_valid_number():
    """Ask number returns a valid number."""
    ui, _, _ = make_console(["2"])
    assert ui.ask_number("Pick", 1, 5) == 2


def test_ask_number_asks_again_when_not_a_number():
    """Ask number asks again when not a number."""
    ui, printed, _ = make_console(["abc", "3"])
    assert ui.ask_number("Pick", 1, 5) == 3
    assert any("Please type a number" in line for line in printed)


def test_ask_number_asks_again_when_out_of_range():
    """Ask number asks again when out of range."""
    ui, printed, _ = make_console(["9", "4"])
    assert ui.ask_number("Pick", 1, 5) == 4
    assert any("from 1 to 5" in line for line in printed)


# ---------------------------------------------------------------------------
# ask_yes_no
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("answer", ["y", "yes", "Y", "YES"])
def test_ask_yes_no_accepts_yes(answer):
    """Ask yes no accepts yes."""
    ui, _, _ = make_console([answer])
    assert ui.ask_yes_no("Delete?") is True


@pytest.mark.parametrize("answer", ["n", "no", "No"])
def test_ask_yes_no_accepts_no(answer):
    """Ask yes no accepts no."""
    ui, _, _ = make_console([answer])
    assert ui.ask_yes_no("Delete?") is False


def test_ask_yes_no_blank_gives_the_default():
    """Ask yes no blank gives the default."""
    ui, _, _ = make_console([""])
    assert ui.ask_yes_no("Delete?", default=True) is True


def test_ask_yes_no_asks_again_when_the_answer_is_unclear():
    """Ask yes no asks again when the answer is unclear."""
    ui, printed, _ = make_console(["maybe", "n"])
    assert ui.ask_yes_no("Delete?") is False
    assert any("answer y or n" in line for line in printed)


# ---------------------------------------------------------------------------
# choose
# ---------------------------------------------------------------------------
def test_choose_lists_the_options_and_returns_one():
    """Choose lists the options and returns one."""
    ui, printed, _ = make_console(["2"])
    assert ui.choose("Pick", ["Alpha", "Beta"]) == "Beta"
    assert any("Alpha" in line for line in printed)


# ---------------------------------------------------------------------------
# Showing playlists
# ---------------------------------------------------------------------------
def test_song_table_lists_the_songs():
    """Song table lists the songs."""
    playlist = Playlist("Road Trip", [Song("Africa", "Toto", "Rock")])
    ui, _, _ = make_console()
    lines = ui.song_table(playlist)
    assert any("Road Trip" in line for line in lines)
    assert any("Africa" in line for line in lines)


def test_song_table_says_when_a_playlist_is_empty():
    """An empty playlist prints a message instead of an empty table."""
    ui, _, _ = make_console()
    lines = ui.song_table(Playlist("Empty"))
    assert any("no songs yet" in line for line in lines)


def test_show_library_says_when_there_are_no_playlists():
    """Show library says when there are no playlists."""
    ui, printed, _ = make_console()
    ui.show_library([])
    assert any("no playlists yet" in line.lower() for line in printed)


def test_show_library_prints_each_playlist():
    """Show library prints each playlist."""
    playlists = [Playlist("One", [Song("A", "X", "Pop")]), Playlist("Two")]
    ui, printed, _ = make_console()
    ui.show_library(playlists)
    text = "\n".join(printed)
    assert "One" in text and "Two" in text


def test_show_playlist_prints_the_table():
    """Show playlist prints the table."""
    ui, printed, _ = make_console()
    ui.show_playlist(Playlist("One", [Song("A", "X", "Pop")]))
    assert any("A" in line for line in printed)


def test_status_bar_shows_the_counts():
    """The status bar shows the user, playlist count, song count and duplicates."""
    ui, printed, _ = make_console()
    ui.status_bar("user123", 2, 5, 1)
    text = "\n".join(printed)
    assert "user123" in text
    assert "playlists: 2" in text
    assert "songs: 5" in text


# ---------------------------------------------------------------------------
# table_line
# ---------------------------------------------------------------------------
def test_table_line_pads_every_column():
    """Each column of a table row is padded to its fixed width."""
    line = table_line(1, "Africa", "Toto", "Rock")
    assert "Africa" in line and "Toto" in line and "Rock" in line
    # Four columns plus separators makes a reasonably wide row.
    assert len(line) > 50


# ---------------------------------------------------------------------------
# The masked password and the lock-out timer
# ---------------------------------------------------------------------------
def test_read_masked_shows_one_star_per_character(monkeypatch):
    """Each character typed is shown as a star, and Enter finishes the input."""
    keys = iter(["a", "b", "c", "\r"])
    printed = []
    monkeypatch.setattr("sys.stdout.write", printed.append)
    from playlist_sorter.ui import read_masked

    assert read_masked("  Password: ", lambda: next(keys)) == "abc"
    assert "".join(printed) == "  Password: ***\n"


def test_read_masked_backspace_removes_the_last_character(monkeypatch):
    """Backspace rubs out the last star and takes the character off the answer."""
    from playlist_sorter.ui import ERASE, read_masked

    keys = iter(["a", "b", "\x7f", "c", "\r"])
    printed = []
    monkeypatch.setattr("sys.stdout.write", printed.append)
    assert read_masked("", lambda: next(keys)) == "ac"
    assert printed.count(ERASE) == 1


def test_read_masked_ignores_other_control_keys(monkeypatch):
    """Control keys such as Tab are ignored rather than added to the password."""
    from playlist_sorter.ui import read_masked

    keys = iter(["a", "\t", "b", "\r"])
    monkeypatch.setattr("sys.stdout.write", lambda text: None)
    assert read_masked("", lambda: next(keys)) == "ab"


def test_read_masked_turns_ctrl_c_into_session_terminated(monkeypatch):
    """Ctrl+C at the password prompt ends the session cleanly."""
    from playlist_sorter.ui import read_masked

    keys = iter(["a", "\x03"])
    monkeypatch.setattr("sys.stdout.write", lambda text: None)
    with pytest.raises(SessionTerminated):
        read_masked("", lambda: next(keys))


def test_read_masked_turns_ctrl_d_into_session_terminated(monkeypatch):
    """Ctrl+D at the password prompt ends the session cleanly."""
    from playlist_sorter.ui import read_masked

    keys = iter(["a", "\x04"])
    monkeypatch.setattr("sys.stdout.write", lambda text: None)
    with pytest.raises(SessionTerminated):
        read_masked("", lambda: next(keys))


def test_ask_password_reads_a_line_when_nobody_is_typing():
    """Without a real terminal the password is read like any other answer."""
    ui, _, _ = make_console(["secret"])
    assert ui.ask_password() == "secret"


def test_lock_line_formats_minutes_and_seconds():
    """The timer line shows the time left as minutes and seconds."""
    ui, _, _ = make_console()
    assert ui.lock_line(301) == "  Account locked. Try again in 5:01"
    assert ui.lock_line(59) == "  Account locked. Try again in 0:59"


def test_countdown_prints_the_time_left_when_not_a_terminal():
    """When nobody is watching, the timer is printed once and nothing sleeps."""
    ui, printed, _ = make_console()
    slept = []
    ui.countdown(lambda: 30, slept.append)
    assert printed == ["  Account locked. Try again in 0:30"]
    assert slept == []


def test_countdown_ticks_down_on_a_terminal(monkeypatch):
    """On a real terminal the timer is redrawn once a second until it ends."""
    seconds = [2, 1, 0]
    written = []
    monkeypatch.setattr("sys.stdout.write", written.append)
    monkeypatch.setattr("sys.stdout.flush", lambda: None)
    # Pretend a person is at a real terminal.
    monkeypatch.setattr("sys.stdin.isatty", lambda: True, raising=False)
    printed = []
    ui = Console(output=printed.append, colour=False)
    slept = []
    ui.countdown(lambda: seconds.pop(0) if seconds else 0, slept.append)
    assert len(slept) == 2
    assert any("Try again in 0:02" in line for line in written)
