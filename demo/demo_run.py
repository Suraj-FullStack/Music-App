#!/usr/bin/env python3
"""Run a narrated demonstration of the whole program, hands-free.

The coursework needs a short recorded walk-through of every feature.  Typing
thirteen menu choices live, on camera, is easy to get wrong, so this script
does the typing for you: it feeds answers to the real application and prints
what the program shows, section by section.

    python3 demo/demo_run.py            # run the whole demo
    python3 demo/demo_run.py --pause    # stop between sections
    python3 demo/demo_run.py --keep     # keep the files it writes

Everything uses a temporary folder, so your real data file is never touched.
"""

import argparse
import sys
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from playlist_sorter.app import MusicPlaylistApp  # noqa: E402
from playlist_sorter.auth import Login  # noqa: E402
from playlist_sorter.errors import SessionTerminated  # noqa: E402
from playlist_sorter.models import Library, Song  # noqa: E402
from playlist_sorter.storage import JsonStorage  # noqa: E402
from playlist_sorter.ui import Console  # noqa: E402

USERNAME = "user123"
PASSWORD = "Givemetheykey123"

# A small library to demonstrate with.  "Africa" is in two playlists on
# purpose, so the duplicate report has something to find.
DEMO = {
    "Road Trip": [
        ("Bohemian Rhapsody", "Queen", "Rock"),
        ("Africa", "Toto", "Rock"),
        ("Fast Car", "Tracy Chapman", "Folk"),
        ("Hotel California", "Eagles", "Rock"),
    ],
    "Chill Vibes": [
        ("Sunset", "The Midnight", "Synthwave"),
        ("Africa", "Toto", "Rock"),
        ("Track 10", "Demo Artist", "Electronic"),
        ("Track 2", "Demo Artist", "Electronic"),
    ],
    "Workout": [
        ("Stronger", "Kanye West", "Hip-Hop"),
        ("Lose Yourself", "Eminem", "Hip-Hop"),
    ],
}


def print_heading(title, points):
    """Print a section heading and the things to say out loud while it runs."""
    print()
    print("=" * 78)
    print(f" {title}")
    print("=" * 78)
    for point in points:
        print(f"   - {point}")
    print()


def feed(answers):
    """Return an input function that hands back ``answers`` one at a time."""
    remaining = list(answers)

    def read(prompt=""):
        if not remaining:
            raise EOFError
        return remaining.pop(0)

    return read


def run_step(answers, *, library, storage, title, points, pause, login=None):
    """Run one scripted menu session and print the program's output.

    The login answers are supplied automatically, so ``answers`` only needs to
    hold the menu choices.  Pass ``login`` to show a failed attempt first.
    """
    print_heading(title, points)
    if pause:
        input("   [press Enter to run this step] ")

    login_answers = login or [USERNAME, PASSWORD]
    printed = []
    ui = Console(
        output=printed.append,
        input_fn=feed(login_answers + answers + ["0"]),
        colour=False,
    )
    app = MusicPlaylistApp(library=library, storage=storage, login=Login(), ui=ui)
    try:
        app.run()
    except SessionTerminated:
        pass

    for line in printed:
        print(line)


def build_demo_library():
    """Create the demo library described by ``DEMO``."""
    library = Library()
    for name, songs in DEMO.items():
        playlist = library.create(name)
        for song_name, singer, genre in songs:
            playlist.add_song(Song(song_name, singer, genre))
    return library


