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
        [RIGHT_USER, RIGHT_PASSWORD, *answers, "0"],
        library=library,
        signed_in=False,
    )
    code = app.run()
    return app, console, code


# ---------------------------------------------------------------------------
# Login
# ---------------------------------------------------------------------------
def test_the_right_details_bring_up_the_menu():
    """Correct details sign in and the menu is shown."""
    app, console, code = run_menu([])
    assert code == 0
    assert "Welcome" in console.text()
    assert "Add a song to a playlist" in console.text()


def test_a_wrong_password_asks_again():
    """A wrong password asks again."""
    app, console = build([RIGHT_USER, "wrong", RIGHT_USER, RIGHT_PASSWORD], signed_in=False)
    assert app.run() == 0
    assert "Wrong password" in console.text()


def test_the_wrong_details_are_reported():
    """The wrong details are reported."""
    # The first attempt is wrong, so the screen reports it and asks again.
    app, console = build(["nobody", "nothing", RIGHT_USER, RIGHT_PASSWORD], signed_in=False)
    assert app.login_screen() is True
    assert "Wrong username" in console.text()


def test_three_wrong_attempts_lock_the_account():
    """Three wrong attempts lock the account."""
    answers = [RIGHT_USER, "wrong"] * 3
    app, console = build(answers, signed_in=False)
    assert app.login_screen() is False
    assert app.login.locked is True
    assert "locked for 5 minutes" in console.text()


def test_the_menu_lists_every_option():
    """The menu lists all thirteen options and the sign-out line."""
    app, console, _ = run_menu([])
    text = console.text()
    for word in ("Add a song", "Change song details", "Rename a playlist",
                 "Remove a playlist", "Remove a song", "duplicated songs",
                 "Sort playlists", "Sort songs", "Shuffle", "Export",
                 "Show all playlists", "Import", "Create an empty playlist"):
        assert word in text


def test_option_zero_signs_out():
    """Option zero signs out."""
    app, console, code = run_menu([])
    assert code == 0
    assert "Signed out" in console.text()


# ---------------------------------------------------------------------------
# Option 1: add a song
# ---------------------------------------------------------------------------
def test_option_1_adds_a_song_to_a_new_playlist():
    """Option 1 adds a song to a new playlist."""
    app, console, _ = run_menu(["1", "Road Trip", "Africa", "Toto", "Rock"])
    playlist = app.library.get("Road Trip")
    assert playlist.songs[0].name == "Africa"
    assert "Added 'Africa'" in console.text()


def test_option_1_asks_for_the_playlist_when_one_exists():
    """Option 1 asks for the playlist when one exists."""
    library = Library([Playlist("Road Trip")])
    app, console, _ = run_menu(["1", "1", "Africa", "Toto", "Rock"], library)
    assert app.library.get("Road Trip").songs[0].singer == "Toto"


def test_option_1_defaults_the_genre_to_unknown():
    """Option 1 defaults the genre to unknown."""
    app, _, _ = run_menu(["1", "Mix", "Africa", "Toto", ""])
    assert app.library.get("Mix").songs[0].genre == "Unknown"


# ---------------------------------------------------------------------------
# Option 2: change song details
# ---------------------------------------------------------------------------
def test_option_2_changes_the_name():
    """Option 2 changes the name."""
    library = Library([Playlist("Road Trip", [Song("Africa", "Toto", "Rock")])])
    app, _, _ = run_menu(["2", "1", "1", "Africa (Remaster)", "", ""], library)
    assert app.library.get("Road Trip").songs[0].name == "Africa (Remaster)"


def test_option_2_keeps_values_when_enter_is_pressed():
    """Pressing Enter keeps the song name, singer and genre unchanged."""
    library = Library([Playlist("Road Trip", [Song("Africa", "Toto", "Rock")])])
    app, _, _ = run_menu(["2", "1", "1", "", "Toto", ""], library)
    song = app.library.get("Road Trip").songs[0]
    assert song.name == "Africa"
    assert song.singer == "Toto"


def test_option_2_will_not_create_a_duplicate():
    """Option 2 will not create a duplicate."""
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
    """Option 3 renames the playlist."""
    library = Library([Playlist("Road Trip")])
    app, _, _ = run_menu(["3", "1", "Holiday"], library)
    assert app.library.names == ["Holiday"]


