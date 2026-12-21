"""Tests for Song, Playlist and Library."""

import random

import pytest

from playlist_sorter.errors import NotFoundError, PlaylistError, ValidationError
from playlist_sorter.models import Library, Playlist, Song


# ---------------------------------------------------------------------------
# Song
# ---------------------------------------------------------------------------
def test_song_tidies_its_text():
    song = Song("  Bohemian   Rhapsody ", " Queen ", "Rock")
    assert song.name == "Bohemian Rhapsody"
    assert song.singer == "Queen"


def test_song_must_have_a_name():
    with pytest.raises(ValidationError):
        Song("", "Queen", "Rock")


def test_song_must_have_a_singer():
    with pytest.raises(ValidationError):
        Song("Africa", "   ", "Rock")


def test_song_genre_defaults_to_unknown():
    assert Song("Africa", "Toto").genre == "Unknown"


def test_song_gets_its_own_id():
    first = Song("Africa", "Toto", "Rock")
    second = Song("Africa", "Toto", "Rock")
    assert first.song_id != second.song_id


def test_song_key_ignores_case_and_punctuation():
    assert Song("Africa", "Toto").key == Song("africa!", "TOTO").key


def test_song_matches_by_title():
    song = Song("Africa", "Toto", "Rock")
    assert song.matches("Africa")
    assert song.matches("africa")


def test_song_matches_by_title_and_singer():
    song = Song("Africa", "Toto", "Rock")
    assert song.matches("Africa by Toto")


def test_song_does_not_match_a_different_title():
    song = Song("Africa", "Toto", "Rock")
    assert not song.matches("Rosanna")


def test_song_survives_a_round_trip_to_a_dictionary():
    song = Song("Africa", "Toto", "Rock")
    copy = Song.from_dict(song.to_dict())
    assert copy.name == "Africa"
    assert copy.singer == "Toto"
    assert copy.song_id == song.song_id


def test_song_from_dict_rejects_a_missing_name():
    with pytest.raises(ValidationError):
        Song.from_dict({"singer": "Toto"})


# ---------------------------------------------------------------------------
# Playlist
# ---------------------------------------------------------------------------
def test_playlist_starts_empty():
    playlist = Playlist("Road Trip")
    assert len(playlist) == 0
    assert playlist.songs == []


def test_adding_a_song_updates_the_length():
    playlist = Playlist("Road Trip")
    playlist.add_song(Song("Africa", "Toto", "Rock"))
    assert len(playlist) == 1


def test_adding_the_same_song_twice_is_rejected():
    playlist = Playlist("Road Trip")
    playlist.add_song(Song("Africa", "Toto", "Rock"))
    with pytest.raises(ValidationError):
        playlist.add_song(Song("africa", "TOTO", "Pop"))


def test_a_different_singer_is_a_different_song():
    playlist = Playlist("Road Trip")
    playlist.add_song(Song("Africa", "Toto", "Rock"))
    playlist.add_song(Song("Africa", "Weezer", "Rock"))
    assert len(playlist) == 2


def test_find_returns_the_song():
    playlist = Playlist("Road Trip", [Song("Africa", "Toto", "Rock")])
    assert playlist.find("Africa").singer == "Toto"


def test_find_returns_none_when_missing():
    playlist = Playlist("Road Trip", [Song("Africa", "Toto", "Rock")])
    assert playlist.find("Rosanna") is None


def test_index_of_accepts_a_song_number():
    playlist = Playlist("Road Trip", [
        Song("Africa", "Toto", "Rock"),
        Song("Rosanna", "Toto", "Rock"),
    ])
    assert playlist.index_of("2") == 1


def test_index_of_accepts_a_title():
    playlist = Playlist("Road Trip", [
        Song("Africa", "Toto", "Rock"),
        Song("Rosanna", "Toto", "Rock"),
    ])
    assert playlist.index_of("Rosanna") == 1


