"""Put the program into a known starting state before recording the demo.

Run this once, just before you press record, so the video always starts from
the same three playlists.  It only writes ``data/library.json``; it does not
touch any other file.

    python3 demo/prepare_demo.py          # build the starting library
    python3 demo/prepare_demo.py --reset  # delete it and start empty instead

The library is built with two deliberate details so that later features have
something interesting to show:

* "Africa" by Toto appears in both "Road Trip" and "Chill Vibes", so option 6
  has a real duplicate to find;
* "Workout" holds "Track 10" before "Track 2", so option 8's numeric sorting
  visibly fixes the order.
"""

import argparse
import json
import sys
from pathlib import Path

# Allow `python3 demo/prepare_demo.py` from the project root.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from playlist_sorter.models import Library, Playlist, Song  # noqa: E402


def build_library():
    """Return the library used at the start of the demonstration."""
    return Library(
        [
            Playlist(
                "Road Trip",
                [
                    Song("Bohemian Rhapsody", "Queen", "Rock"),
                    Song("Africa", "Toto", "Rock"),
                    Song("Hotel California", "Eagles", "Rock"),
                ],
            ),
            Playlist(
                "Chill Vibes",
                [
                    # The same song as in Road Trip, on purpose.
                    Song("Africa", "Toto", "Rock"),
                    Song("Sunset", "The Midnight", "Synthwave"),
                ],
            ),
            Playlist(
                "Workout",
                [
                    # Out of order on purpose, to show numeric sorting later.
                    Song("Track 10", "Various", "Electronic"),
                    Song("Track 2", "Various", "Electronic"),
                    Song("Lose Yourself", "Eminem", "Hip Hop"),
                ],
            ),
        ]
    )


def main(argv=None):
    """Write the starting library, or remove it when ``--reset`` is given."""
    parser = argparse.ArgumentParser(description="Prepare the demo starting state.")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="delete the saved data file instead of building the library",
    )
    args = parser.parse_args(argv)

    data_file = PROJECT_ROOT / "data" / "library.json"

    if args.reset:
        for suffix in ("", ".bak"):
            path = data_file.with_suffix(data_file.suffix + suffix)
            if path.exists():
                path.unlink()
        print(f"Removed {data_file} - the program will start with an empty library.")
        return 0

    library = build_library()
    data_file.parent.mkdir(parents=True, exist_ok=True)
    data_file.write_text(
        json.dumps(library.to_dict(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    print(f"Wrote {data_file}")
    print(f"  playlists: {len(library)}  ({', '.join(library.names)})")
    print(f"  songs:     {library.song_count}")
    print(f"  repeats:   {len(library.find_duplicates())}")
    print()
    print("Now start the program with:")
    print("  python3 -m playlist_sorter")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
