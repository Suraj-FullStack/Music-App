"""Shared pytest fixtures for the Music Playlist Sorter test suite.

The suite is intentionally layered so each concern is verified on its own:

* ``tests/test_utils.py``       - pure helpers (normalisation, natural sort)
* ``tests/test_models.py``      - domain invariants (duplicates, validation)
* ``tests/test_auth.py``        - credentials, attempt counting, lock-out
* ``tests/test_storage.py``     - round-trip, atomic write, corruption recovery
* ``tests/test_import_export.py`` - parsing (all 3 formats) + readable export
* ``tests/test_services.py``    - one test class per specification feature
* ``tests/test_app_flows.py``   - end-to-end console flows via scripted input
* ``tests/test_cli.py``         - ``python -m playlist_sorter`` smoke tests

Fixtures here give every test a deterministic clock, a seeded RNG and an
isolated data file, so the suite never touches ``data/library.json`` and can be
run repeatedly with identical results.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

# Make the package importable when pytest is invoked from the project root
# without installing it (``python -m pytest`` from ``music_playlist_sorter/``).
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from playlist_sorter.clock import ManualClock  # noqa: E402
from playlist_sorter.demo_data import seed_service  # noqa: E402
from playlist_sorter.services import PlaylistService  # noqa: E402
from playlist_sorter.storage import JsonStorage, MemoryStorage  # noqa: E402


@pytest.fixture()
def clock() -> ManualClock:
    """Deterministic clock frozen at 2026-01-01 09:00 UTC."""
    return ManualClock()


@pytest.fixture()
def empty_service(clock: ManualClock) -> PlaylistService:
    """A service with no playlists and no file I/O."""
    return PlaylistService(
        MemoryStorage(), clock=clock, rng=__import__("random").Random(7), auto_save=False
    )


@pytest.fixture()
def demo_service(clock: ManualClock) -> PlaylistService:
    """A service pre-loaded with the documented demo library.

    Contains 4 playlists / 18 songs and exactly 2 duplicated titles
    (``Bohemian Rhapsody`` and ``Africa`` in Road Trip + Late Night Drive).
    """
    service = PlaylistService(
        MemoryStorage(), clock=clock, rng=__import__("random").Random(7), auto_save=False
    )
    seed_service(service)
    return service


@pytest.fixture()
def data_file(tmp_path: Path) -> Path:
    """Path to a temporary JSON data file inside pytest's ``tmp_path``."""
    return tmp_path / "library.json"


@pytest.fixture()
def file_service(data_file: Path, clock: ManualClock) -> PlaylistService:
    """A service backed by a real JSON file in ``tmp_path``."""
    return PlaylistService(
        JsonStorage(data_file),
        clock=clock,
        rng=__import__("random").Random(11),
        auto_save=True,
    )


@pytest.fixture()
def sample_text_file(tmp_path: Path) -> Path:
    """Write the documented text format to a temp file and return its path."""
    content = (
        "# Sample playlist file\n"
        "Playlist: Imported Road Trip\n"
        "Bohemian Rhapsody | Queen | Rock\n"
        "Hotel California | Eagles | Rock\n"
        "\n"
        "Playlist: Imported Chill\n"
        "Weightless | Marconi Union | Ambient\n"
        "Sunset Lover | Petit Biscuit | Electronic\n"
    )
    path = tmp_path / "sample.txt"
    path.write_text(content, encoding="utf-8")
    return path