def test_index_of_rejects_a_number_out_of_range():
    playlist = Playlist("Road Trip", [Song("Africa", "Toto", "Rock")])
    with pytest.raises(NotFoundError):
        playlist.index_of("5")


def test_index_of_reports_an_unknown_title():
    playlist = Playlist("Road Trip", [Song("Africa", "Toto", "Rock")])
    with pytest.raises(NotFoundError):
        playlist.index_of("Rosanna")


def test_index_of_rejects_an_ambiguous_title():
    playlist = Playlist("Road Trip", [
        Song("Africa", "Toto", "Rock"),
        Song("Africa", "Weezer", "Rock"),
    ])
    with pytest.raises(ValidationError):
        playlist.index_of("Africa")


def test_remove_returns_the_removed_song():
    playlist = Playlist("Road Trip", [Song("Africa", "Toto", "Rock")])
    song = playlist.remove(0)
    assert song.name == "Africa"
    assert len(playlist) == 0


def test_sort_by_name_orders_the_songs():
    playlist = Playlist("Road Trip", [
        Song("Zebra", "A", "Rock"),
        Song("Africa", "B", "Rock"),
    ])
    playlist.sort_by_name()
    assert [song.name for song in playlist] == ["Africa", "Zebra"]


def test_sort_by_name_compares_numbers_numerically():
    playlist = Playlist("Mix", [
        Song("Track 10", "A", "Pop"),
        Song("Track 2", "A", "Pop"),
    ])
    playlist.sort_by_name()
    assert [song.name for song in playlist] == ["Track 2", "Track 10"]


def test_shuffle_keeps_every_song():
    playlist = Playlist("Mix", [
        Song("A", "X", "Pop"), Song("B", "X", "Pop"), Song("C", "X", "Pop"),
    ])
    playlist.shuffle(random.Random(1))
    assert sorted(song.name for song in playlist) == ["A", "B", "C"]


def test_shuffle_actually_changes_the_order():
    # With three songs a plain shuffle can, by chance, land on the same order.
    # The player must be able to see that something happened, so the shuffle
    # keeps going until the order differs.
    playlist = Playlist("Mix", [
        Song("A", "X", "Pop"), Song("B", "X", "Pop"), Song("C", "X", "Pop"),
    ])
    before = [song.name for song in playlist]
    playlist.shuffle(random.Random(1))
    assert [song.name for song in playlist] != before


def test_shuffle_of_one_song_does_nothing():
    # A single song cannot be reordered, and the loop must not run for ever.
    playlist = Playlist("Mix", [Song("A", "X", "Pop")])
    playlist.shuffle(random.Random(1))
    assert [song.name for song in playlist] == ["A"]


def test_rename_changes_the_name():
    playlist = Playlist("Old", [Song("A", "X", "Pop")])
    playlist.rename("New")
    assert playlist.name == "New"


def test_playlist_survives_a_round_trip_to_a_dictionary():
    playlist = Playlist("Road Trip", [Song("Africa", "Toto", "Rock")])
    copy = Playlist.from_dict(playlist.to_dict())
    assert copy.name == "Road Trip"
    assert len(copy) == 1


# ---------------------------------------------------------------------------
# Library
# ---------------------------------------------------------------------------
def test_create_adds_a_playlist(library):
    library.create("Road Trip")
    assert library.names == ["Road Trip"]


def test_names_cannot_be_reused():
    library = Library([Playlist("Road Trip")])
    with pytest.raises(ValidationError):
        library.create("road trip")


def test_get_finds_a_playlist_by_name(library):
    library.create("Road Trip")
    assert library.get("road trip").name == "Road Trip"


def test_get_raises_when_missing(library):
    with pytest.raises(NotFoundError):
        library.get("Nothing")


def test_rename_keeps_the_songs(library):
    playlist = library.create("Road Trip")
    playlist.add_song(Song("Africa", "Toto", "Rock"))
    library.rename("Road Trip", "Holiday")
    assert library.get("Holiday").songs[0].name == "Africa"


