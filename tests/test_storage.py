"""Tests for saving the library to a JSON file and loading it again."""

import json

import pytest

from playlist_sorter.errors import FileError
from playlist_sorter.models import Library, Playlist, Song
from playlist_sorter.storage import JsonStorage


@pytest.fixture
def storage(tmp_path):
    return JsonStorage(tmp_path / "library.json")


def test_a_missing_file_gives_an_empty_library(storage):
    assert len(storage.load()) == 0


def test_an_empty_file_gives_an_empty_library(storage):
    storage.path.write_text("", encoding="utf-8")
    assert len(storage.load()) == 0


def test_saving_and_loading_keeps_the_songs(storage):
    library = Library([Playlist("Road Trip", [Song("Africa", "Toto", "Rock")])])
    storage.save(library)

    loaded = storage.load()
    assert loaded.names == ["Road Trip"]
    assert loaded.get("Road Trip").songs[0].singer == "Toto"


def test_saving_creates_the_folder(storage):
    storage.save(Library())
    assert storage.path.parent.exists()


def test_saving_keeps_a_backup_of_the_older_file(storage):
    storage.save(Library([Playlist("First")]))
    storage.save(Library([Playlist("Second")]))

    backup = storage.path.with_suffix(".json.bak")
    assert backup.exists()
    assert "First" in backup.read_text(encoding="utf-8")


def test_the_file_is_readable_json(storage):
    storage.save(Library([Playlist("Road Trip")]))
    data = json.loads(storage.path.read_text(encoding="utf-8"))
    assert data["playlists"][0]["name"] == "Road Trip"


def test_a_broken_file_is_renamed_and_reported(storage):
    storage.path.write_text("{ this is not json", encoding="utf-8")
    with pytest.raises(FileError):
        storage.load()
    # The bad file is kept, under a new name, so nothing is lost.
    assert storage.path.with_suffix(".json.broken").exists()


def test_a_file_with_the_wrong_structure_is_reported(storage):
    storage.path.write_text('{"nope": 1}', encoding="utf-8")
    with pytest.raises(FileError):
        storage.load()


def test_no_temporary_file_is_left_behind(storage):
    storage.save(Library([Playlist("Road Trip")]))
    leftovers = list(storage.path.parent.glob("*.tmp"))
    assert leftovers == []


def test_text_is_saved_as_utf8(storage):
    storage.save(Library([Playlist("Café Playlist", [Song("Señorita", "Shakira", "Pop")])]))
    loaded = storage.load()
    assert loaded.names == ["Café Playlist"]


def test_a_folder_in_the_way_is_reported_instead_of_crashing(tmp_path):
    # The path is a folder, so writing the temporary file next to it fails.
    folder = tmp_path / "library.json"
    folder.mkdir()
    storage = JsonStorage(folder)
    with pytest.raises(FileError):
        storage.save(Library([Playlist("Road Trip")]))


def test_a_save_that_never_created_a_temporary_file_is_reported(tmp_path):
    # A plain file sits where the folder should go, so making the folder fails
    # before any temporary file exists.
    blocker = tmp_path / "blocker"
    blocker.write_text("not a folder", encoding="utf-8")
    storage = JsonStorage(blocker / "library.json")
    with pytest.raises(FileError):
        storage.save(Library([Playlist("Road Trip")]))