def test_option_3_rejects_a_name_that_is_already_used():
    """Option 3 rejects a name that is already used."""
    library = Library([Playlist("One"), Playlist("Two")])
    app, console, _ = run_menu(["3", "1", "Two"], library)
    assert "already exists" in console.text()
    assert app.library.names == ["One", "Two"]


# ---------------------------------------------------------------------------
# Option 4: remove a playlist
# ---------------------------------------------------------------------------
def test_option_4_removes_the_playlist_and_its_songs():
    """Option 4 removes the playlist and its songs."""
    library = Library([Playlist("Road Trip", [Song("Africa", "Toto", "Rock")])])
    app, console, _ = run_menu(["4", "1", "y"], library)
    assert len(app.library) == 0
    assert "Removed 'Road Trip'" in console.text()


def test_option_4_does_nothing_when_the_answer_is_no():
    """Option 4 does nothing when the answer is no."""
    library = Library([Playlist("Road Trip")])
    app, console, _ = run_menu(["4", "1", "n"], library)
    assert app.library.names == ["Road Trip"]
    assert "Nothing was removed" in console.text()


# ---------------------------------------------------------------------------
# Option 5: remove a song
# ---------------------------------------------------------------------------
def test_option_5_removes_one_song():
    """Option 5 removes one song."""
    library = Library([Playlist("Road Trip", [
        Song("Africa", "Toto", "Rock"),
        Song("Rosanna", "Toto", "Rock"),
    ])])
    app, _, _ = run_menu(["5", "1", "1"], library)
    assert [song.name for song in app.library.get("Road Trip")] == ["Rosanna"]


def test_option_5_can_find_the_song_by_name():
    """Option 5 can find the song by name."""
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
    """Option 6 reports the duplicate and its playlists."""
    app, console, _ = run_menu(["6"], sample_library)
    text = console.text()
    assert "Africa" in text
    assert "playlist 'Road Trip', song 2" in text
    assert "playlist 'Chill Vibes', song 1" in text
    assert "Road Trip, Chill Vibes" in text


def test_option_6_says_so_when_there_are_no_duplicates(library):
    """Option 6 says so when there are no duplicates."""
    library.create("Road Trip").add_song(Song("Africa", "Toto", "Rock"))
    app, console, _ = run_menu(["6"], library)
    assert "No song appears in more than one playlist" in console.text()


# ---------------------------------------------------------------------------
# Option 7: sort playlists
# ---------------------------------------------------------------------------
def test_option_7_sorts_the_playlists():
    """Option 7 sorts the playlists."""
    library = Library([Playlist("Zebra"), Playlist("Apple")])
    app, console, _ = run_menu(["7"], library)
    assert app.library.names == ["Apple", "Zebra"]
    assert "Sorted" in console.text()


def test_option_7_needs_a_playlist(library):
    """Option 7 needs a playlist."""
    app, console, _ = run_menu(["7"], library)
    assert "no playlists" in console.text().lower()


# ---------------------------------------------------------------------------
# Option 8: sort songs
# ---------------------------------------------------------------------------
def test_option_8_sorts_songs_in_every_playlist():
    """Option 8 with "All playlists" sorts the songs in each playlist."""
    library = Library([Playlist("Mix", [
        Song("Zebra", "A", "Pop"), Song("Africa", "B", "Pop"),
    ])])
    app, _, _ = run_menu(["8", "1"], library)
    assert [song.name for song in app.library.get("Mix")] == ["Africa", "Zebra"]


def test_option_8_can_sort_a_single_playlist():
    """Option 8 can sort a single playlist."""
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
    """Shuffling never loses or repeats a song."""
    library = Library([Playlist("Mix", [
        Song("A", "X", "Pop"), Song("B", "X", "Pop"), Song("C", "X", "Pop"),
    ])])
    app, console, _ = run_menu(["9", "1"], library)
    assert sorted(song.name for song in app.library.get("Mix")) == ["A", "B", "C"]
    assert "Shuffled" in console.text()


def test_option_9_needs_two_songs():
    """Option 9 needs two songs."""
    library = Library([Playlist("Mix", [Song("A", "X", "Pop")])])
    app, console, _ = run_menu(["9", "2", "1"], library)
    assert "at least two songs" in console.text()


