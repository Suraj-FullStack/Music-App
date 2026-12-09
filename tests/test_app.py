"""Tests that drive the whole program: login screen, menu and every option.

A ``FakeConsole`` stands in for the keyboard.  It hands out the answers in
order and records everything that was printed, so a complete menu session can
be checked without a person typing anything.
"""

import pytest

from playlist_sorter.app import MusicPlaylistApp
from playlist_sorter.auth import Login
from playlist_sorter.errors import ValidationError
from playlist_sorter.models import Library, Playlist, Song
from playlist_sorter.ui import Console

RIGHT_USER = "user123"
RIGHT_PASSWORD = "Givemetheykey123"


class FakeConsole:
    """A console that reads from a fixed list of answers and records the output."""

    def __init__(self, answers):
        self.answers = list(answers)
        self.printed = []

    def input(self, prompt=""):
        self.printed.append(prompt)
        if not self.answers:
            raise EOFError
        return self.answers.pop(0)

    def output(self, text=""):
        self.printed.append(text)

    def text(self):
        return "\n".join(self.printed)


def build(answers, library=None, signed_in=True):
    """Build an app wired to the fake console and return (app, console)."""
    console = FakeConsole(answers)
    ui = Console(output=console.output, input_fn=console.input, colour=False)
    app = MusicPlaylistApp(
        library=library or Library(),
        login=Login(),
        ui=ui,
    )
    if signed_in:
        app.login.signed_in = True
    return app, console


def run_menu(answers, library=None):
    """Sign in with the right details, run the menu answers, then sign out."""
    app, console = build(
        [RIGHT_USER, RIGHT_PASSWORD] + list(answers) + ["0"],
        library=library,
        signed_in=False,
    )
    code = app.run()
    return app, console, code


# ---------------------------------------------------------------------------
# Login
# ---------------------------------------------------------------------------
def test_the_right_details_bring_up_the_menu():
    app, console, code = run_menu([])
    assert code == 0
    assert "Welcome" in console.text()
    assert "Add a song to a playlist" in console.text()


def test_a_wrong_password_asks_again():
    app, console = build([RIGHT_USER, "wrong", RIGHT_USER, RIGHT_PASSWORD], signed_in=False)
    assert app.run() == 0
    assert "Wrong password" in console.text()


def test_the_wrong_details_are_reported():
    # The first attempt is wrong, so the screen reports it and asks again.
    app, console = build(["nobody", "nothing", RIGHT_USER, RIGHT_PASSWORD], signed_in=False)
    assert app.login_screen() is True
    assert "Wrong username" in console.text()


def test_three_wrong_attempts_lock_the_account():
    answers = [RIGHT_USER, "wrong"] * 3
    app, console = build(answers, signed_in=False)
    assert app.login_screen() is False
    assert app.login.locked is True
    assert "locked for 5 minutes" in console.text()


def test_the_menu_lists_every_option():
    app, console, _ = run_menu([])
    text = console.text()
    for word in ("Add a song", "Change song details", "Rename a playlist",
                 "Remove a playlist", "Remove a song", "duplicated songs",
                 "Sort playlists", "Sort songs", "Shuffle", "Export",
                 "Show all playlists", "Import", "Create an empty playlist"):
        assert word in text


def test_option_zero_signs_out():
    app, console, code = run_menu([])
    assert code == 0
    assert "Signed out" in console.text()


# ---------------------------------------------------------------------------
# Option 1: add a song
# ---------------------------------------------------------------------------
def test_option_1_adds_a_song_to_a_new_playlist():
    app, console, _ = run_menu(["1", "Road Trip", "Africa", "Toto", "Rock"])
    playlist = app.library.get("Road Trip")
    assert playlist.songs[0].name == "Africa"
    assert "Added 'Africa'" in console.text()


def test_option_1_asks_for_the_playlist_when_one_exists():
    library = Library([Playlist("Road Trip")])
    app, console, _ = run_menu(["1", "1", "Africa", "Toto", "Rock"], library)
    assert app.library.get("Road Trip").songs[0].singer == "Toto"


def test_option_1_defaults_the_genre_to_unknown():
    app, _, _ = run_menu(["1", "Mix", "Africa", "Toto", ""])
    assert app.library.get("Mix").songs[0].genre == "Unknown"


# ---------------------------------------------------------------------------
# Option 2: change song details
# ---------------------------------------------------------------------------
def test_option_2_changes_the_name():
    library = Library([Playlist("Road Trip", [Song("Africa", "Toto", "Rock")])])
    app, _, _ = run_menu(["2", "1", "1", "Africa (Remaster)", "", ""], library)
    assert app.library.get("Road Trip").songs[0].name == "Africa (Remaster)"


def test_option_2_keeps_values_when_enter_is_pressed():
    library = Library([Playlist("Road Trip", [Song("Africa", "Toto", "Rock")])])
    app, _, _ = run_menu(["2", "1", "1", "", "Toto", ""], library)
    song = app.library.get("Road Trip").songs[0]
    assert song.name == "Africa"
    assert song.singer == "Toto"