def main(argv=None):
    parser = argparse.ArgumentParser(description="Narrated demo of the Music Playlist Sorter.")
    parser.add_argument("--pause", action="store_true", help="wait for Enter between sections")
    parser.add_argument("--keep", action="store_true", help="keep the demo files")
    args = parser.parse_args(argv)

    folder = Path(tempfile.mkdtemp(prefix="playlist-demo-"))
    storage = JsonStorage(folder / "library.json")
    library = build_demo_library()

    print("=" * 78)
    print(" MUSIC PLAYLIST SORTER - DEMONSTRATION")
    print("=" * 78)
    print(f" Demo folder: {folder}")
    print(" Suggested timing:")
    print("   0:00-1:00   login, a wrong password, the three-attempt lock")
    print("   1:00-3:00   show the library, add a song, change a song")
    print("   3:00-4:30   rename a playlist, remove a song, remove a playlist")
    print("   4:30-6:00   find duplicated songs (option 6)")
    print("   6:00-7:30   sort playlists, sort songs, shuffle")
    print("   7:30-9:00   import a file, export a report and open it")
    print("   9:00-10:00  walk through the source code")

    # 1. Login, with a wrong password first.
    run_step(
        ["11"],
        library=library, storage=storage, pause=args.pause,
        login=[USERNAME, "wrong-password", USERNAME, PASSWORD],
        title="1. LOGIN AND THE LIBRARY",
        points=[
            "The program asks for a username and a password.",
            "One wrong password is rejected, and the user is asked again.",
            "The correct password then signs the user in.",
            "Option 11 shows every playlist and song.",
        ],
    )

    # 2. The lock-out.
    print_heading(
        "2. TOO MANY FAILED ATTEMPTS",
        ["Three failures in a row lock the account for five minutes."],
    )
    if args.pause:
        input("   [press Enter to run this step] ")
    printed = []
    app = MusicPlaylistApp(
        library=library,
        storage=storage,
        login=Login(),
        ui=Console(
            output=printed.append,
            input_fn=feed([USERNAME, "bad1", USERNAME, "bad2", USERNAME, "bad3"]),
            colour=False,
        ),
    )
    try:
        app.run()
    except SessionTerminated:
        pass
    for line in printed:
        print(line)

    # 3. Add and change songs.
    run_step(
        ["1", "Road Trip", "Mr. Blue Sky", "Electric Light Orchestra", "Rock",
         "2", "1", "3", "", "", "Glam Rock"],
        library=library, storage=storage, pause=args.pause,
        title="3. ADD A SONG (1) AND CHANGE A SONG (2)",
        points=[
            "Option 1 adds a song with its name, singer and genre.",
            "Option 2 changes the details; pressing Enter keeps a value.",
        ],
    )

    # 4. Rename and remove.
    run_step(
        ["3", "Workout", "Gym", "5", "2", "1", "4", "2", "y"],
        library=library, storage=storage, pause=args.pause,
        title="4. RENAME A PLAYLIST (3), REMOVE A SONG (5), REMOVE A PLAYLIST (4)",
        points=[
            "Option 3 renames a playlist and keeps its songs.",
            "Option 5 removes one song, by number or by name.",
            "Option 4 removes a playlist and everything in it, after asking to confirm.",
        ],
    )

    # 5. Duplicates.
    run_step(
        ["6"],
        library=library, storage=storage, pause=args.pause,
        title="5. DUPLICATED SONGS (6)",
        points=[
            "'Africa' appears in two playlists.",
            "The report shows the song once, with every playlist and song number where it appears.",
        ],
    )

    # 6. Sorting and shuffling.
    run_step(
        ["7", "8", "1", "9", "1"],
        library=library, storage=storage, pause=args.pause,
        title="6. SORT PLAYLISTS (7), SORT SONGS (8), SHUFFLE (9)",
        points=[
            "Option 7 sorts the playlists A-Z.",
            "Option 8 sorts the songs by name. Look at 'Track 2' before 'Track 10'.",
            "Option 9 shuffles the stored song order.",
        ],
    )

    # 7. Import and export.
    sample = PROJECT_ROOT / "samples" / "road_trip.txt"
    report = folder / "report.txt"
    run_step(
        ["12", str(sample), "10", "1", "1", str(report)],
        library=library, storage=storage, pause=args.pause,
        title="7. IMPORT (12) AND EXPORT (10)",
        points=[
            "Option 12 reads a playlist file from disk.",
            "Option 10 writes a readable report; the preview is shown on screen first.",
        ],
    )

    print()
    print("=" * 78)
    print(" THE EXPORTED REPORT")
    print("=" * 78)
    print(report.read_text(encoding="utf-8"))

    if args.keep:
        print(f" The demo folder was kept at: {folder}")
    print("\n Demo finished.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