# ---------------------------------------------------------------------------
# Option 10: export
# ---------------------------------------------------------------------------
def test_option_10_exports_a_text_file(tmp_path, monkeypatch):
    """Option 10 exports a text file."""
    monkeypatch.chdir(tmp_path)
    library = Library([Playlist("Road Trip", [Song("Africa", "Toto", "Rock")])])
    app, console, _ = run_menu(["10", "1", "1", "out.txt"], library)

    written = tmp_path / "out.txt"
    assert written.exists()
    assert "Road Trip: Africa" in written.read_text(encoding="utf-8")


def test_option_10_can_export_one_playlist(tmp_path, monkeypatch):
    """Option 10 can export one playlist."""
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
    """Option 10 will not export an empty library."""
    app, console, _ = run_menu(["10"], library)
    assert "no playlists to export" in console.text().lower()


# ---------------------------------------------------------------------------
# Option 11: show everything
# ---------------------------------------------------------------------------
def test_option_11_shows_the_songs(sample_library):
    """Option 11 shows the songs."""
    app, console, _ = run_menu(["11"], sample_library)
    text = console.text()
    assert "Bohemian Rhapsody" in text
    assert "Sunset" in text


# ---------------------------------------------------------------------------
# Option 12: import
# ---------------------------------------------------------------------------
def test_option_12_imports_a_text_file(tmp_path):
    """Option 12 imports a text file."""
    path = tmp_path / "list.txt"
    path.write_text(
        "Playlist: Road Trip\nAfrica | Toto | Rock\nSunset | The Midnight | Synthwave\n",
        encoding="utf-8",
    )
    app, console, _ = run_menu(["12", str(path)])
    assert app.library.get("Road Trip").songs[0].name == "Africa"
    assert "2 songs added" in console.text()


def test_option_12_merges_into_an_existing_playlist(tmp_path):
    """Option 12 merges into an existing playlist."""
    library = Library([Playlist("Road Trip", [Song("Africa", "Toto", "Rock")])])
    path = tmp_path / "list.txt"
    path.write_text(
        "Playlist: Road Trip\nAfrica | Toto | Rock\nSunset | The Midnight | Synthwave\n",
        encoding="utf-8",
    )

    app, console, _ = run_menu(["12", str(path)], library)
    assert [song.name for song in app.library.get("Road Trip")] == ["Africa", "Sunset"]
    assert "1 song added, 1 duplicate skipped" in console.text()


def test_option_12_reports_a_missing_file(tmp_path):
    """Option 12 reports a missing file."""
    app, console, _ = run_menu(["12", str(tmp_path / "nope.txt")])
    assert "does not exist" in console.text()


# ---------------------------------------------------------------------------
# Option 13: create a playlist
# ---------------------------------------------------------------------------
def test_option_13_creates_an_empty_playlist():
    """Option 13 creates an empty playlist."""
    app, console, _ = run_menu(["13", "Chill Vibes"])
    assert app.library.names == ["Chill Vibes"]
    assert "Created playlist" in console.text()


# ---------------------------------------------------------------------------
# Choosing playlists and songs
# ---------------------------------------------------------------------------
def test_a_playlist_can_be_chosen_by_name():
    """A playlist can be chosen by name."""
    app, _ = build(["Road Trip"], library=Library([Playlist("Road Trip"), Playlist("Chill")]))
    assert app.choose_playlist().name == "Road Trip"


def test_a_playlist_can_be_chosen_by_number():
    """A playlist can be chosen by number."""
    app, _ = build(["2"], library=Library([Playlist("Road Trip"), Playlist("Chill")]))
    assert app.choose_playlist().name == "Chill"


def test_choosing_a_missing_playlist_asks_again():
    """Choosing a missing playlist asks again."""
    app, console = build(["Nowhere", "Road Trip"], library=Library([Playlist("Road Trip")]))
    assert app.choose_playlist().name == "Road Trip"
    assert "There is no playlist called 'Nowhere'" in console.text()


def test_choosing_a_song_from_an_empty_playlist_is_an_error():
    """Choosing a song from an empty playlist is an error."""
    app, _, _ = run_menu(["13", "Empty"])
    with pytest.raises(ValidationError):
        app.choose_song(app.library.get("Empty"))


def test_an_unknown_option_is_reported():
    """An unknown option is reported."""
    app, console, _ = run_menu(["99"])
    assert "choose a number from the menu" in console.text()


