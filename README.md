# Music Playlist Sorter — Console Edition

A **console application written in Python** for managing music playlists. You sign in, then
use a numbered menu to add, edit and remove songs, rename and delete playlists, find songs
that appear in more than one playlist, sort and shuffle, and download (import) or export
playlist files.

It is written to the coursework brief: the required operations, authentication with a
three-attempt lock-out, object-oriented design, documented source code and an automated
test suite.

| | |
|---|---|
| **Project name** | Music Playlist Sorter (package `playlist_sorter`) |
| **Version** | 1.0.0 |
| **Language** | Python 3.10+ (standard library only at run time) |
| **Interface** | Console / terminal — text in, text out |
| **Automated tests** | 265 tests, 100% coverage (pytest + pytest-cov) |
| **Data storage** | One JSON file, `data/library.json` (plus `data/library.json.bak`) |
| **Repository** | <https://github.com/Suraj-FullStack/Music-App> (branch `main`) |
| **Status** | Complete — runs from the terminal on Windows, macOS and Linux |

---

## Contents

1. [Project goals](#1-project-goals)
2. [Completed features](#2-completed-features)
3. [What "console-based" means](#3-what-console-based-means)
4. [What you need installed](#4-what-you-need-installed)
5. [Setting up on your device](#5-setting-up-on-your-device)
6. [Running the program](#6-running-the-program)
7. [Functional entry points](#7-functional-entry-points)
8. [Logging in](#8-logging-in)
9. [A sample session](#9-a-sample-session)
10. [Data models and storage](#10-data-models-and-storage)
11. [How the code is organised](#11-how-the-code-is-organised)
12. [Automated tests](#12-automated-tests)
13. [Troubleshooting](#13-troubleshooting)
14. [Features not yet implemented](#14-features-not-yet-implemented)
15. [Recommended next steps](#15-recommended-next-steps)

---

## 1. Project goals

The brief asks for a console-based program that stores playlists and songs, and provides a
set of named operations on them. The goals of this submission are:

* **everything in the brief works** — every required operation is present, in the brief's
  own order, and none of them crashes on bad input;
* **a proper object-oriented design** — the data and the rules live in classes (`Song`,
  `Playlist`, `Library`), the user interface lives somewhere else, and each module has one
  job;
* **authentication that behaves as specified** — a wrong password asks again, three
  failures lock the account for five minutes, and the password is never stored in plain
  text;
* **source code that is documented** — every module, class, function and method has a
  docstring explaining what it does and what its parameters are;
* **automated testing** — well over the required five features are covered by
  `pytest` tests that run without a keyboard or a real terminal.

---

## 2. Completed features

| # | Feature | Where |
|---|---|---|
| 1 | Log in as `user123`; wrong details re-prompt; 3 failures → 5-minute lock; saved lock survives a restart | `auth.py`, `app.py` |
| 2 | Add a song (name, singer, genre) to a playlist | `app.py` option 1, `Playlist.add_song` |
| 3 | Change a song's details (name, singer, genre) keeping its place in the playlist | `app.py` option 2, `Playlist.replace_song` |
| 4 | Rename a playlist (refuses a name that is already used) | `app.py` option 3, `Library.rename` |
| 5 | Remove a playlist **and all of its songs** (asks for confirmation first) | `app.py` option 4, `Library.remove` |
| 6 | Remove a song from a playlist | `app.py` option 5, `Playlist.remove` |
| 7 | Find duplicated songs across playlists — lists every playlist that contains each repeated song | `app.py` option 6, `Library.find_duplicates` |
| 8 | Sort playlists by name, A–Z | `app.py` option 7, `Library.sort_by_name` |
| 9 | Sort the songs in a playlist by name, A–Z (natural order: "Track 2" before "Track 10") | `app.py` option 8, `Playlist.sort_by_name` |
| 10 | Shuffle the stored songs, with a visible change of order | `app.py` option 9, `Playlist.shuffle` |
| 11 | Export playlists and songs to a readable text file — each playlist gets a table, then one summary line `Playlist name: song, song, song` | `app.py` option 10, `fileio.export_library` |
| 12 | A numbered menu that loops until the user signs out | `app.menu_loop` |
| 13 | Download (import) a playlist from a text, CSV or JSON file | `app.py` option 12, `fileio.read_playlist_file` |
| 14 | Show all playlists and songs, with totals | `app.py` option 11 |
| 15 | Create an empty playlist | `app.py` option 13 |
| 16 | Automated tests for far more than the required five features | `tests/` |
| 17 | A narrated demonstration runner | `demo/demo_run.py` |

---

## 3. What "console-based" means

**A console-based program has no windows, no buttons and no mouse.** It runs inside a text
terminal, and you talk to it in two ways only:

* **it prints text** to the screen, one line at a time;
* **you type text** and press **Enter**.

So instead of clicking "Add song", you type `1` and press Enter. Instead of typing into a
text box, you answer the question the program asks. That is the whole interface.

```
  Option (1-13, 0 to sign out): 1        <- you type 1 and press Enter
  New playlist name: Road Trip           <- the program asks, you answer
  Song name: Africa
  Singer name: Toto
  Genre [Unknown]: Rock

  [OK] Added 'Africa' by Toto to 'Road Trip'.
```

Text interfaces are also easy to test automatically: text goes in, text comes out. That is
exactly how the 265 tests in this project work.

### Opening a terminal

| System | How to open a terminal |
|---|---|
| **Windows** | Press `Win`, type `cmd`, press Enter (or search `PowerShell`) |
| **macOS** | `Cmd + Space`, type `Terminal`, press Enter |
| **Linux** | `Ctrl + Alt + T`, or search "Terminal" |

Everything below is typed into that window.

---

## 4. What you need installed

**Python 3.10 or newer.** That is all you need to *run* the program — it imports nothing
outside the standard library, so no `pip install` is required.

`pytest` (and optionally `pytest-cov`) is only needed to run the test suite.

Check your version:

```bash
python3 --version      # macOS / Linux
python --version       # Windows
```

You should see `Python 3.10` or higher. If not, install it from
<https://www.python.org/downloads/>.

> **Windows:** on the first installer screen, tick **"Add python.exe to PATH"**. If you
> missed it, re-run the installer and choose *Modify*.

---

## 5. Setting up on your device

### Step 1 — get the code

**With git:**

```bash
git clone https://github.com/Suraj-FullStack/Music-App.git
cd Music-App
```

**Or download the ZIP:** on the GitHub page click **Code → Download ZIP**, extract it, then
open a terminal inside that folder.

Check you are in the right place — you should see `playlist_sorter` and `tests`:

```bash
ls      # macOS / Linux
dir     # Windows
```

### Step 2 — (optional) create a virtual environment

This keeps the project's packages separate from the rest of your machine.

**macOS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

**Windows (Command Prompt)**

```bat
python -m venv .venv
.venv\Scripts\activate
```

**Windows (PowerShell)**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

Your prompt now starts with `(.venv)`, which means it worked.

If PowerShell complains that *"running scripts is disabled"*, run this once and try again:

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

### Step 3 — (optional) install the test tool

Only needed for the tests. The program itself needs nothing.

```bash
pip install -r requirements-dev.txt
```

### Step 4 — check everything works

```bash
python3 -m pytest -q
```

You should see:

```
265 passed in 0.98s
```

> On Windows use `python -m pytest -q` if `python3` is not recognised.

If the tests pass, the program is ready to run.

---

## 6. Running the program

From the project folder (the one containing `playlist_sorter/`):

```bash
python3 -m playlist_sorter
```

On Windows, if `python3` is not found:

```bat
python -m playlist_sorter
```

### Options

| Command | What it does |
|---|---|
| `python3 -m playlist_sorter` | Normal run, saving to `data/library.json` |
| `python3 -m playlist_sorter --no-colour` | No colours — **use this when recording your demo** |
| `python3 -m playlist_sorter --data my-lib.json` | Use a different data file (the lock file follows it) |
| `python3 -m playlist_sorter --help` | List the options |
| `python3 demo/demo_run.py` | Runs the whole demonstration for you, with narration |

The project is also installable as a normal Python package (`pip install .`), which adds a
`playlist-sorter` command that starts the same `main()` function.

### A ready-made library for the demo

The quickest way to show the program working is to import the sample file:

```
Option (1-13, 0 to sign out): 12
File path: samples/road_trip.txt
```

That gives you **2 playlists with 9 songs** in a single step, so options 7, 8, 9 and 10
all have something to work on immediately.

Now import the second sample file, which contains a song that is already in the first:

```
Option (1-13, 0 to sign out): 12
File path: samples/chill_vibes.csv
```

You now have **4 playlists with 17 songs**, and option 6 finds **1 repeated song**
(*Africa* by Toto, in both *Road Trip* and *Chill Vibes*) — so the duplicate report has
something real to show.

---

## 7. Functional entry points

### 7.1 Command line

`python3 -m playlist_sorter` runs `playlist_sorter.app.main`.

| Argument | Default | Meaning |
|---|---|---|
| `--data PATH` | `data/library.json` | Where the library is saved and loaded from |
| `--no-colour` (also `--no-color`) | off | Turn colour off |
| `-h`, `--help` | — | Print the options and exit |

Exit codes: `0` signed out normally (or the lock-out message was shown), `1` the login
screen refused to sign in, `2` the data file could not be loaded.

The lock file is always `lock.txt` **beside** the data file, so the default run uses
`data/lock.txt` and `--data my-lib.json` uses `my-lib.json`'s folder.

### 7.2 The menu

Options **1–10 are the ten operations from the brief, in the brief's own order**, so the
screen can be checked against the task sheet line by line.

| Option | Feature | Inputs asked for |
|---:|---|---|
| 1 | Add a song to a playlist | playlist (name or number); song name; singer; genre (default `Unknown`); if no playlist exists yet, a new playlist name |
| 2 | Change song details | playlist; song (number, name, or `name by singer`); new name / singer / genre — press Enter to keep a value |
| 3 | Rename a playlist | playlist; new name |
| 4 | Remove a playlist and all of its songs | playlist; `y`/`n` confirmation (default `n`) |
| 5 | Remove a song from a playlist | playlist; song |
| 6 | Find duplicated songs across playlists | nothing — prints each repeated song with every `playlist '…', song N` it appears in, then the list of affected playlists |
| 7 | Sort playlists by name (A–Z) | nothing |
| 8 | Sort songs in each playlist by name (A–Z) | `All playlists` or `One playlist` (+ playlist) |
| 9 | Shuffle stored songs in each playlist | `All playlists` or `One playlist` (+ playlist) |
| 10 | Export playlists and songs to a file | `All playlists` or `One playlist`; format (`.txt`, `.csv`, `.json`); output path (default `exports/<stem><ext>`) |
| 11 | Show all playlists and songs | nothing |
| 12 | Import (download) a playlist from a file | file path (e.g. `samples/road_trip.txt`) |
| 13 | Create an empty playlist | new playlist name |
| 0 | Sign out | — (`q`, `quit` and `exit` also sign out) |

### 7.3 Menu conventions

* **Type a number instead of a name.** When it lists the playlists, typing `2` picks the
  second one.
* **Choose a song three ways:** by number (`2`), by name (`Africa`), or as
  `Africa by Toto` when two artists have covered the same song.
* **Press Enter to keep a value** when editing a song, or to accept a default.
* **Mistakes are safe.** A typo prints a message and asks again; it never crashes or loses
  data.
* **Import never overwrites.** An imported playlist whose name already exists is merged
  into the existing one and songs already present are skipped, with a count of each.

### 7.4 The exported file

Option 10 writes a file meant to be read by a person: a table per playlist, then a
one-line summary per playlist, as the brief asks ("each line in the file should have the
playlist name followed by the list of songs"):

```
==========================================================================
 MUSIC PLAYLIST SORTER - PLAYLIST EXPORT
==========================================================================
 Generated : 2026-12-09 04:42:31
 Playlists : 1
 Songs     : 2

--------------------------------------------------------------------------
 PLAYLIST 1/1: Road Trip
 2 songs
--------------------------------------------------------------------------
    #  SONG                            SINGER                GENRE
  -----------------------------------------------------------------------
    1  Bohemian Rhapsody               Queen                 Rock
    2  Africa                          Toto                  Rock

==========================================================================
 SUMMARY - one line per playlist
==========================================================================
Road Trip: Bohemian Rhapsody, Africa
==========================================================================
```

### 7.5 Import file formats

Option 12 accepts three formats, recognised by the file extension:

* **`.txt`** — `Playlist name: Song One, Song Two` on each line, or a heading line followed
  by `Song name | Singer | Genre` rows;
* **`.csv`** — `Playlist, Song, Singer, Genre` rows, with a header row;
* **`.json`** — the same structure the program saves (`{"playlists": [...]}`).

Ready-made examples are in `samples/`:

| File | Contents |
|---|---|
| `samples/road_trip.txt` | 2 playlists, 9 songs (Road Trip, Coastal Drive) |
| `samples/chill_vibes.csv` | 2 playlists, 8 songs (Chill Vibes, Late Night Drive) |
| `samples/workout.json` | 2 playlists, 8 songs (Workout, Focus) |

---

## 8. Logging in

The brief fixes one account:

| Username | Password |
|---|---|
| `user123` | `Givemetheykey123` |

* The username is **case-sensitive**, and a wrong username or password prints a message
  and asks again.
* After **three** failed attempts the account is **locked for five minutes**. The program
  says so and stops, exactly as the brief allows for.
* The password is never written in the source code. Only its SHA-256 **hash** is stored
  (see `playlist_sorter/auth.py`), and the hash of what you type is compared with it.
* The lock end time is saved in `data/lock.txt`, so closing and reopening the program
  during the five minutes does not hand back a fresh set of three attempts. The lock still
  ends by itself when its time is up.
* On a real terminal the password is **not shown** as you type.

---

## 9. A sample session

```
  Username: user123
  Password:                  <- nothing appears while typing

  [OK] Welcome, user123.

==========================================================================
  MUSIC PLAYLIST SORTER  (console edition)
==========================================================================
  Signed in as user123   playlists: 3 | songs: 8 | repeated songs: 1
==========================================================================
    1. Add a song to a playlist
    2. Change song details (name, singer, genre)
    ...
   13. Create an empty playlist
    0. Sign out
--------------------------------------------------------------------------
  Option (1-13, 0 to sign out): 6

-- Duplicated songs ------------------------------------------------------
  [!] Found 1 repeated song.

  Africa by Toto
      playlist 'Road Trip', song 2
      playlist 'Chill Vibes', song 1

  Playlists containing a repeated song: Road Trip, Chill Vibes

  Option (1-13, 0 to sign out): 0
  Signed out. Goodbye!
```

---

## 10. Data models and storage

### 10.1 Classes

| Class | Module | What it holds | Main methods |
|---|---|---|---|
| `Song` | `models.py` | `name`, `singer`, `genre`, `song_id` | `key`, `matches`, `describe`, `to_dict`, `from_dict` |
| `Playlist` | `models.py` | `name`, `created`, `updated`, a list of `Song` | `add_song`, `find`, `index_of`, `remove`, `replace_song`, `sort_by_name`, `shuffle`, `rename` |
| `Duplicate` | `models.py` | one song that appears more than once, and where | `places`, `playlists` |
| `Library` | `models.py` | a dictionary of playlists keyed by lower-case name | `create`, `rename`, `remove`, `sort_by_name`, `find_duplicates`, `to_dict`, `from_dict` |
| `Login` | `auth.py` | failed attempts, lock end time | `attempt`, `seconds_locked`, `sign_out` |
| `JsonStorage` | `storage.py` | the path of the data file | `load`, `save` |
| `Console` | `ui.py` | where text goes, where answers come from | `ask`, `ask_text`, `ask_yes_no`, `choose`, `show_playlist`, … |
| `MusicPlaylistApp` | `app.py` | the library, storage, login and screen | `run`, `login_screen`, `menu_loop`, one method per option |

Rules that live in the model, not in the menu:

* two songs are the same if `normalise(name)` and `normalise(singer)` both match, where
  `normalise` trims, collapses spaces and lower-cases;
* `Playlist.add_song` refuses a duplicate; `Playlist.replace_song` refuses an edit that
  would create a duplicate, so editing a song can never do it;
* playlist names are unique, compared lower-case, and names are limited in length;
* sorting uses a natural key, so "Track 2" comes before "Track 10".

### 10.2 The data file

The library is stored in **`data/library.json`**, created the first time you change
something. It is deliberately readable:

```json
{
  "playlists": [
    {
      "name": "Road Trip",
      "created": "2026-12-09 04:42:31",
      "updated": "2026-12-09 04:42:31",
      "songs": [
        {
          "name": "Africa",
          "singer": "Toto",
          "genre": "Rock",
          "song_id": "3f9a1c7d"
        }
      ]
    }
  ]
}
```

Storage safeguards:

* the file is written to a temporary file first and then swapped in (`Path.replace`), so a
  crash cannot leave half a library behind;
* the previous version is kept as `data/library.json.bak`;
* if the file is ever damaged it is renamed to `data/library.json.broken` rather than
  deleted, and the program starts with an empty library and says so;
* an unreadable or unwritable file raises `FileError`, which the menu prints as a message
  instead of crashing;
* the lock is stored separately in `data/lock.txt` as an ISO timestamp.

To start again, delete `data/library.json` (and `data/lock.txt` if you are locked out and
do not want to wait).

### 10.3 Errors

`errors.py` defines the exceptions the program raises on purpose, so the menu can catch
them in one place:

| Exception | Raised when |
|---|---|
| `PlaylistError` | base class for all of them |
| `ValidationError` | bad input: empty name, duplicate song, name too long, no playlists |
| `NotFoundError` | a playlist, song or file that does not exist |
| `FileError` | a file could not be read or written |
| `AuthError` | wrong username or password, account locked |
| `SessionTerminated` | the user cancelled at a prompt |

---

## 11. How the code is organised

```
Music-App/
├── playlist_sorter/          # the program (2,031 lines)
│   ├── __init__.py           # what the package provides
│   ├── __main__.py           # lets you run `python -m playlist_sorter`
│   ├── app.py                # login screen and the numbered menu
│   ├── auth.py               # password checking and the lock-out
│   ├── models.py             # Song, Playlist, Library — the data and the rules
│   ├── storage.py            # saving to and loading from JSON
│   ├── fileio.py             # importing files, building the export report
│   ├── ui.py                 # printing to the screen, asking questions
│   ├── utils.py              # small helpers used in several places
│   └── errors.py             # the errors the program raises on purpose
├── tests/                    # 265 automated tests
├── samples/                  # example files to import
├── demo/                     # narrated demonstration you can record
├── docs/                     # marking-scheme notes, demo script, test evidence
├── data/                     # library.json is created here at run time
├── pyproject.toml            # project details, test and coverage settings
├── requirements-dev.txt      # pytest (+ coverage), tests only
└── README.md
```

Each module has one job, and they are used in one direction only:

```
  app.py     the menu: asks questions, calls the right feature
     |
  models.py  Song / Playlist / Library: the data and the rules
     |
  storage.py and fileio.py: saving, loading, import and export
     |
  ui.py, utils.py, errors.py: shared helpers
```

`app.py` never decides whether a song is a duplicate — `Library` does that. `models.py`
never prints anything — `ui.py` does that. `Console` and `Login` both take an injectable
`input_fn` / `clock`, which is how the tests drive the program without a keyboard or real
waiting. Keeping it that way is what makes the rules testable without a keyboard, and the
screen testable without real files.

Every module, class, function and method has a docstring, and every function and method
has type hints (`-> str`, `list[Playlist]`, `X | None`, …).

---

## 12. Automated tests

```bash
python3 -m pytest                     # run everything
python3 -m pytest -v                  # one line per test
python3 -m pytest tests/test_models.py # one file
python3 -m pytest -k duplicate        # tests with "duplicate" in the name
python3 -m pytest --cov=playlist_sorter --cov-report=term-missing
```

**Current result: 265 passed, 100% coverage** (statement and branch coverage).

| Test file | Tests | What it covers |
|---|---:|---|
| `tests/test_utils.py` | 10 | Tidying text, natural sorting, padding |
| `tests/test_models.py` | 61 | Songs, playlists, duplicates, library rules, `replace_song` |
| `tests/test_auth.py` | 22 | Password hashing, attempt counting, the 5-minute lock, the saved lock |
| `tests/test_storage.py` | 12 | Saving and loading JSON, backups, broken files |
| `tests/test_io.py` | 49 | Text / CSV / JSON import and the export report |
| `tests/test_ui.py` | 43 | Printing, colour, prompts, tables, retry loops |
| `tests/test_app.py` | 61 | The whole menu, driven by scripted answers |
| `tests/test_cli.py` | 7 | `python -m playlist_sorter` as a real program |

The brief asks for at least five features to be tested automatically; every option in the
menu has several tests, including the login lock-out and the duplicate report.
`docs/MARKING_SCHEME.md` names five features and the exact test for each.

Written evidence you can hand in:

* **`docs/test_results.txt`** — the full verbose output of the last test run.
* **`docs/coverage_html/index.html`** — the HTML coverage report (open it in a browser).

The code is also checked for style with `ruff` (unused imports, line length, import order):

```bash
python3 -m pip install ruff
python3 -m ruff check playlist_sorter tests demo     # All checks passed!
```

---

## 13. Troubleshooting

**`python3: command not found` (Windows)** — use `python` instead. If that fails too,
Python is not on your PATH: re-run the installer, choose *Modify*, and tick
**Add python.exe to PATH**.

**`No module named playlist_sorter`** — you are in the wrong folder. `cd` into the one
that directly contains the `playlist_sorter` folder.

**`No module named pytest`** — `pip install -r requirements-dev.txt`. The program itself
does not need it.

**Strange characters like `←[36m`** — your terminal does not support colour. Run with
`--no-colour`.

**"Account locked"** — that is the required five-minute lock after three failed logins.
Wait, and run it again.

**The password does not appear as I type** — it is hidden on purpose. Type it and press
Enter.

**The data file says it is damaged** — the old file was renamed to
`data/library.json.broken` and a backup, `data/library.json.bak`, is used if it exists.

---

## 14. Features not yet implemented

Stated openly, as the reflection part of the assignment expects:

1. **One fixed account**, as the brief specifies. A real product would need a user table
   and a per-user random salt.
2. **No audio playback** — the program manages song details, not music files.
3. **No undo** — actions that delete things ask for confirmation first.
4. **A JSON file** suits a single-user console program, but two copies of the program
   running at once could overwrite each other.
5. **The lock-out does not count down on screen** — the program reports the lock and
   exits; the saved lock file stops a restart from resetting the attempt count.

---

## 15. Recommended next steps

If this project were continued, the natural next steps would be:

1. **A per-user account table** with salted password hashes (PBKDF2 or `scrypt`), replacing
   the single fixed account.
2. **A SQLite database** instead of a JSON file, so several copies of the program cannot
   overwrite each other.
3. **An on-screen countdown** for the lock-out, waiting in the same console instead of
   asking the user to restart.
4. **Search and filter** — find a song by part of its name across all playlists.
5. **Playing a playlist** by writing an `.m3u` file that a real music player can open.

---

## More documentation

* **[docs/MARKING_SCHEME.md](docs/MARKING_SCHEME.md)** — which part of the code and tests
  covers each marking criterion, with the five named tested features.
* **[docs/DEMONSTRATION_SCRIPT.md](docs/DEMONSTRATION_SCRIPT.md)** — a timed script for
  the recorded demonstration, including the reflection on strengths and weaknesses.
* **[docs/VIDEO_PRESENTATION_GUIDE.md](docs/VIDEO_PRESENTATION_GUIDE.md)** — the
  14-minute recording guide.
* **`python3 demo/demo_run.py`** — runs the whole demonstration for you.

Last updated: 2026-12-23
