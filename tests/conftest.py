"""Shared helpers for the tests.

The tests import the ``playlist_sorter`` package from the project folder, so
this file makes sure Python can find it however pytest was started.
"""

import sys
from pathlib import Path

import pytest

# Put the project folder (the one that contains the playlist_sorter package)
# at the front of the import path.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from playlist_sorter.models import Library, Playlist, Song  # noqa: E402


@pytest.fixture
def library():
    """An empty library that each test can fill however it likes."""
    return Library()


@pytest.fixture
def sample_library():
    """A library with two playlists and one song that appears in both."""
    road_trip = Playlist("Road Trip", [
        Song("Bohemian Rhapsody", "Queen", "Rock"),
        Song("Africa", "Toto", "Rock"),
    ])
    chill = Playlist("Chill Vibes", [
        Song("Africa", "Toto", "Rock"),
        Song("Sunset", "The Midnight", "Synthwave"),
    ])
    return Library([road_trip, chill])