# ---------------------------------------------------------------------------
# The paths that are easy to miss: locking out, saving, empty libraries
# ---------------------------------------------------------------------------
def test_a_locked_account_ends_the_program_with_code_1():
    """A locked account ends the program with code 1."""
    app, console = build(
        ["user123", "wrong", "user123", "wrong", "user123", "wrong"], signed_in=False
    )
    assert app.run() == 1
    assert "locked" in console.text().lower()


def test_saving_does_nothing_when_there_is_no_data_file():
    """Saving does nothing when there is no data file."""
    app, _ = build([], signed_in=False)
    app.save()  # no storage was given, so this must simply do nothing
    assert app.storage is None


def test_saving_writes_the_library(tmp_path):
    """Saving writes the library."""
    from playlist_sorter.storage import JsonStorage

    storage = JsonStorage(tmp_path / "library.json")
    console = FakeConsole([])
    ui = Console(output=console.output, input_fn=console.input, colour=False)
    app = MusicPlaylistApp(
        library=Library([Playlist("Road Trip", [Song("Africa", "Toto", "Rock")])]),
        storage=storage,
        login=Login(),
        ui=ui,
    )
    app.login.signed_in = True
    app.save()
    assert storage.load().names == ["Road Trip"]


def test_choosing_a_playlist_when_there_are_none_is_an_error(library):
    """Choosing a playlist when there are none is an error."""
    app, _ = build([], library=library)
    with pytest.raises(ValidationError):
        app.choose_playlist()


def test_a_playlist_number_that_is_too_big_asks_again():
    """A playlist number beyond the list is refused and asked again."""
    app, console = build(["9", "1"], library=Library([Playlist("Road Trip")]))
    assert app.choose_playlist().name == "Road Trip"
    assert "Please type a number from 1 to 1" in console.text()


def test_option_8_needs_at_least_one_song(library):
    """Option 8 needs at least one song."""
    app, console, _ = run_menu(["8"], library=library)
    assert "no songs to sort" in console.text()


def test_option_9_needs_at_least_one_song(library):
    """Option 9 needs at least one song."""
    app, console, _ = run_menu(["9"], library=library)
    assert "no songs to shuffle" in console.text()


def test_option_8_reports_a_playlist_with_no_songs():
    """Option 8 reports a playlist with no songs."""
    library = Library([Playlist("Empty"), Playlist("Mix", [Song("Africa", "Toto")])])
    app, console, _ = run_menu(["8", "2", "Empty"], library=library)
    assert "has no songs to sort" in console.text()


def test_option_9_reports_a_playlist_with_one_song():
    """Option 9 reports a playlist with one song."""
    library = Library([Playlist("Mix", [Song("Africa", "Toto")])])
    app, console, _ = run_menu(["9", "2", "Mix"], library=library)
    assert "needs at least two songs to shuffle" in console.text()


def test_option_10_can_export_one_playlist_as_csv(tmp_path, monkeypatch):
    """Option 10 can export one playlist as csv."""
    monkeypatch.chdir(tmp_path)
    library = Library([Playlist("Road Trip", [Song("Africa", "Toto", "Rock")])])
    # 2 = one playlist, then CSV is the second file format.
    app, console, _ = run_menu(
        ["10", "2", "Road Trip", "2", "out.csv"], library=library
    )
    assert (tmp_path / "out.csv").exists()
    assert "Exported to" in console.text()


def test_option_10_can_export_as_json(tmp_path, monkeypatch):
    """Option 10 can export as json."""
    monkeypatch.chdir(tmp_path)
    library = Library([Playlist("Road Trip", [Song("Africa", "Toto", "Rock")])])
    app, console, _ = run_menu(["10", "1", "3", "out.json"], library=library)
    assert "Exported to" in console.text()
    assert '"playlists"' in (tmp_path / "out.json").read_text(encoding="utf-8")


def test_option_10_writes_the_default_path(tmp_path, monkeypatch):
    """Option 10 writes the default path."""
    monkeypatch.chdir(tmp_path)
    library = Library([Playlist("Road Trip", [Song("Africa", "Toto", "Rock")])])
    app, _, _ = run_menu(["10", "1", "1", ""], library=library)
    assert (tmp_path / "exports" / "playlists.txt").exists()


def test_option_9_can_shuffle_a_single_playlist():
    """Option 9 can shuffle a single playlist."""
    library = Library([Playlist("Mix", [Song("Africa", "Toto"), Song("Sunset", "The Midnight")])])
    app, console, _ = run_menu(["9", "2", "Mix"], library=library)
    assert "Shuffled 2 songs in 'Mix'" in console.text()
    assert len(app.library.get("Mix")) == 2


