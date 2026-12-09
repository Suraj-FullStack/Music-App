"""Tests for the small helper functions."""

from playlist_sorter.utils import cell, normalise, plural, safe_filename, sort_key


def test_normalise_ignores_capitals_and_punctuation():
    assert normalise("  Hey, Jude! ") == "hey jude"
    assert normalise("Africa") == normalise("africa")


def test_normalise_handles_extra_spaces():
    assert normalise("Red   Hot   Chilli") == "red hot chilli"


def test_sort_key_puts_two_before_ten():
    names = ["Track 10", "Track 2", "Track 1"]
    assert sorted(names, key=sort_key) == ["Track 1", "Track 2", "Track 10"]


def test_sort_key_ignores_case():
    names = ["banana", "Apple", "cherry"]
    assert sorted(names, key=sort_key) == ["Apple", "banana", "cherry"]


def test_cell_pads_short_text():
    assert cell("abc", 6) == "abc   "


def test_cell_cuts_long_text():
    result = cell("abcdefghij", 6)
    assert len(result) == 6
    assert result.endswith("...")


def test_cell_can_align_right():
    assert cell("7", 3, "right") == "  7"


def test_plural_adds_an_s():
    assert plural(1, "song") == "1 song"
    assert plural(2, "song") == "2 songs"
    assert plural(0, "playlist") == "0 playlists"


def test_safe_filename_removes_awkward_characters():
    assert safe_filename("Road Trip!") == "Road_Trip"
    assert safe_filename("a/b\\c") == "a_b_c"


def test_safe_filename_uses_a_fallback_when_empty():
    assert safe_filename("!!!") == "playlists"