def test_option_2_will_not_create_a_duplicate():
    library = Library([Playlist("Road Trip", [
        Song("Africa", "Toto", "Rock"),
        Song("Rosanna", "Toto", "Rock"),
    ])])
    app, console, _ = run_menu(["2", "1", "1", "Rosanna", "", ""], library)
    assert "already in this playlist" in console.text()


# ---------------------------------------------------------------------------
# Option 3: rename a playlist
# ---------------------------------------------------------------------------
def test_option_3_renames_the_playlist():
    library = Library([Playlist("Road Trip")])
    app, _, _ = run_menu(["3", "1", "Holiday"], library)
    assert app.library.names == ["Holiday"]


def test_option_3_rejects_a_name_that_is_already_used():
    library = Library([Playlist("One"), Playlist("Two")])
    app, console, _ = run_menu(["3", "1", "Two"], library)
    assert "already exists" in console.text()
    assert app.library.names == ["One", "Two"]


# ---------------------------------------------------------------------------
# Option 4: remove a playlist
# ---------------------------------------------------------------------------
def test_option_4_removes_the_playlist_and_its_songs():
    library = Library([Playlist("Road Trip", [Song("Africa", "Toto", "Rock")])])
    app, console, _ = run_menu(["4", "1", "y"], library)
    assert len(app.library) == 0
    assert "Removed 'Road Trip'" in console.text()


def test_option_4_does_nothing_when_the_answer_is_no():
    library = Library([Playlist("Road Trip")])
    app, console, _ = run_menu(["4", "1", "n"], library)
    assert app.library.names == ["Road Trip"]
    assert "Nothing was removed" in console.text()


# ---------------------------------------------------------------------------
# Option 5: remove a song
# ---------------------------------------------------------------------------
def test_option_5_removes_one_song():
    library = Library([Playlist("Road Trip", [
        Song("Africa", "Toto", "Rock"),
        Song("Rosanna", "Toto", "Rock"),
    ])])
    app, _, _ = run_menu(["5", "1", "1"], library)
    assert [song.name for song in app.library.get("Road Trip")] == ["Rosanna"]


def test_option_5_can_find_the_song_by_name():
    library = Library([Playlist("Road Trip", [
        Song("Africa", "Toto", "Rock"),
        Song("Rosanna", "Toto", "Rock"),
    ])])
    app, _, _ = run_menu(["5", "1", "Africa"], library)
    assert [song.name for song in app.library.get("Road Trip")] == ["Rosanna"]


# ---------------------------------------------------------------------------
# Option 6: duplicated songs
# ---------------------------------------------------------------------------
def test_option_6_reports_the_duplicate_and_its_playlists(sample_library):
    app, console, _ = run_menu(["6"], sample_library)
    text = console.text()
    assert "Africa" in text
    assert "playlist 'Road Trip', song 2" in text
    assert "playlist 'Chill Vibes', song 1" in text
    assert "Road Trip, Chill Vibes" in text


def test_option_6_says_so_when_there_are_no_duplicates(library):
    library.create("Road Trip").add_song(Song("Africa", "Toto", "Rock"))
    app, console, _ = run_menu(["6"], library)
    assert "No song appears in more than one playlist" in console.text()


# ---------------------------------------------------------------------------
# Option 7: sort playlists
# ---------------------------------------------------------------------------
def test_option_7_sorts_the_playlists():
    library = Library([Playlist("Zebra"), Playlist("Apple")])
    app, console, _ = run_menu(["7"], library)
    assert app.library.names == ["Apple", "Zebra"]
    assert "Sorted" in console.text()


def test_option_7_needs_a_playlist(library):
    app, console, _ = run_menu(["7"], library)
    assert "no playlists" in console.text().lower()


# ---------------------------------------------------------------------------
# Option 8: sort songs
# ---------------------------------------------------------------------------
def test_option_8_sorts_songs_in_every_playlist():
    library = Library([Playlist("Mix", [
        Song("Zebra", "A", "Pop"), Song("Africa", "B", "Pop"),
    ])])
    app, _, _ = run_menu(["8", "1"], library)
    assert [song.name for song in app.library.get("Mix")] == ["Africa", "Zebra"]


def test_option_8_can_sort_a_single_playlist():
    library = Library([
        Playlist("One", [Song("Zebra", "A", "Pop"), Song("Africa", "B", "Pop")]),
        Playlist("Two", [Song("Yellow", "C", "Pop"), Song("Blue", "D", "Pop")]),
    ])
    app, _, _ = run_menu(["8", "2", "1"], library)
    assert [song.name for song in app.library.get("One")] == ["Africa", "Zebra"]
    assert [song.name for song in app.library.get("Two")] == ["Yellow", "Blue"]


