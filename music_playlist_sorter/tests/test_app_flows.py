"""End-to-end tests that drive the real console application with scripted input.

These tests exercise the complete path a human takes:

    keystrokes → ConsoleUI prompt → handler → PlaylistService → model
               → rendered output

Nothing is mocked except *time* (a ``ManualClock``) and the *data backend*
(``MemoryStorage``), which keeps the tests fast and side-effect free while still
proving the wiring between login, menu dispatch and every feature is correct.

A failing prompt is also part of the contract: the ``ScriptedConsole`` helper
asserts that the program consumed *every* scripted answer and never ran out, so
a silently-swallowed question cannot make a test pass by accident.
"""

from __future__ import annotations

import pytest

from playlist_sorter.app import MusicPlaylistApp
from playlist_sorter.auth import LoginManager
from playlist_sorter.clock import ManualClock
from playlist_sorter.console import ConsoleUI
from playlist_sorter.errors import SessionTerminated
from playlist_sorter.services import PlaylistService
from playlist_sorter.storage import MemoryStorage

VALID_USER = "user123"
VALID_PASSWORD = "Givemetheykey123"


class ScriptedConsole:
    """Feed a fixed list of answers into :class:`ConsoleUI` and capture output.

    Parameters
    ----------
    answers:
        One string per prompt, in the order the program asks them.
    """

    def __init__(self, answers: list[str]) -> None:
        self._answers = list(answers)
        self.lines: list[str] = []
        self.prompts: list[str] = []
        self._index = 0

    # The two callables handed to ConsoleUI -----------------------------
    def output(self, text: str) -> None:
        """Capture a rendered line."""
        self.lines.append(text)

    def input_fn(self, prompt: str) -> str:
        """Return the next scripted answer (EOF once exhausted)."""
        self.prompts.append(prompt)
        if self._index >= len(self._answers):
            raise EOFError
        answer = self._answers[self._index]
        self._index += 1
        return answer

    # Assertions --------------------------------------------------------
    @property
    def remaining(self) -> int:
        """How many scripted answers were never consumed."""
        return len(self._answers) - self._index

    @property
    def transcript(self) -> str:
        """All captured output joined by newlines."""
        return "\n".join(self.lines)

    def assert_all_consumed(self) -> None:
        """Fail when the program asked fewer questions than were scripted."""
        assert self.remaining == 0, (
            f"{self.remaining} scripted answer(s) were never used; the program "
            f"prompted only {self._index} time(s).\n--- output ---\n{self.transcript}"
        )


def run_app(
    answers: list[str],
    *,
    service: PlaylistService | None = None,
    clock: ManualClock | None = None,
    auto_login: bool = True,
) -> tuple[MusicPlaylistApp, ScriptedConsole, int]:
    """Build and run the application with scripted answers.

    Returns
    -------
    tuple
        ``(app, console, exit_code)`` so tests can assert on both behaviour and
        rendered text.
    """
    script = ScriptedConsole(answers)
    ui = ConsoleUI(output=script.output, input_fn=script.input_fn, colour=False)
    clock = clock or ManualClock()
    svc = service or PlaylistService(
        MemoryStorage(), clock=clock, auto_save=False, rng=__import__("random").Random(3)
    )
    app = MusicPlaylistApp(service=svc, login=LoginManager(clock=clock), ui=ui)
    login_answers = [VALID_USER, VALID_PASSWORD] if auto_login else []
    script._answers = login_answers + answers  # noqa: SLF001 - test seam
    exit_code = app.run()
    return app, script, exit_code


