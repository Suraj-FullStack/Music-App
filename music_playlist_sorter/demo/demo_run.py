#!/usr/bin/env python3
"""Unattended demonstration runner.

Purpose
-------
The coursework requires a ten-minute recorded presentation of *every* feature.
Recording that live means remembering fourteen keyboard sequences under time
pressure.  This script performs the whole demonstration for you, printing a
narrated, section-by-section transcript that you can either:

* screen-record as-is (it shows real program output, produced by the real
  ``MusicPlaylistApp`` and the real service layer), or
* use as a rehearsal runbook to learn the exact keystrokes.

Usage
-----
    python3 demo/demo_run.py                 # full demo, ~1 minute
    python3 demo/demo_run.py --outdir out    # choose where reports are written
    python3 demo/demo_run.py --pause         # wait for Enter between sections

Everything runs against a *temporary* data file, so your real library is never
modified.
"""

from __future__ import annotations

import argparse
import random
import sys
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from playlist_sorter.app import MusicPlaylistApp  # noqa: E402
from playlist_sorter.auth import LoginManager  # noqa: E402
from playlist_sorter.clock import ManualClock  # noqa: E402
from playlist_sorter.console import ConsoleUI  # noqa: E402
from playlist_sorter.demo_data import seed_service  # noqa: E402
from playlist_sorter.errors import SessionTerminated  # noqa: E402
from playlist_sorter.services import PlaylistService  # noqa: E402
from playlist_sorter.storage import JsonStorage  # noqa: E402

VALID_USER = "user123"
VALID_PASSWORD = "Givemetheykey123"


def banner(title: str, talking_points: list[str]) -> None:
    """Print a section heading plus the points to say out loud."""
    print()
    print("=" * 78)
    print(f" {title}")
    print("=" * 78)
    for point in talking_points:
        print(f"   • {point}")
    print()


def run_feature(
    answers: list[str],
    *,
    service: PlaylistService,
    clock: ManualClock,
    title: str,
    talking_points: list[str],
    pause: bool,
) -> None:
    """Drive the real application through one scripted feature demo.

    Parameters
    ----------
    answers:
        Keystrokes (and Enter presses) fed to the program, exactly as a human
        would type them.  Login credentials and the final sign-out are added
        automatically.
    """
    banner(title, talking_points)
    if pause:
        input("   [press Enter to run this step] ")

    captured: list[str] = []

    def output(text: str) -> None:
        captured.append(text)

    index = {"i": 0}
    scripted = [VALID_USER, VALID_PASSWORD, *answers, "0"]

    def input_fn(prompt: str) -> str:
        if index["i"] >= len(scripted):
            raise EOFError
        value = scripted[index["i"]]
        index["i"] += 1
        return value

    ui = ConsoleUI(output=output, input_fn=input_fn, colour=False)
    app = MusicPlaylistApp(service=service, login=LoginManager(clock=clock), ui=ui)
    app.run()

    # Suppress the login echo and the final goodbye for a tighter transcript.
    body = captured[6:] if len(captured) > 6 else captured
    for line in body:
        if line.startswith("  0.") or line.startswith("  1."):
            continue
        print(line)


