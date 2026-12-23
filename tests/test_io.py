"""Tests for importing playlists from a file and exporting them again."""

import json

import pytest

from playlist_sorter.errors import FileError
from playlist_sorter.fileio import (
    export_library,
    read_csv,
    read_json,
    read_playlist_file,
    read_text,
    render_csv,
    render_json,
    render_text,
)
from playlist_sorter.models import Playlist, Song

# ---------------------------------------------------------------------------
# Importing the text format
# ---------------------------------------------------------------------------
TEXT_FILE = """\
# A comment line is ignored
Playlist: Road Trip
Bohemian Rhapsody | Queen | Rock
Hotel California | Eagles | Rock

Playlist: Chill Vibes
Sunset | The Midnight | Synthwave
"""


def test_text_import_reads_each_playlist():
    """A text file gives back one playlist per named line."""
    playlists = read_text(TEXT_FILE)
    assert [playlist.name for playlist in playlists] == ["Road Trip", "Chill Vibes"]


def test_text_import_reads_the_songs():
    """Text import reads the songs."""
    playlists = read_text(TEXT_FILE)
    assert len(playlists[0]) == 2
    assert playlists[0].songs[0].singer == "Queen"


def test_text_import_defaults_a_missing_genre():
    """Text import defaults a missing genre."""
    playlists = read_text("Playlist: Mix\nAfrica | Toto")
    assert playlists[0].songs[0].genre == "Unknown"


def test_text_import_accepts_a_tab_separator():
    """Text import accepts a tab separator."""
    playlists = read_text("Playlist: Mix\nAfrica\tToto\tRock")
    assert playlists[0].songs[0].name == "Africa"


def test_text_import_accepts_a_comma_separator():
    """Text import accepts a comma separator."""
    playlists = read_text("Playlist: Mix\nAfrica, Toto, Rock")
    assert playlists[0].songs[0].singer == "Toto"


def test_text_import_skips_a_duplicate_line():
    """Text import skips a duplicate line."""
    text = "Playlist: Mix\nAfrica | Toto | Rock\nAfrica | Toto | Rock\n"
    playlists = read_text(text)
    assert len(playlists[0]) == 1


def test_text_import_skips_a_broken_line():
    """Text import skips a broken line."""
    text = "Playlist: Mix\nJustAName\nAfrica | Toto | Rock\n"
    playlists = read_text(text)
    assert len(playlists[0]) == 1


def test_songs_before_a_header_use_the_file_name():
    """Songs before a header use the file name."""
    playlists = read_text("Africa | Toto | Rock", "My List")
    assert playlists[0].name == "My List"


def test_text_import_rejects_a_file_with_no_songs():
    """Text import rejects a file with no songs."""
    with pytest.raises(FileError):
        read_text("# only comments\n\n")


# ---------------------------------------------------------------------------
# Importing CSV and JSON
# ---------------------------------------------------------------------------
CSV_FILE = """\
playlist,song,singer,genre
Road Trip,Bohemian Rhapsody,Queen,Rock
Road Trip,Hotel California,Eagles,Rock
Chill,Sunset,The Midnight,Synthwave
"""


def test_csv_import_reads_each_playlist():
    """A CSV file gives back one playlist per name in the list."""
    playlists = read_csv(CSV_FILE)
    assert [playlist.name for playlist in playlists] == ["Road Trip", "Chill"]


def test_csv_import_reads_the_songs():
    """Csv import reads the songs."""
    playlists = read_csv(CSV_FILE)
    assert len(playlists[0]) == 2


def test_csv_import_needs_a_header_row():
    """Csv import needs a header row."""
    with pytest.raises(FileError):
        read_csv("something,else\n1,2\n")


def test_json_import_reads_the_playlists():
    """A JSON file written by the program can be imported again."""
    text = json.dumps({
        "playlists": [
            {"name": "Road Trip", "songs": [{"name": "Africa", "singer": "Toto", "genre": "Rock"}]}
        ]
    })
    playlists = read_json(text)
    assert playlists[0].name == "Road Trip"
    assert playlists[0].songs[0].name == "Africa"


def test_json_import_rejects_broken_json():
    """Json import rejects broken json."""
    with pytest.raises(FileError):
        read_json("{ not json")


# ---------------------------------------------------------------------------
# Reading a file from disk
# ---------------------------------------------------------------------------
def test_reading_a_missing_file_is_reported(tmp_path):
    """Reading a missing file is reported."""
    with pytest.raises(FileError):
        read_playlist_file(tmp_path / "nope.txt")


def test_reading_a_folder_is_reported(tmp_path):
    """Reading a folder is reported."""
    with pytest.raises(FileError):
        read_playlist_file(tmp_path)