def test_rename_cannot_clash_with_another_playlist():
    library = Library([Playlist("One"), Playlist("Two")])
    with pytest.raises(ValidationError):
        library.rename("One", "two")


def test_rename_can_change_only_the_capitals():
    library = Library([Playlist("rock")])
    library.rename("rock", "Rock")
    assert library.names == ["Rock"]


def test_remove_deletes_the_playlist(library):
    library.create("Road Trip")
    library.remove("Road Trip")
    assert len(library) == 0


def test_song_count_adds_up_every_playlist(sample_library):
    assert sample_library.song_count == 4


def test_sort_by_name_orders_the_playlists():
    library = Library([Playlist("Zebra"), Playlist("Apple")])
    library.sort_by_name()
    assert library.names == ["Apple", "Zebra"]


def test_sort_by_name_needs_at_least_one_playlist(library):
    with pytest.raises(PlaylistError):
        library.sort_by_name()


def test_find_duplicates_finds_a_song_in_two_playlists(sample_library):
    duplicates = sample_library.find_duplicates()
    assert len(duplicates) == 1
    assert duplicates[0].song.name == "Africa"
    assert duplicates[0].playlists == ["Road Trip", "Chill Vibes"]


def test_find_duplicates_records_where_the_song_is(sample_library):
    duplicate = sample_library.find_duplicates()[0]
    assert ("Road Trip", 2) in duplicate.places
    assert ("Chill Vibes", 1) in duplicate.places


def test_find_duplicates_ignores_a_song_in_one_playlist_only(library):
    playlist = library.create("Road Trip")
    playlist.add_song(Song("Africa", "Toto", "Rock"))
    assert library.find_duplicates() == []


def test_find_duplicates_ignores_capitals(sample_library):
    sample_library.get("Chill Vibes").songs[0] = Song("AFRICA!", "toto", "Rock")
    assert len(sample_library.find_duplicates()) == 1


def test_library_survives_a_round_trip_to_a_dictionary(sample_library):
    copy = Library.from_dict(sample_library.to_dict())
    assert copy.names == sample_library.names
    assert copy.song_count == 4


def test_library_from_dict_rejects_a_bad_document():
    with pytest.raises(ValidationError):
        Library.from_dict({"nope": True})


# ---------------------------------------------------------------------------
# Input checking and the less common failure paths
# ---------------------------------------------------------------------------
def test_clean_rejects_a_value_that_is_not_text():
    with pytest.raises(ValidationError):
        Song(12345, "Toto", "Rock")


def test_clean_rejects_text_that_is_too_long():
    with pytest.raises(ValidationError):
        Song("A" * 200, "Toto", "Rock")


def test_a_song_does_not_match_an_empty_search():
    song = Song("Africa", "Toto", "Rock")
    assert not song.matches("")


def test_describe_reads_as_one_line():
    assert Song("Africa", "Toto", "Rock").describe() == "Africa by Toto (Rock)"


def test_song_from_dict_rejects_a_value_that_is_not_an_object():
    with pytest.raises(ValidationError):
        Song.from_dict("Africa")


def test_index_of_rejects_an_empty_answer():
    playlist = Playlist("Road Trip", [Song("Africa", "Toto", "Rock")])
    with pytest.raises(ValidationError):
        playlist.index_of("   ")


def test_remove_rejects_a_song_number_that_does_not_exist():
    playlist = Playlist("Road Trip", [Song("Africa", "Toto", "Rock")])
    with pytest.raises(NotFoundError):
        playlist.remove(5)


def test_playlist_from_dict_needs_a_name():
    with pytest.raises(ValidationError):
        Playlist.from_dict({"songs": []})


def test_get_rejects_an_empty_name(library):
    with pytest.raises(ValidationError):
        library.get("   ")


def test_library_from_dict_rejects_a_document_that_is_not_an_object():
    with pytest.raises(ValidationError):
        Library.from_dict([{"name": "Road Trip"}])