# ---------------------------------------------------------------------------
# Option 9: shuffle
# ---------------------------------------------------------------------------
def test_option_9_keeps_every_song():
    library = Library([Playlist("Mix", [
        Song("A", "X", "Pop"), Song("B", "X", "Pop"), Song("C", "X", "Pop"),
    ])])
    app, console, _ = run_menu(["9", "1"], library)
    assert sorted(song.name for song in app.library.get("Mix")) == ["A", "B", "C"]
    assert "Shuffled" in console.text()


def test_option_9_needs_two_songs():
    library = Library([Playlist("Mix", [Song("A", "X", "Pop")])])
    app, console, _ = run_menu(["9", "2", "1"], library)
    assert "at least two songs" in console.text()


# ---------------------------------------------------------------------------
# Option 10: export
# ---------------------------------------------------------------------------
def test_option_10_exports_a_text_file(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    library = Library([Playlist("Road Trip", [Song("Africa", "Toto", "Rock")])])
    app, console, _ = run_menu(["10", "1", "1", "out.txt"], library)

    written = tmp_path / "out.txt"
    assert written.exists()
    assert "Road Trip: Africa" in written.read_text(encoding="utf-8")


def test_option_10_can_export_one_playlist(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    library = Library([
        Playlist("One", [Song("Africa", "Toto", "Rock")]),
        Playlist("Two", [Song("Sunset", "The Midnight", "Synthwave")]),
    ])
    run_menu(["10", "2", "1", "1", "out.txt"], library)
    text = (tmp_path / "out.txt").read_text(encoding="utf-8")
    assert "One" in text
    assert "Sunset" not in text


def test_option_10_will_not_export_an_empty_library(library):
    app, console, _ = run_menu(["10"], library)
    assert "no playlists to export" in console.text().lower()


# ---------------------------------------------------------------------------
# Option 11: show everything
# ---------------------------------------------------------------------------
def test_option_11_shows_the_songs(sample_library):
    app, console, _ = run_menu(["11"], sample_library)
    text = console.text()
    assert "Bohemian Rhapsody" in text
    assert "Sunset" in text


# ---------------------------------------------------------------------------
# Option 12: import
# ---------------------------------------------------------------------------
def test_option_12_imports_a_text_file(tmp_path):
    path = tmp_path / "list.txt"
    path.write_text(
        "Playlist: Road Trip\nAfrica | Toto | Rock\nSunset | The Midnight | Synthwave\n",
        encoding="utf-8",
    )
    app, console, _ = run_menu(["12", str(path)])
    assert app.library.get("Road Trip").songs[0].name == "Africa"
    assert "2 songs added" in console.text()


def test_option_12_merges_into_an_existing_playlist(tmp_path):
    library = Library([Playlist("Road Trip", [Song("Africa", "Toto", "Rock")])])
    path = tmp_path / "list.txt"
    path.write_text("Playlist: Road Trip\nAfrica | Toto | Rock\nSunset | The Midnight | Synthwave\n",
                    encoding="utf-8")

    app, console, _ = run_menu(["12", str(path)], library)
    assert [song.name for song in app.library.get("Road Trip")] == ["Africa", "Sunset"]
    assert "1 song added, 1 duplicate skipped" in console.text()


def test_option_12_reports_a_missing_file(tmp_path):
    app, console, _ = run_menu(["12", str(tmp_path / "nope.txt")])
    assert "does not exist" in console.text()


# ---------------------------------------------------------------------------
# Option 13: create a playlist
# ---------------------------------------------------------------------------
def test_option_13_creates_an_empty_playlist():
    app, console, _ = run_menu(["13", "Chill Vibes"])
    assert app.library.names == ["Chill Vibes"]
    assert "Created playlist" in console.text()


# ---------------------------------------------------------------------------
# Choosing playlists and songs
# ---------------------------------------------------------------------------
def test_a_playlist_can_be_chosen_by_name():
    app, _ = build(["Road Trip"], library=Library([Playlist("Road Trip"), Playlist("Chill")]))
    assert app.choose_playlist().name == "Road Trip"


def test_a_playlist_can_be_chosen_by_number():
    app, _ = build(["2"], library=Library([Playlist("Road Trip"), Playlist("Chill")]))
    assert app.choose_playlist().name == "Chill"


def test_choosing_a_missing_playlist_asks_again():
    app, console = build(["Nowhere", "Road Trip"], library=Library([Playlist("Road Trip")]))
    assert app.choose_playlist().name == "Road Trip"
    assert "There is no playlist called 'Nowhere'" in console.text()


def test_choosing_a_song_from_an_empty_playlist_is_an_error():
    app, _, _ = run_menu(["13", "Empty"])
    with pytest.raises(ValidationError):
        app.choose_song(app.library.get("Empty"))


def test_an_unknown_option_is_reported():
    app, console, _ = run_menu(["99"])
    assert "choose a number from the menu" in console.text()