def main(argv: list[str] | None = None) -> int:
    """Entry point for the demo runner."""
    parser = argparse.ArgumentParser(description="Narrated demo of the Music Playlist Sorter.")
    parser.add_argument("--outdir", default=None, help="directory for exported reports")
    parser.add_argument("--pause", action="store_true", help="wait for Enter between sections")
    args = parser.parse_args(argv)

    outdir = Path(args.outdir) if args.outdir else Path(tempfile.mkdtemp(prefix="playlist-demo-"))
    outdir.mkdir(parents=True, exist_ok=True)
    data_file = outdir / "demo-library.json"

    clock = ManualClock()
    service = PlaylistService(
        JsonStorage(data_file),
        clock=clock,
        rng=random.Random(2026),
        auto_save=True,
    )
    seed_service(service)

    print("=" * 78)
    print(" MUSIC PLAYLIST SORTER — 10-MINUTE DEMONSTRATION RUNBOOK")
    print("=" * 78)
    print(" Suggested timings:")
    print("   0:00-1:00  login, failed attempts, lock-out")
    print("   1:00-2:30  show library (11), add song (1), change song (2)")
    print("   2:30-4:00  rename, remove playlist, remove song")
    print("   4:00-5:30  duplicate detection (the head-line feature)")
    print("   5:30-7:00  sort playlists, sort songs, shuffle")
    print("   7:00-8:30  import + export, show the file in a text editor")
    print("   8:30-10:00 source-code walk-through + strengths/weaknesses")
    print(f"\n Reports will be written to: {outdir}")
    print(f" Demo data file:            {data_file}")

    # -- 1. Authentication ------------------------------------------------
    banner(
        "SECTION 1 — USER AUTHENTICATION (5%)",
        [
            "Show the hashed-password design: PBKDF2-HMAC-SHA256, 120k iterations.",
            "Two wrong passwords in ONE session: watch the counter fall 3 -> 2 -> 1.",
            "Then the correct password succeeds and resets the counter to 3.",
            "Finally three straight failures lock the account for five minutes.",
        ],
    )
    if args.pause:
        input("   [press Enter to run this step] ")

    print("   >> one continuous session: wrong, wrong, then correct password:")
    run_session(
        service,
        clock,
        [VALID_USER, "wrong-one", VALID_USER, "wrong-two", VALID_USER, VALID_PASSWORD],
        title_lines_only=True,
    )

    print("\n   >> now three consecutive failures (lock-out):")
    script = [VALID_USER, "bad1", VALID_USER, "bad2", VALID_USER, "bad3"]
    lines: list[str] = []
    ui = ConsoleUI(output=lines.append, input_fn=_feeder(script), colour=False)
    MusicPlaylistApp(service=service, login=LoginManager(clock=clock), ui=ui).run()
    for line in lines:
        print(line)
    print("\n   >> the lock expires after 5 minutes, so login works again")
    print("      (clock advanced 5 minutes to avoid waiting in real time):")
    clock.advance(minutes=5)
    run_login_only(service, clock, [VALID_USER, VALID_PASSWORD])

    # -- 2. Show / add / change ------------------------------------------
    run_feature(
        ["11", ""],
        service=service,
        clock=clock,
        title="SECTION 2 — SHOW LIBRARY (option 11)",
        talking_points=["Four playlists, eighteen songs, numbered columns."],
        pause=args.pause,
    )
    run_feature(
        ["1", "Workout", "Lose Yourself", "Eminem", "Hip-Hop", ""],
        service=service,
        clock=clock,
        title="SECTION 3 — ADD A SONG (option 1)",
        talking_points=["Title, singer and genre are all validated and stored."],
        pause=args.pause,
    )
    run_feature(
        ["1", "Workout", "Lose Yourself", "Eminem", "Hip-Hop", ""],
        service=service,
        clock=clock,
        title="SECTION 3b — DUPLICATE SONG IS REJECTED",
        talking_points=["Case- and punctuation-insensitive duplicate guard."],
        pause=args.pause,
    )
    run_feature(
        ["2", "Workout", "Lose Yourself", "Lose Yourself (Soundtrack)", "Eminem", "Soundtrack", ""],
        service=service,
        clock=clock,
        title="SECTION 4 — CHANGE SONG DETAILS (option 2)",
        talking_points=["Blank answer keeps the existing value; song id is preserved."],
        pause=args.pause,
    )

    # -- 3. Rename / remove ----------------------------------------------
    run_feature(
        ["3", "Chill Vibes", "Evening Chill", ""],
        service=service,
        clock=clock,
        title="SECTION 5 — RENAME A PLAYLIST (option 3)",
        talking_points=["Songs move with the playlist; names stay unique."],
        pause=args.pause,
    )
    run_feature(
        ["5", "Road Trip", "Fast Car", ""],
        service=service,
        clock=clock,
        title="SECTION 6 — REMOVE A SONG (option 5)",
        talking_points=["Can select by number, exact title, or 'Title by Singer'."],
        pause=args.pause,
    )
    run_feature(
        ["13", "Scratch Pad", "", "4", "Scratch Pad", "y", ""],
        service=service,
        clock=clock,
        title="SECTION 7 — REMOVE A PLAYLIST AND ALL ITS SONGS (option 4)",
        talking_points=["Confirmation prompt prevents accidental data loss."],
        pause=args.pause,
    )

    # -- 4. Duplicates ----------------------------------------------------
    run_feature(
        ["6", ""],
        service=service,
        clock=clock,
        title="SECTION 8 — FIND DUPLICATED SONGS (option 6)",
        talking_points=[
            "Bohemian Rhapsody and Africa appear in two playlists each.",
            "Output names every playlist and the song's position in it.",
        ],
        pause=args.pause,
    )

    # -- 5. Sorting / shuffling -------------------------------------------
    run_feature(
        ["7", ""],
        service=service,
        clock=clock,
        title="SECTION 9 — SORT PLAYLISTS BY NAME (option 7)",
        talking_points=["Natural sort: 'Mix 2' precedes 'Mix 10'; leading 'The' ignored."],
        pause=args.pause,
    )
    run_feature(
        ["8", "1", ""],
        service=service,
        clock=clock,
        title="SECTION 10 — SORT SONGS IN EACH PLAYLIST (option 8)",
        talking_points=["Track 2 now sorts before Track 10."],
        pause=args.pause,
    )
    run_feature(
        ["9", "2", "Road Trip", ""],
        service=service,
        clock=clock,
        title="SECTION 11 — SHUFFLE STORED SONGS (option 9)",
        talking_points=["Order changes, membership does not; seeded RNG is testable."],
        pause=args.pause,
    )

    # -- 6. Import / export ------------------------------------------------
    sample = PROJECT_ROOT / "samples" / "road_trip.txt"
    run_feature(
        ["12", str(sample), ""],
        service=service,
        clock=clock,
        title="SECTION 12 — IMPORT / DOWNLOAD A PLAYLIST (option 12)",
        talking_points=[
            "Text, CSV and JSON are all supported.",
            "Existing playlists are merged, never overwritten.",
        ],
        pause=args.pause,
    )
    export_path = outdir / "playlists.txt"
    run_feature(
        ["10", "1", "1", str(export_path), ""],
        service=service,
        clock=clock,
        title="SECTION 13 — EXPORT PLAYLISTS TO A FILE (option 10)",
        talking_points=[
            "On-screen preview before writing.",
            "Each playlist section is followed by a 'Playlist: song, song' line.",
        ],
        pause=args.pause,
    )

    print("=" * 78)
    print(" EXPORTED FILE (first 40 lines) — open this live during the recording")
    print("=" * 78)
    if export_path.exists():
        for line in export_path.read_text(encoding="utf-8").splitlines()[:40]:
            print(line)
    print("=" * 78)
    print(" END OF DEMONSTRATION")
    print(" Remember to reflect on strengths (clean layering, atomic saves,")
    print(" 175+ automated tests, friendly errors) and weaknesses (single fixed")
    print(" account per the brief, JSON scaling limits, no audio playback).")
    print("=" * 78)
    return 0


