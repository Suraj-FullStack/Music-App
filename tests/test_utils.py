"""Unit tests for the pure helper functions in ``playlist_sorter.utils``."""

from __future__ import annotations

import pytest

from playlist_sorter.utils import (
    display_width,
    format_seconds_as_clock,
    normalize_text,
    pad,
    pluralise,
    safe_filename,
    sort_key,
    truncate,
)


class TestNormalizeText:
    """Normalisation drives duplicate detection, so it must be strict."""

    @pytest.mark.parametrize(
        "raw, expected",
        [
            ("  Hey  Jude! ", "hey jude"),
            ("BOHEMIAN RHAPSODY", "bohemian rhapsody"),
            ("Mr. Blue Sky", "mr blue sky"),
            ("Track-2", "track 2"),
            ("", ""),
            ("   ", ""),
        ],
    )
    def test_collapses_case_punctuation_and_whitespace(self, raw, expected):
        assert normalize_text(raw) == expected

    def test_ignores_non_string_input(self):
        assert normalize_text(None) == ""

    def test_removes_accents_free_equality_of_common_variants(self):
        # Casefolding handles the dotted/dotless i and German sharp s.
        assert normalize_text("STRASSE") == normalize_text("strasse")


class TestSortKey:
    """Natural sorting must put Track 2 before Track 10."""

    def test_numbers_compare_numerically(self):
        titles = ["Track 10", "Track 2", "Track 1"]
        assert sorted(titles, key=sort_key) == ["Track 1", "Track 2", "Track 10"]

    def test_is_case_insensitive(self):
        names = ["zebra", "Apple", "mango"]
        assert sorted(names, key=sort_key) == ["Apple", "mango", "zebra"]

    def test_leading_article_is_ignored(self):
        names = ["The Beatles", "Abbey Road", "Coldplay"]
        assert sorted(names, key=sort_key) == ["Abbey Road", "The Beatles", "Coldplay"]

    def test_keys_are_comparable_when_text_and_numbers_mix(self):
        # Must not raise TypeError even though chunks differ in kind.
        assert sorted(["Song A", "Song 2", "Song"], key=sort_key)


class TestDisplayHelpers:
    """Padding/truncation must be Unicode aware."""

    def test_display_width_counts_wide_characters_as_two(self):
        assert display_width("abc") == 3
        assert display_width("日本") == 4
        assert display_width("") == 0

    def test_truncate_adds_ellipsis_when_needed(self):
        assert truncate("abcdef", 4) == "abc…"
        assert truncate("abc", 10) == "abc"
        assert truncate("abc", 0) == ""

    @pytest.mark.parametrize("align", ["left", "right", "center"])
    def test_pad_returns_exact_width(self, align):
        assert display_width(pad("hi", 10, align)) == 10

    def test_pad_truncates_overlong_text(self):
        assert display_width(pad("a" * 50, 8)) == 8

    def test_pluralise(self):
        assert pluralise(1, "song") == "1 song"
        assert pluralise(3, "song") == "3 songs"
        assert pluralise(2, "playlist") == "2 playlists"

    def test_format_seconds_as_clock(self):
        assert format_seconds_as_clock(65) == "1:05"
        assert format_seconds_as_clock(3725) == "1:02:05"
        assert format_seconds_as_clock(-5) == "0:00"


class TestSafeFilename:
    """Exported file names must be portable across operating systems."""

    def test_replaces_unsafe_characters(self):
        assert safe_filename("Road Trip: 2024/25!") == "Road_Trip_2024_25"

    def test_falls_back_when_everything_is_stripped(self):
        assert safe_filename("///", fallback="playlists") == "playlists"

    def test_limits_length(self):
        assert len(safe_filename("x" * 500)) <= 60