def test_signing_out_while_an_option_asks_for_input_ends_the_session(monkeypatch):
    """Signing out while an option asks for input ends the session."""
    app, _ = build([], signed_in=True)
    from playlist_sorter.errors import SessionTerminated

    def stop():
        raise SessionTerminated("Stopped by the user (Ctrl-C).")

    monkeypatch.setattr(app, "create_playlist", stop)
    app.ui._input = lambda prompt="": "13"
    with pytest.raises(SessionTerminated):
        app.menu_loop()


def test_option_8_sorts_all_playlists_even_when_one_is_empty():
    """Option 8 sorts all playlists even when one is empty."""
    library = Library([Playlist("Empty"), Playlist("Mix", [Song("Zed", "A")])])
    app, console, _ = run_menu(["8", "1"], library=library)
    assert "Sorted the songs in 1 playlist" in console.text()


def test_option_9_shuffles_all_playlists_even_when_one_has_one_song():
    """Option 9 shuffles all playlists even when one has one song."""
    library = Library([
        Playlist("Solo", [Song("Only", "A")]),
        Playlist("Pair", [Song("B", "X"), Song("A", "Y")]),
    ])
    app, console, _ = run_menu(["9", "1"], library=library)
    assert "Shuffled the songs in 1 playlist" in console.text()


def test_read_password_uses_the_masked_prompt(monkeypatch):
    """The password is read through ask_password, which shows * for each key."""
    app, _ = build([], signed_in=True)
    asked = {}

    def fake_ask_password(prompt="  Password: "):
        asked["prompt"] = prompt
        return RIGHT_PASSWORD

    monkeypatch.setattr(app.ui, "ask_password", fake_ask_password)
    assert app.read_password() == RIGHT_PASSWORD
    assert "Password" in asked["prompt"]


def test_the_lock_timer_is_shown_after_three_failures():
    """After three failures the timer is printed and the login is refused."""
    app, console = build(
        [RIGHT_USER, "wrong"] * 3 + [RIGHT_USER, RIGHT_PASSWORD],
        signed_in=False,
    )
    assert app.run() == 1
    text = console.text()
    assert "locked" in text.lower()
    assert "Account locked. Try again in" in text


# ---------------------------------------------------------------------------
# Starting from the command line
# ---------------------------------------------------------------------------
def test_main_reads_the_data_file_it_is_given(tmp_path):
    """--data makes the program load and save that file."""
    from playlist_sorter.app import main

    data_file = tmp_path / "library.json"
    # Sign in, create a playlist, press Enter at the pause, then sign out.
    answers = iter([RIGHT_USER, RIGHT_PASSWORD, "13", "Chill", "", "0"])

    import builtins

    original_input = builtins.input
    builtins.input = lambda prompt="": next(answers)
    try:
        assert main(["--data", str(data_file), "--no-colour"]) == 0
    finally:
        builtins.input = original_input

    assert data_file.exists()


def test_main_reports_a_broken_data_file_and_returns_2(tmp_path):
    """main() prints the FileError and returns exit code 2."""
    from playlist_sorter.app import main

    data_file = tmp_path / "library.json"
    data_file.write_text("{ not json", encoding="utf-8")
    assert main(["--data", str(data_file), "--no-colour"]) == 2


def test_main_rejects_an_unknown_argument(tmp_path):
    """An argument that is not in the option list stops the program with an error."""
    from playlist_sorter.app import main

    with pytest.raises(SystemExit):
        main(["--nonsense"])


def test_option_6_lists_a_playlist_once_even_when_it_has_two_duplicates(library):
    """Option 6 lists a playlist once even when it has two duplicates."""
    # "Africa" is in all three playlists, so each playlist is named in the
    # report but only listed once at the end.
    for name in ("Road Trip", "Chill Vibes", "Workout"):
        library.create(name).add_song(Song("Africa", "Toto", "Rock"))
    library.get("Road Trip").add_song(Song("Rosanna", "Toto", "Rock"))
    library.get("Chill Vibes").add_song(Song("Rosanna", "Toto", "Rock"))

    app, console, _ = run_menu(["6"], library)
    text = console.text()
    assert "Playlists containing a repeated song: Road Trip, Chill Vibes, Workout" in text
    assert text.count("playlist 'Road Trip'") == 2