def test_the_extension_picks_the_reader(tmp_path):
    """read_playlist_file chooses the reader from the file extension."""
    path = tmp_path / "road_trip.txt"
    path.write_text(TEXT_FILE, encoding="utf-8")
    assert len(read_playlist_file(path)) == 2


def test_a_csv_file_is_read_as_csv(tmp_path):
    """A csv file is read as csv."""
    path = tmp_path / "list.csv"
    path.write_text(CSV_FILE, encoding="utf-8")
    assert [playlist.name for playlist in read_playlist_file(path)] == ["Road Trip", "Chill"]


# ---------------------------------------------------------------------------
# Exporting
# ---------------------------------------------------------------------------
@pytest.fixture
def playlists():
    return [
        Playlist(
            "Road Trip",
            [Song("Africa", "Toto", "Rock"), Song("Fast Car", "Tracy Chapman", "Folk")],
        ),
        Playlist("Chill Vibes", [Song("Sunset", "The Midnight", "Synthwave")]),
    ]


def test_export_has_a_heading_and_the_totals(playlists):
    """The export report starts with a heading and playlist/song totals."""
    text = render_text(playlists)
    assert "MUSIC PLAYLIST SORTER" in text
    assert "Playlists : 2" in text
    assert "Songs     : 3" in text


def test_export_lists_every_playlist(playlists):
    """The export report has a section for each playlist."""
    text = render_text(playlists)
    assert "Road Trip" in text
    assert "Chill Vibes" in text


def test_export_lists_every_song(playlists):
    """The export report has a table row for each song."""
    text = render_text(playlists)
    for title in ("Africa", "Fast Car", "Sunset"):
        assert title in text


def test_export_ends_with_one_line_per_playlist(playlists):
    """The summary at the end is one line per playlist: name then its songs."""
    lines = render_text(playlists).splitlines()
    summary = [line for line in lines if line.startswith(("Road Trip:", "Chill Vibes:"))]
    assert summary == [
        "Road Trip: Africa, Fast Car",
        "Chill Vibes: Sunset",
    ]


def test_export_mentions_an_empty_playlist():
    """Export mentions an empty playlist."""
    text = render_text([Playlist("Empty")])
    assert "Empty: (no songs)" in text


def test_csv_export_has_a_header_row(playlists):
    """Csv export has a header row."""
    rows = render_csv(playlists).splitlines()
    assert rows[0] == "playlist,position,song,singer,genre"
    assert len(rows) == 4


def test_json_export_can_be_read_back_in(playlists):
    """Json export can be read back in."""
    text = render_json(playlists)
    assert [playlist.name for playlist in read_json(text)] == ["Road Trip", "Chill Vibes"]


def test_export_writes_the_file(tmp_path, playlists):
    """Export creates the file at the path it is given."""
    path = tmp_path / "out" / "playlists.txt"
    written = export_library(playlists, path, "text")
    assert written == path
    assert "Road Trip" in path.read_text(encoding="utf-8")


def test_export_can_guess_the_format_from_the_extension(tmp_path, playlists):
    """Export can guess the format from the extension."""
    path = tmp_path / "playlists.csv"
    export_library(playlists, path, "auto")
    assert path.read_text(encoding="utf-8").startswith("playlist,position")


def test_export_rejects_an_unknown_format(tmp_path, playlists):
    """Export rejects an unknown format."""
    with pytest.raises(FileError):
        export_library(playlists, tmp_path / "out.xyz", "spreadsheet")


def test_export_reports_an_unwritable_path(playlists):
    """Export reports an unwritable path."""
    with pytest.raises(FileError):
        export_library(playlists, "/proc/not-allowed/out.txt", "text")


# ---------------------------------------------------------------------------
# Bad files: unreadable text, empty files, odd JSON
# ---------------------------------------------------------------------------
def test_a_file_that_is_not_text_is_reported(tmp_path):
    """A file that is not text is reported."""
    path = tmp_path / "picture.txt"
    path.write_bytes(b"\xff\xfe\x00\x00binary")
    with pytest.raises(FileError):
        read_playlist_file(path)


def test_a_json_file_is_read_as_json(tmp_path):
    """A json file is read as json."""
    path = tmp_path / "list.json"
    path.write_text(json.dumps({"playlists": [{"name": "Mix", "songs": []}]}), encoding="utf-8")
    assert [playlist.name for playlist in read_playlist_file(path)] == ["Mix"]


def test_an_empty_csv_is_reported():
    """An empty csv is reported."""
    with pytest.raises(FileError):
        read_csv("")


def test_a_playlist_header_with_no_name_is_skipped():
    """A playlist header with no name is skipped."""
    text = "Playlist:\nAfrica | Toto | Rock\n"
    playlists = read_text(text, "Fallback")
    assert playlists[0].name == "Fallback"
    assert len(playlists[0]) == 1


