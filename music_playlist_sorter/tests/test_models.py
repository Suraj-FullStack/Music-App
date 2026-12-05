"""Unit tests for the domain model (``Song``, ``Playlist``, ``Library``)."""

from __future__ import annotations

import random

import pytest

from playlist_sorter.errors import (
    DuplicatePlaylistError,
    DuplicateSongError,
    NotFoundError,
    ValidationError,
)
from playlist_sorter.models import Library, Playlist, Song


def make_song(name="Song", singer="Artist", genre="Pop") -> Song:
    """Small factory keeping tests short and readable."""
    return Song(name=name, singer=singer, genre=genre)


class TestSong:
    """Field validation and identity rules for a single song."""

    def test_strips_and_collapses_whitespace(self):
        song = make_song("  Bohemian   Rhapsody ", " Queen ", "  Rock ")
        assert song.name == "Bohemian Rhapsody"
        assert song.singer == "Queen"
        assert song.genre == "Rock"

    def test_assigns_identifier_and_timestamp(self):
        song = make_song()
        assert len(song.song_id) == 10
        assert len(song.added_at) == 19  # YYYY-MM-DD HH:MM:SS

    @pytest.mark.parametrize("field", ["name", "singer", "genre"])
    def test_rejects_blank_fields(self, field):
        kwargs = {"name": "N", "singer": "S", "genre": "G"}
        kwargs[field] = "   "
        with pytest.raises(ValidationError) as excinfo:
            Song(**kwargs)
        assert field.split()[0] in str(excinfo.value).lower() or field in str(excinfo.value).lower()

    def test_rejects_overlong_title(self):
        with pytest.raises(ValidationError, match="at most 120"):
            make_song("x" * 121)

    def test_rejects_non_string_values(self):
        with pytest.raises(ValidationError):
            Song(name=123, singer="S", genre="G")  # type: ignore[arg-type]

    def test_comparison_key_ignores_case_and_punctuation(self):
        a = make_song("Hey, Jude!", "The Beatles")
        b = make_song("hey jude", "the beatles")
        assert a.comparison_key == b.comparison_key

    def test_comparison_key_separates_different_singers(self):
        assert make_song("Hallelujah", "Cohen").comparison_key != make_song(
            "Hallelujah", "Buckley"
        ).comparison_key

    @pytest.mark.parametrize(
        "query",
        ["Bohemian Rhapsody", "bohemian rhapsody", "Bohemian Rhapsody by Queen", "Bohemian Rhapsody - Queen"],
    )
    def test_matches_accepts_title_and_qualified_forms(self, query):
        assert make_song("Bohemian Rhapsody", "Queen").matches(query)

    def test_matches_rejects_unknown_title(self):
        assert not make_song("Africa", "Toto").matches("Nope")

    def test_to_dict_from_dict_round_trip_preserves_identity(self):
        original = make_song("Africa", "Toto", "Rock")
        restored = Song.from_dict(original.to_dict())
        assert restored == original
        assert restored.song_id == original.song_id

    def test_from_dict_regenerates_missing_optional_fields(self):
        restored = Song.from_dict({"name": "Africa", "singer": "Toto"})
        assert restored.genre == "Unknown"
        assert restored.song_id
        assert restored.added_at

    def test_from_dict_reports_missing_required_field(self):
        with pytest.raises(ValidationError, match="missing"):
            Song.from_dict({"name": "Only a title"})