def _feeder(answers: list[str]):
    """Return an ``input`` replacement that replays ``answers`` then EOFs."""
    state = {"i": 0}

    def _input(_prompt: str = "") -> str:
        if state["i"] >= len(answers):
            raise EOFError
        value = answers[state["i"]]
        state["i"] += 1
        return value

    return _input


def run_session(
    service: PlaylistService,
    clock: ManualClock,
    answers: list[str],
    *,
    title_lines_only: bool = False,
) -> None:
    """Run one login screen session and print its output.

    Unlike :func:`run_login_only`, a *successful* login continues into the menu
    loop.  The session therefore ends with an implicit sign-out (``"0"``), so a
    correct-credentials demo shows "Login successful" and then closes cleanly.

    Parameters
    ----------
    answers:
        Credential attempts only; the sign-out keystroke is appended here.
    title_lines_only:
        Drop the repeated logo lines so consecutive attempts read compactly.
    """
    lines: list[str] = []
    scripted = list(answers) + ["0", "0"]
    ui = ConsoleUI(output=lines.append, input_fn=_feeder(scripted), colour=False)
    app = MusicPlaylistApp(service=service, login=LoginManager(clock=clock), ui=ui)
    try:
        app.run()
    except SessionTerminated:
        pass  # scripted input ran out - the rendered lines are all we need

    seen_banner = 0
    for line in lines:
        stripped = line.strip()
        if title_lines_only:
            if stripped in {"MUSIC PLAYLIST SORTER", "Please sign in to continue"}:
                seen_banner += 1
                continue
            if stripped.startswith("===="):
                continue
        if stripped:
            print(line)


def run_login_only(service: PlaylistService, clock: ManualClock, answers: list[str]) -> None:
    """Show just the login screen for the given credential attempts.

    Only the supplied answers are fed to the screen.  A rejected attempt makes
    the screen re-prompt, at which point the scripted answers run out and
    ``SessionTerminated`` ends it - which is exactly the "that attempt failed"
    behaviour we want to display, without adding misleading blank-input errors.
    """
    lines: list[str] = []
    ui = ConsoleUI(output=lines.append, input_fn=_feeder(answers), colour=False)
    app = MusicPlaylistApp(service=service, login=LoginManager(clock=clock), ui=ui)
    try:
        app._login_screen()  # noqa: SLF001 - demo helper deliberately shows one screen
    except SessionTerminated:
        pass  # expected: scripted answers ended after the rejected attempt
    for line in lines:
        if line.strip():
            print(line)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
