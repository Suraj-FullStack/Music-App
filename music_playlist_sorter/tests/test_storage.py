"""Tests for JSON persistence: round-trips, atomic writes and recovery."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from playlist_sorter.errors import StorageError
from playlist_sorter.models import Library, Playlist, Song
from playlist_sorter.storage import SCHEMA_VERSION, JsonStorage, MemoryStorage


def build_library() -> Library:
    """Return a small library with known contents for round-trip assertions."""
    library = Library()
    road_trip = library.create_playlist("Road Trip")
    road_trip.add_song(Song("Africa", "Toto", "Rock"))
    road_trip.add_song(Song("Fast Car", "Tracy Chapman", "Folk"))
    chill = library.create_playlist("Chill Vibes")
    chill.add_song(Song("Weightless", "Marconi Union", "Ambient"))
    return library


class TestJsonStorageBasics:
    """Behaviour a caller can rely on: missing files, saves and backups."""

    def test_load_missing_file_returns_empty_library(self, tmp_path: Path):
        storage = JsonStorage(tmp_path / "does-not-exist.json")
        library = storage.load()
        assert isinstance(library, Library)
        assert len(library) == 0

    def test_save_creates_parent_directories(self, tmp_path: Path):
        target = tmp_path / "nested" / "deeper" / "library.json"
        storage = JsonStorage(target)
        storage.save(build_library())
        assert target.is_file()

    def test_round_trip_preserves_every_field(self, tmp_path: Path):
        path = tmp_path / "library.json"
        storage = JsonStorage(path)
        original = build_library()
        storage.save(original)

        restored = JsonStorage(path).load()
        assert restored.names == original.names
        first = restored.get_playlist("Road Trip").songs[0]
        assert (first.name, first.singer, first.genre) == ("Africa", "Toto", "Rock")
        assert first.song_id  # identifier preserved
        assert len(restored.get_playlist("Road Trip")) == 2

    def test_saved_file_is_human_readable_json_with_schema_version(self, tmp_path: Path):
        path = tmp_path / "library.json"
        JsonStorage(path).save(build_library())
        text = path.read_text(encoding="utf-8")
        document = json.loads(text)
        assert document["schema_version"] == SCHEMA_VERSION
        assert "playlists" in document and len(document["playlists"]) == 2
        assert "\n  " in text, "expected pretty-printed, indented JSON"

    def test_save_writes_a_backup_of_the_previous_version(self, tmp_path: Path):
        path = tmp_path / "library.json"
        storage = JsonStorage(path)
        storage.save(build_library())
        first_snapshot = path.read_text(encoding="utf-8")

        library = build_library()
        library.remove_playlist("Chill Vibes")
        storage.save(library)

        backup = storage.backup_path
        assert backup.is_file()
        assert json.loads(backup.read_text(encoding="utf-8"))["playlists"][0]["name"] == "Road Trip"
        assert first_snapshot != path.read_text(encoding="utf-8")

    def test_backup_can_be_disabled(self, tmp_path: Path):
        path = tmp_path / "library.json"
        storage = JsonStorage(path, keep_backup=False)
        storage.save(build_library())
        storage.save(build_library())
        assert not storage.backup_path.exists()

    def test_exists_reports_file_presence(self, tmp_path: Path):
        storage = JsonStorage(tmp_path / "library.json")
        assert storage.exists() is False
        storage.save(build_library())
        assert storage.exists() is True

    def test_clear_removes_data_and_backup(self, tmp_path: Path):
        path = tmp_path / "library.json"
        storage = JsonStorage(path)
        storage.save(build_library())
        storage.save(Library())
        storage.clear()
        assert not path.exists()
        assert not storage.backup_path.exists()
        assert len(storage.load()) == 0

    def test_read_raw_returns_document_or_none(self, tmp_path: Path):
        path = tmp_path / "library.json"
        storage = JsonStorage(path)
        assert storage.read_raw() is None
        storage.save(build_library())
        assert storage.read_raw()["playlists"][0]["name"] == "Road Trip"


class TestJsonStorageRecovery:
    """Corrupted input must be reported clearly and never silently destroyed."""

    def test_invalid_json_raises_storage_error_and_quarantines_file(self, tmp_path: Path):
        path = tmp_path / "library.json"
        path.write_text("{ this is not json ", encoding="utf-8")
        storage = JsonStorage(path)

        with pytest.raises(StorageError, match="invalid JSON"):
            storage.load()

        # The original bytes must still exist somewhere on disk.
        quarantined = [p for p in tmp_path.iterdir() if ".invalid-json-" in p.name]
        assert quarantined, "corrupt file should be renamed aside, not deleted"
        assert "{ this is not json" in quarantined[0].read_text(encoding="utf-8")

    def test_valid_json_but_invalid_data_raises_storage_error(self, tmp_path: Path):
        path = tmp_path / "library.json"
        path.write_text(json.dumps({"schema_version": 1, "playlists": "oops"}), encoding="utf-8")

        with pytest.raises(StorageError, match="not a valid library"):
            JsonStorage(path).load()

    def test_duplicate_playlist_names_in_file_are_reported(self, tmp_path: Path):
        path = tmp_path / "library.json"
        path.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "playlists": [
                        {"name": "Mix", "songs": []},
                        {"name": "mix", "songs": []},
                    ],
                }
            ),
            encoding="utf-8",
        )
        with pytest.raises(StorageError):
            JsonStorage(path).load()

    def test_empty_file_is_treated_as_empty_library(self, tmp_path: Path):
        path = tmp_path / "library.json"
        path.write_text("", encoding="utf-8")
        assert len(JsonStorage(path).load()) == 0

    def test_newer_schema_version_is_rejected(self, tmp_path: Path):
        path = tmp_path / "library.json"
        path.write_text(
            json.dumps({"schema_version": SCHEMA_VERSION + 99, "playlists": []}),
            encoding="utf-8",
        )
        with pytest.raises(StorageError, match="newer version"):
            JsonStorage(path).load()

    def test_unwritable_directory_raises_storage_error(self, tmp_path: Path):
        # A *file* used as if it were a directory must fail cleanly.
        blocker = tmp_path / "blocker"
        blocker.write_text("not a directory", encoding="utf-8")
        storage = JsonStorage(blocker / "library.json")
        with pytest.raises(StorageError, match="Cannot create data directory"):
            storage.save(build_library())


class TestMemoryStorage:
    """The in-memory backend must mirror the JSON backend's contract."""

    def test_save_and_load_share_the_same_object(self):
        storage = MemoryStorage()
        library = build_library()
        storage.save(library)
        assert storage.load() is library
        assert storage.save_count == 1

    def test_clear_resets_to_empty_library(self):
        storage = MemoryStorage(build_library())
        storage.clear()
        assert len(storage.load()) == 0