class TestPlaylist:
    """Container behaviour, duplicate protection and ordering."""

    def test_len_iter_and_truthiness(self):
        playlist = Playlist("Mix", [make_song("A"), make_song("B")])
        assert len(playlist) == 2
        assert [s.name for s in playlist] == ["A", "B"]
        assert bool(playlist) is True  # an empty playlist still exists

    def test_add_song_appends_and_updates_timestamp(self):
        playlist = Playlist("Mix")
        before = playlist.updated_at
        playlist.add_song(make_song("A"))
        assert len(playlist) == 1
        assert playlist.updated_at >= before

    def test_add_duplicate_song_is_rejected(self):
        playlist = Playlist("Mix", [make_song("Africa", "Toto")])
        with pytest.raises(DuplicateSongError, match="already"):
            playlist.add_song(make_song("africa", "TOTO"))

    def test_same_title_different_singer_is_allowed(self):
        playlist = Playlist("Mix", [make_song("Hallelujah", "Cohen")])
        playlist.add_song(make_song("Hallelujah", "Buckley"))
        assert len(playlist) == 2

    def test_remove_at_returns_song_and_shrinks(self):
        playlist = Playlist("Mix", [make_song("A"), make_song("B")])
        removed = playlist.remove_at(0)
        assert removed.name == "A"
        assert [s.name for s in playlist] == ["B"]

    def test_remove_at_out_of_range_raises(self):
        playlist = Playlist("Mix", [make_song("A")])
        with pytest.raises(NotFoundError, match="no song number"):
            playlist.remove_at(5)

    def test_sort_songs_is_natural_and_case_insensitive(self):
        playlist = Playlist(
            "Mix",
            [make_song("Track 10"), make_song("track 2"), make_song("Apple")],
        )
        playlist.sort_songs()
        assert [s.name for s in playlist.songs] == ["Apple", "track 2", "Track 10"]

    def test_sort_songs_reverse(self):
        playlist = Playlist("Mix", [make_song("A"), make_song("C"), make_song("B")])
        playlist.sort_songs(reverse=True)
        assert [s.name for s in playlist.songs] == ["C", "B", "A"]

    def test_shuffle_preserves_membership(self):
        songs = [make_song(f"Song {i}") for i in range(12)]
        playlist = Playlist("Mix", list(songs))
        original = {s.song_id for s in playlist}
        playlist.shuffle(random.Random(3))
        assert {s.song_id for s in playlist} == original
        assert len(playlist) == 12

    def test_shuffle_is_reproducible_with_a_seed(self):
        # Song identifiers are freshly generated per object, so compare the
        # resulting *order of names*: identical seeds must yield identical order.
        def shuffled_names(seed: int) -> list[str]:
            playlist = Playlist("Mix", [make_song(f"S{i}") for i in range(10)])
            playlist.shuffle(random.Random(seed))
            return [s.name for s in playlist]

        assert shuffled_names(5) == shuffled_names(5)
        # A different seed should produce a different permutation.
        assert shuffled_names(5) != shuffled_names(99)

    def test_find_indices_matches_partial_forms(self):
        playlist = Playlist("Mix", [make_song("Africa", "Toto"), make_song("Nightcall", "Kavinsky")])
        assert playlist.find_indices("Africa") == [0]
        assert playlist.find_indices("Africa by Toto") == [0]
        assert playlist.find_indices("Missing") == []

    def test_rename_validates_new_name(self):
        playlist = Playlist("Old")
        playlist.rename(" New Name ")
        assert playlist.name == "New Name"
        with pytest.raises(ValidationError):
            playlist.rename("   ")

    def test_constructor_rejects_duplicate_songs_in_initial_list(self):
        with pytest.raises(DuplicateSongError):
            Playlist("Mix", [make_song("A"), make_song("a")])

    def test_to_dict_from_dict_round_trip(self):
        playlist = Playlist("Mix", [make_song("A", "X"), make_song("B", "Y")])
        restored = Playlist.from_dict(playlist.to_dict())
        assert restored.name == playlist.name
        assert len(restored) == 2
        assert [s.name for s in restored] == ["A", "B"]

    def test_from_dict_rejects_non_list_songs(self):
        with pytest.raises(ValidationError, match="non-list"):
            Playlist.from_dict({"name": "Mix", "songs": "not-a-list"})


