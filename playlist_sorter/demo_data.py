"""Realistic demo data used by the ``--demo`` flag and the pytest fixtures.

Keeping this in one module means the recorded demonstration and the automated
tests use exactly the same library, so "it worked in the demo" and "it passed
the test" refer to identical data.

The data is deliberately shaped to exercise the interesting features:

* ``Road Trip`` and ``Late Night Drive`` share two songs → duplicate detection
  has something to find.
* ``Chill Vibes`` contains a title with a number (``Track 2`` / ``Track 10``) so
  natural sorting is visible.
* Playlist creation order is *not* alphabetical (``Road Trip`` first, then
  ``Chill Vibes``, then ``Late Night Drive``) so "sort playlists" visibly
  changes the screen.
"""

from __future__ import annotations

from .errors import ValidationError
from .models import Playlist, Song
from .services import PlaylistService

#: Specification playlist used by the demo and by the import sample.
DEMO_PLAYLISTS: tuple[tuple[str, tuple[tuple[str, str, str], ...]], ...] = (
    (
        "Road Trip",
        (
            ("Bohemian Rhapsody", "Queen", "Rock"),
            ("Hotel California", "Eagles", "Rock"),
            ("Fast Car", "Tracy Chapman", "Folk"),
            ("Africa", "Toto", "Rock"),
            ("Mr. Blue Sky", "Electric Light Orchestra", "Rock"),
        ),
    ),
    (
        "Chill Vibes",
        (
            ("Sunset Lover", "Petit Biscuit", "Electronic"),
            ("Track 2", "Demo Artist", "Ambient"),
            ("Track 10", "Demo Artist", "Ambient"),
            ("Weightless", "Marconi Union", "Ambient"),
        ),
    ),
    (
        "Late Night Drive",
        (
            ("Nightcall", "Kavinsky", "Synthwave"),
            ("Bohemian Rhapsody", "Queen", "Rock"),
            ("Midnight City", "M83", "Synthwave"),
            ("Blinding Lights", "The Weeknd", "Pop"),
            ("Africa", "Toto", "Rock"),
        ),
    ),
    (
        "Workout",
        (
            ("Stronger", "Kanye West", "Hip-Hop"),
            ("Till I Collapse", "Eminem", "Hip-Hop"),
            ("Eye of the Tiger", "Survivor", "Rock"),
            ("POWER", "Kanye West", "Hip-Hop"),
        ),
    ),
)


def build_demo_playlists() -> list[Playlist]:
    """Construct fresh :class:`Playlist` objects for the demo library."""
    return [
        Playlist(
            name=name,
            songs=[Song(name=title, singer=singer, genre=genre) for title, singer, genre in songs],
        )
        for name, songs in DEMO_PLAYLISTS
    ]


def populate_demo_library(service: PlaylistService) -> list[str]:
    """Add the demo playlists to ``service`` without destroying existing data.

    Returns
    -------
    list[str]
        Names of the playlists that were created (empty when they all existed).
    """
    created: list[str] = []
    for playlist in build_demo_playlists():
        if service.library.has_playlist(playlist.name):
            continue
        target = service.library.create_playlist(playlist.name)
        for song in playlist:
            try:
                target.add_song(
                    Song(name=song.name, singer=song.singer, genre=song.genre)
                )
            except ValidationError:
                # Demo data should never fail, but a duplicate is harmless.
                continue
        created.append(target.name)
    if created:
        service.save()
    return created


def seed_service(service: PlaylistService) -> PlaylistService:
    """Populate ``service`` with the demo library and return it."""
    populate_demo_library(service)
    return service