def test_a_playlist_name_that_is_too_long_is_skipped():
    """A playlist name that is too long is skipped."""
    # One unusable header must not throw away the rest of the file.
    text = "Playlist: " + "x" * 200 + "\nPlaylist: Good\nAfrica | Toto | Rock\n"
    playlists = read_text(text)
    assert [playlist.name for playlist in playlists] == ["Good"]
    assert playlists[0].songs[0].name == "Africa"


def test_the_same_playlist_named_twice_is_merged():
    """Two blocks with the same playlist name in one file become one playlist."""
    text = "Playlist: Mix\nAfrica | Toto | Rock\nPlaylist: Mix\nSunset | The Midnight | Synthwave\n"
    playlists = read_text(text)
    assert len(playlists) == 1
    assert len(playlists[0]) == 2


def test_a_csv_row_with_no_playlist_uses_the_one_above():
    """A csv row with no playlist uses the one above."""
    text = "playlist,song,singer,genre\nMix,Africa,Toto,Rock\n,Sunset,The Midnight,Synthwave\n"
    playlists = read_csv(text)
    assert len(playlists[0]) == 2


def test_a_csv_row_before_any_playlist_is_skipped():
    """A csv row before any playlist is skipped."""
    text = "playlist,song,singer,genre\n,Africa,Toto,Rock\nMix,Sunset,The Midnight,Synthwave\n"
    playlists = read_csv(text)
    assert len(playlists) == 1
    assert len(playlists[0]) == 1


def test_a_csv_row_with_a_bad_song_is_skipped():
    """A csv row with a bad song is skipped."""
    text = "playlist,song,singer,genre\nMix,,Toto,Rock\nMix,Sunset,The Midnight,Synthwave\n"
    playlists = read_csv(text)
    assert len(playlists[0]) == 1


def test_a_csv_with_no_usable_songs_is_reported():
    """A csv with no usable songs is reported."""
    with pytest.raises(FileError):
        read_csv("playlist,song,singer,genre\nMix,,,\n")


def test_json_that_is_not_a_list_is_reported():
    """Json that is not a list is reported."""
    with pytest.raises(FileError):
        read_json('"just a string"')


def test_json_with_no_valid_playlists_is_reported():
    """Json with no valid playlists is reported."""
    with pytest.raises(FileError):
        read_json(json.dumps({"playlists": [{"songs": []}]}))


def test_json_skips_a_broken_playlist_but_keeps_the_good_one():
    """Json skips a broken playlist but keeps the good one."""
    text = json.dumps({"playlists": [{"songs": []}, {"name": "Mix", "songs": []}]})
    assert [playlist.name for playlist in read_json(text)] == ["Mix"]


def test_a_csv_export_lists_an_empty_playlist():
    """A csv export lists an empty playlist."""
    text = render_csv([Playlist("Empty")])
    assert "Empty,0,," in text


def test_a_text_line_with_only_a_genre_is_skipped():
    """A text line with only a genre is skipped."""
    text = "Playlist: Mix\nAfrica | Toto | Rock\nJustAName\n"
    playlists = read_text(text)
    assert len(playlists[0]) == 1


def test_a_csv_with_a_missing_column_does_not_crash():
    """A csv with a missing column does not crash."""
    # No "genre" column at all, so the genre falls back to Unknown.
    text = "playlist,song,singer\nMix,Africa,Toto\n"
    playlists = read_csv(text)
    assert playlists[0].songs[0].genre == "Unknown"


def test_a_csv_with_short_rows_does_not_crash():
    """A csv with short rows does not crash."""
    # The first row is missing the last two cells entirely.
    text = "playlist,song,singer,genre\nMix,Africa\nMix,Sunset,The Midnight,Synthwave\n"
    playlists = read_csv(text)
    assert len(playlists[0]) == 1


def test_blank_csv_rows_are_skipped():
    """Blank csv rows are skipped."""
    text = "playlist,song,singer,genre\n\nMix,Africa,Toto,Rock\n\n"
    playlists = read_csv(text)
    assert len(playlists[0]) == 1


def test_a_song_line_whose_name_is_too_long_is_skipped():
    """A song line whose name is too long is skipped."""
    # A 150-character title is rejected by Song, so the line is dropped.
    text = "Playlist: Mix\n" + "a" * 150 + " | Toto | Rock\n"
    with pytest.raises(FileError):
        read_text(text)


def test_a_file_that_cannot_be_opened_is_reported(tmp_path, monkeypatch):
    """A file that cannot be opened is reported."""
    path = tmp_path / "locked.txt"
    path.write_text("Playlist: Mix\nAfrica | Toto | Rock\n", encoding="utf-8")

    def refuse(self, *args, **kwargs):
        raise PermissionError("permission denied")

    monkeypatch.setattr("pathlib.Path.read_text", refuse)
    with pytest.raises(FileError) as problem:
        read_playlist_file(path)
    assert "Could not read" in str(problem.value)