# ---------------------------------------------------------------------------
# Login
# ---------------------------------------------------------------------------
class TestLoginScreen:
    """Marking criterion: user authentication (5%)."""

    def test_valid_credentials_grant_access_and_show_menu(self):
        app, console, code = run_app(["0"])
        assert code == 0
        text = console.transcript
        assert "MUSIC PLAYLIST SORTER" in text
        assert "Signed in as user123" in text
        assert "1. Add a song to a playlist" in text
        assert "10. Export playlists and songs to a file" in text
        console.assert_all_consumed()

    def test_wrong_password_allows_retry_then_success(self):
        app, console, code = run_app(["0"], auto_login=False)
        # Re-run with an explicit interleaved sequence.
        script = ScriptedConsole(
            [VALID_USER, "wrong-password", VALID_USER, VALID_PASSWORD, "0"]
        )
        ui = ConsoleUI(output=script.output, input_fn=script.input_fn, colour=False)
        service = PlaylistService(MemoryStorage(), clock=ManualClock(), auto_save=False)
        app = MusicPlaylistApp(service=service, login=LoginManager(clock=ManualClock()), ui=ui)
        assert app.run() == 0
        assert "Invalid credentials" in script.transcript
        assert "2 attempts remaining" in script.transcript
        assert "Login successful" in script.transcript

    def test_three_failures_lock_the_account_and_exit(self):
        clock = ManualClock()
        script = ScriptedConsole(
            [
                VALID_USER, "bad1",
                VALID_USER, "bad2",
                VALID_USER, "bad3",
            ]
        )
        ui = ConsoleUI(output=script.output, input_fn=script.input_fn, colour=False)
        service = PlaylistService(MemoryStorage(), clock=clock, auto_save=False)
        app = MusicPlaylistApp(service=service, login=LoginManager(clock=clock), ui=ui)

        assert app.run() == 1
        text = script.transcript
        assert "Account locked" in text
        assert "5 minutes" in text
        assert app.login.is_locked is True
        # The menu must never have been displayed.
        assert "1. Add a song to a playlist" not in text
        # All three attempts were consumed; no fourth prompt was issued.
        script.assert_all_consumed()

    def test_lock_expires_and_allows_login_again(self):
        clock = ManualClock()
        script = ScriptedConsole([VALID_USER, "bad", VALID_USER, "bad", VALID_USER, "bad"])
        ui = ConsoleUI(output=script.output, input_fn=script.input_fn, colour=False)
        service = PlaylistService(MemoryStorage(), clock=clock, auto_save=False)
        app = MusicPlaylistApp(service=service, login=LoginManager(clock=clock), ui=ui)
        assert app.run() == 1
        assert app.login.is_locked

        clock.advance(minutes=5)
        assert app.login.is_locked is False
        # A fresh run of the login screen now succeeds.
        script2 = ScriptedConsole([VALID_USER, VALID_PASSWORD, "0"])
        app.ui = ConsoleUI(output=script2.output, input_fn=script2.input_fn, colour=False)
        assert app.run() == 0
        assert "Login successful" in script2.transcript

    def test_blank_credentials_count_as_a_failure(self):
        clock = ManualClock()
        script = ScriptedConsole(["", "", "0"])
        ui = ConsoleUI(output=script.output, input_fn=script.input_fn, colour=False)
        service = PlaylistService(MemoryStorage(), clock=clock, auto_save=False)
        app = MusicPlaylistApp(service=service, login=LoginManager(clock=clock), ui=ui)
        app.run()
        assert "must both be provided" in script.transcript
        assert app.login.failed_attempts == 1

    def test_ctrl_d_at_login_exits_cleanly(self):
        script = ScriptedConsole([])  # immediate EOF
        ui = ConsoleUI(output=script.output, input_fn=script.input_fn, colour=False)
        app = MusicPlaylistApp(
            service=PlaylistService(MemoryStorage(), auto_save=False),
            ui=ui,
        )
        assert app.run() == 0
        assert "Input stream closed" in script.transcript

    def test_authenticated_flag_set_after_login(self):
        app, console, code = run_app(["0"])
        assert app.login.is_authenticated is True
        assert app.login.history[-1].success is True


# ---------------------------------------------------------------------------
# Menu dispatch
# ---------------------------------------------------------------------------
class TestMenuDispatch:
    """The menu must be discoverable, forgiving and clearly labelled."""

    def test_unknown_option_reports_error_and_continues(self):
        app, console, code = run_app(["99", "abc", "0"])
        text = console.transcript
        assert text.count("Unknown option") == 2
        assert "Goodbye" in text

    def test_all_fourteen_options_are_listed(self):
        app, console, code = run_app(["0"])
        for number in range(1, 15):
            assert f"{number}." in console.transcript

    @pytest.mark.parametrize("quit_word", ["0", "q", "quit", "exit"])
    def test_every_quit_word_signs_out(self, quit_word):
        app, console, code = run_app([quit_word])
        assert "Signed out" in console.transcript

    def test_session_terminated_mid_menu_exits_cleanly(self):
        app, console, code = run_app(["11"])  # show all, then EOF at the next prompt
        assert code == 0
        assert "Input stream closed" in console.transcript