class TestLibrary:
    """Library-wide rules: unique names, case-insensitive lookup, duplicates."""

    def test_create_and_lookup_is_case_insensitive(self):
        library = Library()
        library.create_playlist("Road Trip")
        assert library.get_playlist("road trip").name == "Road Trip"
        assert library.has_playlist("ROAD TRIP")

    def test_duplicate_playlist_name_rejected_regardless_of_case(self):
        library = Library()
        library.create_playlist("Road Trip")
        with pytest.raises(DuplicatePlaylistError):
            library.create_playlist("road trip!")

    def test_lookup_missing_playlist_lists_available_names(self):
        library = Library()
        library.create_playlist("Rock")
        with pytest.raises(NotFoundError, match="Rock"):
            library.get_playlist("Jazz")

    def test_rename_moves_the_lookup_key(self):
        library = Library()
        library.create_playlist("Old")
        library.rename_playlist("Old", "New")
        assert library.names == ["New"]
        assert library.get_playlist("new").name == "New"
        with pytest.raises(NotFoundError):
            library.get_playlist("Old")

    def test_rename_to_existing_name_is_rejected(self):
        library = Library()
        library.create_playlist("One")
        library.create_playlist("Two")
        with pytest.raises(DuplicatePlaylistError):
            library.rename_playlist("One", "two")

    def test_rename_to_same_name_different_case_is_allowed(self):
        library = Library()
        library.create_playlist("rock")
        library.rename_playlist("rock", "Rock")
        assert library.names == ["Rock"]

    def test_remove_playlist_deletes_all_its_songs(self):
        library = Library()
        playlist = library.create_playlist("Mix")
        playlist.add_song(make_song("A"))
        playlist.add_song(make_song("B"))
        removed = library.remove_playlist("mix")
        assert len(removed) == 2
        assert len(library) == 0
        assert library.total_songs == 0

    def test_sort_playlists_orders_alphabetically(self):
        library = Library()
        for name in ["Zebra", "apple", "Mango"]:
            library.create_playlist(name)
        assert [p.name for p in library.sort_playlists()] == ["apple", "Mango", "Zebra"]

    def test_sort_playlists_reverse(self):
        library = Library()
        for name in ["Zebra", "apple", "Mango"]:
            library.create_playlist(name)
        assert [p.name for p in library.sort_playlists(reverse=True)] == ["Zebra", "Mango", "apple"]

    def test_total_songs_and_unique_song_count(self):
        library = Library()
        a = library.create_playlist("A")
        b = library.create_playlist("B")
        a.add_song(make_song("Africa", "Toto"))
        b.add_song(make_song("Africa", "Toto"))
        b.add_song(make_song("Nightcall", "Kavinsky"))
        assert library.total_songs == 3
        assert library.unique_song_count == 2

    def test_find_duplicates_returns_groups_with_evidence(self):
        library = Library()
        a = library.create_playlist("Road Trip")
        b = library.create_playlist("Late Night")
        for name, singer in [("Africa", "Toto"), ("Bohemian Rhapsody", "Queen")]:
            a.add_song(make_song(name, singer))
            b.add_song(make_song(name, singer))
        groups = library.find_duplicates()
        assert [g.song.name for g in groups] == ["Africa", "Bohemian Rhapsody"]
        africa = groups[0]
        assert africa.count == 2
        assert set(africa.playlist_names) == {"Road Trip", "Late Night"}
        assert [occ.position for occ in africa.occurrences] == [1, 1]

    def test_find_duplicates_ignores_songs_unique_to_one_playlist(self):
        library = Library()
        a = library.create_playlist("A")
        b = library.create_playlist("B")
        a.add_song(make_song("Only Here", "X"))
        b.add_song(make_song("Elsewhere", "Y"))
        assert library.find_duplicates() == []

    def test_find_duplicates_does_not_flag_repeats_inside_one_playlist(self):
        # Impossible by construction, but the detector must not double-count.
        library = Library()
        a = library.create_playlist("A")
        a.add_song(make_song("Solo", "X"))
        assert library.find_duplicates() == []

    def test_playlists_with_duplicates_returns_sorted_names(self):
        library = Library()
        for name in ["Zeta", "Alpha"]:
            pl = library.create_playlist(name)
            pl.add_song(make_song("Shared", "X"))
        assert library.playlists_with_duplicates() == ["Alpha", "Zeta"]

    def test_to_dict_from_dict_round_trip(self):
        library = Library()
        pl = library.create_playlist("Mix")
        pl.add_song(make_song("A"))
        restored = Library.from_dict(library.to_dict())
        assert restored.names == ["Mix"]
        assert len(restored.get_playlist("Mix")) == 1

    def test_from_dict_rejects_missing_playlists_key(self):
        with pytest.raises(ValidationError, match="playlists"):
            Library.from_dict({"schema_version": 1})

    def test_from_dict_rejects_duplicate_names(self):
        with pytest.raises(ValidationError):
            Library.from_dict(
                {
                    "playlists": [
                        {"name": "Mix", "songs": []},
                        {"name": "mix", "songs": []},
                    ]
                }
            )
