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
    playlists = read_text(TEXT_FILE)
    assert [playlist.name for playlist in playlists] == ["Road Trip", "Chill Vibes"]


def test_text_import_reads_the_songs():
    playlists = read_text(TEXT_FILE)
    assert len(playlists[0]) == 2
    assert playlists[0].songs[0].singer == "Queen"


def test_text_import_defaults_a_missing_genre():
    playlists = read_text("Playlist: Mix\nAfrica | Toto")
    assert playlists[0].songs[0].genre == "Unknown"


def test_text_import_accepts_a_tab_separator():
    playlists = read_text("Playlist: Mix\nAfrica\tToto\tRock")
    assert playlists[0].songs[0].name == "Africa"


def test_text_import_accepts_a_comma_separator():
    playlists = read_text("Playlist: Mix\nAfrica, Toto, Rock")
    assert playlists[0].songs[0].singer == "Toto"


def test_text_import_skips_a_duplicate_line():
    text = "Playlist: Mix\nAfrica | Toto | Rock\nAfrica | Toto | Rock\n"
    playlists = read_text(text)
    assert len(playlists[0]) == 1


def test_text_import_skips_a_broken_line():
    text = "Playlist: Mix\nJustAName\nAfrica | Toto | Rock\n"
    playlists = read_text(text)
    assert len(playlists[0]) == 1


def test_songs_before_a_header_use_the_file_name():
    playlists = read_text("Africa | Toto | Rock", "My List")
    assert playlists[0].name == "My List"


def test_text_import_rejects_a_file_with_no_songs():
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
    playlists = read_csv(CSV_FILE)
    assert [playlist.name for playlist in playlists] == ["Road Trip", "Chill"]


def test_csv_import_reads_the_songs():
    playlists = read_csv(CSV_FILE)
    assert len(playlists[0]) == 2


def test_csv_import_needs_a_header_row():
    with pytest.raises(FileError):
        read_csv("something,else\n1,2\n")


def test_json_import_reads_the_playlists():
    text = json.dumps({
        "playlists": [
            {"name": "Road Trip", "songs": [{"name": "Africa", "singer": "Toto", "genre": "Rock"}]}
        ]
    })
    playlists = read_json(text)
    assert playlists[0].name == "Road Trip"
    assert playlists[0].songs[0].name == "Africa"


def test_json_import_rejects_broken_json():
    with pytest.raises(FileError):
        read_json("{ not json")


# ---------------------------------------------------------------------------
# Reading a file from disk
# ---------------------------------------------------------------------------
def test_reading_a_missing_file_is_reported(tmp_path):
    with pytest.raises(FileError):
        read_playlist_file(tmp_path / "nope.txt")


def test_reading_a_folder_is_reported(tmp_path):
    with pytest.raises(FileError):
        read_playlist_file(tmp_path)


def test_the_extension_picks_the_reader(tmp_path):
    path = tmp_path / "road_trip.txt"
    path.write_text(TEXT_FILE, encoding="utf-8")
    assert len(read_playlist_file(path)) == 2


def test_a_csv_file_is_read_as_csv(tmp_path):
    path = tmp_path / "list.csv"
    path.write_text(CSV_FILE, encoding="utf-8")
    assert [playlist.name for playlist in read_playlist_file(path)] == ["Road Trip", "Chill"]


# ---------------------------------------------------------------------------
# Exporting
# ---------------------------------------------------------------------------
@pytest.fixture
def playlists():
    return [
        Playlist("Road Trip", [Song("Africa", "Toto", "Rock"), Song("Fast Car", "Tracy Chapman", "Folk")]),
        Playlist("Chill Vibes", [Song("Sunset", "The Midnight", "Synthwave")]),
    ]


def test_export_has_a_heading_and_the_totals(playlists):
    text = render_text(playlists)
    assert "MUSIC PLAYLIST SORTER" in text
    assert "Playlists : 2" in text
    assert "Songs     : 3" in text


def test_export_lists_every_playlist(playlists):
    text = render_text(playlists)
    assert "Road Trip" in text
    assert "Chill Vibes" in text


def test_export_lists_every_song(playlists):
    text = render_text(playlists)
    for title in ("Africa", "Fast Car", "Sunset"):
        assert title in text


def test_export_ends_with_one_line_per_playlist(playlists):
    lines = render_text(playlists).splitlines()
    summary = [line for line in lines if line.startswith(("Road Trip:", "Chill Vibes:"))]
    assert summary == [
        "Road Trip: Africa, Fast Car",
        "Chill Vibes: Sunset",
    ]


def test_export_mentions_an_empty_playlist():
    text = render_text([Playlist("Empty")])
    assert "Empty: (no songs)" in text


def test_csv_export_has_a_header_row(playlists):
    rows = render_csv(playlists).splitlines()
    assert rows[0] == "playlist,position,song,singer,genre"
    assert len(rows) == 4


def test_json_export_can_be_read_back_in(playlists):
    text = render_json(playlists)
    assert [playlist.name for playlist in read_json(text)] == ["Road Trip", "Chill Vibes"]


def test_export_writes_the_file(tmp_path, playlists):
    path = tmp_path / "out" / "playlists.txt"
    written = export_library(playlists, path, "text")
    assert written == path
    assert "Road Trip" in path.read_text(encoding="utf-8")


def test_export_can_guess_the_format_from_the_extension(tmp_path, playlists):
    path = tmp_path / "playlists.csv"
    export_library(playlists, path, "auto")
    assert path.read_text(encoding="utf-8").startswith("playlist,position")


def test_export_rejects_an_unknown_format(tmp_path, playlists):
    with pytest.raises(FileError):
        export_library(playlists, tmp_path / "out.xyz", "spreadsheet")


def test_export_reports_an_unwritable_path(playlists):
    with pytest.raises(FileError):
        export_library(playlists, "/proc/not-allowed/out.txt", "text")