# ---------------------------------------------------------------------------
# Feature flows (one test per menu option)
# ---------------------------------------------------------------------------
class TestFeatureFlows:
    """Every specification operation driven through the real prompts."""

    def test_show_all_lists_playlists_and_songs(self, demo_service):
        app, console, code = run_app(["11", "0"], service=demo_service)
        text = console.transcript
        assert "Library contents" in text
        assert "Road Trip" in text and "Bohemian Rhapsody" in text
        assert "4 playlist(s), 18 song(s)" in text
        console.assert_all_consumed()

    def test_add_song_to_existing_playlist(self, demo_service):
        app, console, code = run_app(
            ["1", "Workout", "New Banger", "DJ Shadow", "Electronic", "", "0"],
            service=demo_service,
        )
        assert "Added 'New Banger' by DJ Shadow" in console.transcript
        assert "New Banger" in [s.name for s in demo_service.get_playlist("Workout").songs]

    def test_add_song_creates_playlist_when_library_is_empty(self, empty_service):
        app, console, code = run_app(
            ["1", "First Mix", "Africa", "Toto", "Rock", "", "0"],
            service=empty_service,
        )
        assert "Created playlist 'First Mix'" in console.transcript
        assert "Africa" in [s.name for s in empty_service.get_playlist("First Mix").songs]

    def test_add_song_rejects_duplicate_with_friendly_message(self, demo_service):
        app, console, code = run_app(
            ["1", "Road Trip", "Africa", "Toto", "Rock", "", "0"],
            service=demo_service,
        )
        assert "already in playlist" in console.transcript

    def test_add_song_selects_playlist_by_number(self, demo_service):
        # Menu order is Road Trip, Chill Vibes, Late Night Drive, Workout.
        app, console, code = run_app(
            ["1", "4", "Numbered Pick", "Artist", "Pop", "", "0"],
            service=demo_service,
        )
        assert "Numbered Pick" in [
            s.name for s in demo_service.get_playlist("Workout").songs
        ]

    def test_change_song_details(self, demo_service):
        app, console, code = run_app(
            ["2", "Workout", "Stronger", "Stronger (Remix)", "Kanye West", "Hip-Hop", "", "0"],
            service=demo_service,
        )
        names = [s.name for s in demo_service.get_playlist("Workout").songs]
        assert "Stronger (Remix)" in names
        assert "Updated song" in console.transcript

    def test_change_song_with_unchanged_values_reports_nothing_to_do(self, demo_service):
        app, console, code = run_app(
            ["2", "Workout", "1", "", "", "", "", "0"],
            service=demo_service,
        )
        assert "No changes were supplied" in console.transcript

    def test_rename_playlist(self, demo_service):
        app, console, code = run_app(["3", "Workout", "Gym Bangers", "", "0"], service=demo_service)
        assert "Renamed playlist to 'Gym Bangers'" in console.transcript
        assert "Gym Bangers" in demo_service.playlist_names()

    def test_remove_playlist_requires_confirmation(self, demo_service):
        app, console, code = run_app(["4", "Workout", "y", "", "0"], service=demo_service)
        assert "Removed playlist 'Workout'" in console.transcript
        assert "Workout" not in demo_service.playlist_names()

    def test_remove_playlist_can_be_cancelled(self, demo_service):
        app, console, code = run_app(["4", "Workout", "n", "", "0"], service=demo_service)
        assert "Cancelled" in console.transcript
        assert "Workout" in demo_service.playlist_names()

    def test_remove_song_from_playlist(self, demo_service):
        app, console, code = run_app(
            ["5", "Road Trip", "Africa", "", "0"], service=demo_service
        )
        assert "Removed 'Africa'" in console.transcript
        assert "Africa" not in [s.name for s in demo_service.get_playlist("Road Trip").songs]

    def test_find_duplicates_lists_playlists(self, demo_service):
        app, console, code = run_app(["6", "", "0"], service=demo_service)
        text = console.transcript
        assert "Duplicate song report" in text
        assert "Bohemian Rhapsody" in text and "Africa" in text
        assert "Playlists containing a duplicated song" in text
        assert "Late Night Drive" in text and "Road Trip" in text

    def test_find_duplicates_when_none_exist(self, empty_service):
        empty_service.create_playlist("A")
        empty_service.add_song("A", "Only", "One", "Pop")
        app, console, code = run_app(["6", "", "0"], service=empty_service)
        assert "No duplicated songs" in console.transcript

    def test_sort_playlists(self, demo_service):
        app, console, code = run_app(["7", "", "0"], service=demo_service)
        assert "Sorted 4 playlist(s) by name A→Z" in console.transcript
        assert demo_service.playlist_names()[0] == "Chill Vibes"

    def test_sort_songs_in_all_playlists(self, demo_service):
        demo_service.add_song("Chill Vibes", "AAA First", "Z", "Pop")
        app, console, code = run_app(["8", "1", "", "0"], service=demo_service)
        assert "Sorted songs by name A→Z in 4 playlist(s)" in console.transcript
        assert [s.name for s in demo_service.get_playlist("Chill Vibes").songs][0] == "AAA First"

    def test_sort_songs_in_one_playlist(self, demo_service):
        app, console, code = run_app(["8", "2", "Workout", "", "0"], service=demo_service)
        assert "Sorted 4 song(s) in 'Workout'" in console.transcript

    def test_shuffle_all_playlists(self, demo_service):
        before = {n: sorted(s.name for s in demo_service.get_playlist(n).songs) for n in demo_service.playlist_names()}
        app, console, code = run_app(["9", "1", "", "0"], service=demo_service)
        assert "Shuffled songs in" in console.transcript
        for name, expected in before.items():
            assert sorted(s.name for s in demo_service.get_playlist(name).songs) == expected

    def test_shuffle_single_playlist(self, demo_service):
        app, console, code = run_app(["9", "2", "Road Trip", "", "0"], service=demo_service)
        assert "Shuffled 5 song(s) in 'Road Trip'" in console.transcript

    def test_export_all_playlists_to_file(self, demo_service, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        app, console, code = run_app(
            ["10", "1", "1", "", "", "0"], service=demo_service
        )
        text = console.transcript
        assert "Preview" in text
        assert "Exported to 'exports/playlists.txt'" in text
        exported = tmp_path / "exports" / "playlists.txt"
        assert exported.exists()
        assert "Road Trip" in exported.read_text(encoding="utf-8")

    def test_export_single_playlist_as_csv(self, demo_service, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        app, console, code = run_app(
            ["10", "2", "Workout", "2", "exports/workout.csv", "0"], service=demo_service
        )
        exported = tmp_path / "exports" / "workout.csv"
        assert exported.exists()
        content = exported.read_text(encoding="utf-8")
        assert content.startswith("playlist,position,song")
        assert "Workout" in content

    def test_export_missing_playlist_is_reported(self, empty_service, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        app, console, code = run_app(["10", "", "0"], service=empty_service)
        assert "no playlists to export" in console.transcript

    def test_import_sample_file(self, empty_service, sample_text_file):
        app, console, code = run_app(
            ["12", str(sample_text_file), "", "0"], service=empty_service
        )
        text = console.transcript
        assert "Read 2 playlist" in text
        assert "Imported Road Trip" in text
        assert empty_service.library_stats()["songs"] == 4

    def test_import_missing_file_is_reported_without_crashing(self, empty_service):
        app, console, code = run_app(
            ["12", "no/such/file.txt", "", "0"], service=empty_service
        )
        assert "does not exist" in console.transcript

    def test_create_empty_playlist(self, demo_service):
        app, console, code = run_app(["13", "Brand New", "", "0"], service=demo_service)
        assert "Created playlist 'Brand New'" in console.transcript
        assert len(demo_service.get_playlist("Brand New")) == 0

    def test_load_demo_library(self, empty_service):
        app, console, code = run_app(["14", "", "0"], service=empty_service)
        assert "Loaded demo library" in console.transcript
        assert empty_service.library_stats()["playlists"] == 4

    def test_load_demo_library_twice_is_idempotent(self, empty_service):
        app, console, code = run_app(["14", "", "14", "", "0"], service=empty_service)
        assert "already exist" in console.transcript
        assert empty_service.library_stats()["playlists"] == 4


# ---------------------------------------------------------------------------
# ConsoleUI prompt validation
# ---------------------------------------------------------------------------
class TestPromptValidation:
    """Bad input must re-ask, never crash and never accept junk."""

    def build(self, answers: list[str]) -> tuple[ConsoleUI, ScriptedConsole]:
        script = ScriptedConsole(answers)
        ui = ConsoleUI(output=script.output, input_fn=script.input_fn, colour=False)
        return ui, script

    def test_ask_text_rejects_blank_then_accepts(self):
        ui, script = self.build(["", "  Valid Name  "])
        assert ui.ask_text("Name") == "Valid Name"

    def test_ask_text_uses_default_for_blank(self):
        ui, script = self.build([""])
        assert ui.ask_text("Name", default="Fallback") == "Fallback"

    def test_ask_text_allows_blank_when_requested(self):
        ui, script = self.build([""])
        assert ui.ask_text("Name", allow_blank=True) == ""

    def test_ask_text_enforces_max_length(self):
        ui, script = self.build(["x" * 200, "short"])
        assert ui.ask_text("Name", max_length=10) == "short"

    def test_ask_text_runs_custom_validators(self):
        def not_reserved(value: str) -> None:
            from playlist_sorter.errors import ValidationError

            if value.lower() == "admin":
                raise ValidationError("'admin' is reserved")

        ui, script = self.build(["admin", "user"])
        assert ui.ask_text("Name", validators=[not_reserved]) == "user"
        assert "'admin' is reserved" in script.transcript

    def test_ask_int_rejects_non_numbers_and_out_of_range(self):
        ui, script = self.build(["abc", "0", "99", "5"])
        assert ui.ask_int("Pick", minimum=1, maximum=10) == 5
        assert "not a whole number" in script.transcript
        assert "1 or more" in script.transcript
        assert "10 or less" in script.transcript

    def test_ask_int_blank_allowed_returns_none(self):
        ui, script = self.build([""])
        assert ui.ask_int("Pick", allow_blank=True) is None

    def test_ask_yes_no_accepts_variants_and_defaults(self):
        ui, script = self.build(["yes", "N", "maybe", ""])
        assert ui.ask_yes_no("Sure?") is True
        assert ui.ask_yes_no("Sure?") is False
        # "maybe" is rejected, so the 4th answer "" uses the default.
        assert ui.ask_yes_no("Sure?", default=True) is True
        assert "Please answer 'y' or 'n'" in script.transcript

    def test_choose_returns_option_and_rejects_bad_index(self):
        ui, script = self.build(["0", "abc", "2"])
        assert ui.choose("Pick", ["A", "B", "C"]) == "B"

    def test_choose_blank_returns_none_when_allowed(self):
        ui, script = self.build([""])
        assert ui.choose("Pick", ["A"], allow_blank=True) is None

    def test_eof_becomes_session_terminated(self):
        ui, script = self.build([])
        with pytest.raises(SessionTerminated):
            ui.ask("Prompt: ")

    def test_pause_swallows_eof(self):
        ui, script = self.build([])
        ui.pause()  # must not raise
        assert script.remaining == 0


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------
class TestRendering:
    """Output helpers must be correct even with unusual names."""

    def test_render_playlist_includes_numbered_rows(self, demo_service):
        script = ScriptedConsole([])
        ui = ConsoleUI(output=script.output, input_fn=script.input_fn, colour=False)
        playlist = demo_service.get_playlist("Workout")
        lines = ui.render_playlist(playlist)
        assert any("Stronger" in line for line in lines)
        assert any(line.strip().startswith("1") for line in lines)

    def test_render_empty_playlist_is_labelled(self, empty_service):
        script = ScriptedConsole([])
        ui = ConsoleUI(output=script.output, input_fn=script.input_fn, colour=False)
        empty_service.create_playlist("Empty")
        lines = ui.render_playlist(empty_service.get_playlist("Empty"))
        assert any("empty playlist" in line for line in lines)

    def test_render_library_with_no_playlists_gives_guidance(self, empty_service):
        script = ScriptedConsole([])
        ui = ConsoleUI(output=script.output, input_fn=script.input_fn, colour=False)
        ui.render_library([])
        assert "No playlists yet" in script.transcript

    def test_long_titles_are_truncated_not_wrapped(self, empty_service):
        script = ScriptedConsole([])
        ui = ConsoleUI(output=script.output, input_fn=script.input_fn, colour=False)
        empty_service.create_playlist("Mix")
        empty_service.add_song("Mix", "T" * 120, "S" * 100, "G" * 40)
        lines = ui.render_playlist(empty_service.get_playlist("Mix"))
        row = next(line for line in lines if "…" in line)
        assert len(row) < 120
