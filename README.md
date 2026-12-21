# Music Playlist Sorter — Console Edition

A **console application written in Python** for managing music playlists: log in, add,
edit and remove songs, rename and delete playlists, find songs that appear in more than
one playlist, sort and shuffle, and import or export playlist files.

It is written to the coursework brief: the 11 required operations, authentication with a
three-attempt lock-out, object-oriented design, documented source code and an automated
test suite.

| | |
|---|---|
| **Language** | Python 3.10+ (standard library only) |
| **Interface** | Console / terminal — text in, text out |
| **Tests** | 258 automated tests, 99% coverage |
| **Data storage** | One JSON file (`data/library.json`) |

---

## Contents

1. [What "console-based" means](#1-what-console-based-means)
2. [What you need installed](#2-what-you-need-installed)
3. [Setting up on your device](#3-setting-up-on-your-device)
4. [Running the program](#4-running-the-program)
5. [Logging in](#5-logging-in)
6. [The menu explained](#6-the-menu-explained)
7. [A sample session](#7-a-sample-session)
8. [Running the tests](#8-running-the-tests)
9. [Where your data is saved](#9-where-your-data-is-saved)
10. [How the code is organised](#10-how-the-code-is-organised)
11. [Troubleshooting](#11-troubleshooting)

---

## 1. What "console-based" means

This is the part people usually find confusing, so here it is plainly.

**A console-based program has no windows, no buttons, no mouse.** It runs inside a text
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

### Why the brief asks for a console application

The marks are for *programming*, not graphic design. A text interface removes layout and
styling work, so the marks can go on:

* object-oriented design — classes, methods, sensible responsibilities;
* correct logic — duplicate detection, sorting, validation;
* error handling;
* automated testing.

Text interfaces are also easy to test automatically: text goes in, text comes out. That is
exactly how the 258 tests in this project work.

### Opening a terminal

| System | How to open a terminal |
|---|---|
| **Windows** | Press `Win`, type `cmd`, press Enter (or search `PowerShell`) |
| **macOS** | `Cmd + Space`, type `Terminal`, press Enter |
| **Linux** | `Ctrl + Alt + T`, or search "Terminal" |

Everything below is typed into that window.

---

## 2. What you need installed

**Python 3.10 or newer.** That is all you need to *run* the program — it imports nothing
outside the standard library, so no `pip install` is required.

`pytest` is only needed to run the test suite.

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

## 3. Setting up on your device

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
258 passed in 0.98s
```

> On Windows use `python -m pytest -q` if `python3` is not recognised.

If the tests pass, the program is ready to run.

---

## 4. Running the program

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
| `python3 -m playlist_sorter --data my-lib.json` | Use a different data file |
| `python3 -m playlist_sorter --help` | List the options |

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

## 5. Logging in

The brief fixes one account:

| Username | Password |
|---|---|
| `user123` | `Givemetheykey123` |

* A wrong username or password prints a message and asks again.
* After **three** failed attempts the account is **locked for five minutes**. The program
  says so and stops, exactly as the brief allows for.
* The password is never written in the source code. Only its SHA-256 **hash** is stored
  (see `playlist_sorter/auth.py`), and the hash of what you type is compared with it.
* On a real terminal the password is **not shown** as you type.

---

## 6. The menu explained

Options **1–10 are the ten operations from the brief, in the brief's own order**, so the
screen can be checked against the task sheet line by line.

| Option | Feature | Brief item |
|---:|---|---|
| 1 | Add a song to a playlist | 1 |
| 2 | Change song details (name, singer, genre) | 2 |
| 3 | Rename a playlist | 3 |
| 4 | Remove a playlist **and all its songs** | 4 |
| 5 | Remove a song from a playlist | 5 |
| 6 | Find duplicated songs across playlists | 6 |
| 7 | Sort playlists by name (A–Z) | 7 |
| 8 | Sort songs in each playlist by name (A–Z) | 8 |
| 9 | Shuffle the stored songs in each playlist | 9 |
| 10 | Export playlists and songs to a file | 10 |
| 11 | Show all playlists and songs | display |
| 12 | Import (download) a playlist from a file | download |
| 13 | Create an empty playlist | support |
| 0 | Sign out | — |

### Using the menu

* **Type a number instead of a name.** When it lists the playlists, typing `2` picks the
  second one.
* **Choose a song three ways:** by number (`2`), by name (`Africa`), or as
  `Africa by Toto` when two artists have covered the same song.
* **Press Enter to keep a value** when editing a song.
* **Mistakes are safe.** A typo prints a message and asks again; it never crashes or loses
  data.
* **`0` or `q`** signs out.

---

## 7. A sample session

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

Option 10 writes a file that is meant to be read by a person — a table per playlist, then
a one-line summary per playlist as the brief asks:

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

---

## 8. Running the tests

```bash
python3 -m pytest                     # run everything
python3 -m pytest -v                  # one line per test
python3 -m pytest tests/test_models.py # one file
python3 -m pytest -k duplicate        # tests with "duplicate" in the name
```

**Current result: 258 passed, 99% coverage.**

| Test file | Tests | What it covers |
|---|---:|---|
| `tests/test_utils.py` | 10 | Tidying text, natural sorting, padding |
| `tests/test_models.py` | 57 | Songs, playlists, duplicates, library rules |
| `tests/test_auth.py` | 20 | Password hashing, attempt counting, the 5-minute lock, the saved lock |
| `tests/test_storage.py` | 12 | Saving and loading JSON, backups, broken files |
| `tests/test_io.py` | 49 | Text / CSV / JSON import and the export report |
| `tests/test_ui.py` | 43 | Printing, colour, prompts, tables, retry loops |
| `tests/test_app.py` | 60 | The whole menu, driven by scripted answers |
| `tests/test_cli.py` | 7 | `python -m playlist_sorter` as a real program |

The brief asks for at least five features to be tested automatically; every option in the
menu has several tests, including the login lock-out and the duplicate report.
`docs/MARKING_SCHEME.md` names five of those features and the exact test file for each.

Written evidence you can hand in:

* **`docs/test_results.txt`** — the full verbose output of the last test run.
* **`docs/coverage_html/index.html`** — the HTML coverage report (open it in a browser).

The code is also checked for style with `ruff` (unused imports, line length, import order):

```bash
python3 -m pip install ruff
python3 -m ruff check playlist_sorter tests demo     # All checks passed!
```

---

## 9. Where your data is saved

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

Two safeguards are worth knowing:

* The file is written to a temporary file first and then swapped in, so a crash cannot
  leave half a library behind.
* The previous version is kept as `data/library.json.bak`. If the file is ever damaged it
  is renamed to `data/library.json.broken` rather than deleted.

To start again, delete `data/library.json`.

---

## 10. How the code is organised

```
Music-App/
├── playlist_sorter/          # the program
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
├── tests/                    # 258 automated tests
├── samples/                  # example files to import
├── demo/demo_run.py          # a narrated demonstration you can record
├── docs/                     # demonstration script, marking-scheme notes
├── data/                     # library.json is created here at run time
├── pyproject.toml            # project details and test settings
├── requirements-dev.txt      # pytest (tests only)
└── README.md
```

Each module has one job, and they are used in one direction only:

```
  app.py     the menu: asks questions, calls the right feature
     |
  models.py  Song / Playlist / Library: the data and the rules
     |
  storage.py and fileio.py: saving, loading, import and export
```

`app.py` never decides whether a song is a duplicate — `Library` does that. `models.py`
never prints anything — `ui.py` does that. Keeping it that way is what makes the rules
testable without a keyboard, and the screen testable without real files.

---

## 11. Troubleshooting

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
Close the program, wait, and run it again.

**The password does not appear as I type** — it is hidden on purpose. Type it and press
Enter.

---

## More documentation

* **[docs/MARKING_SCHEME.md](docs/MARKING_SCHEME.md)** — which part of the code and tests
  covers each marking criterion.
* **[docs/DEMONSTRATION_SCRIPT.md](docs/DEMONSTRATION_SCRIPT.md)** — a timed script for
  the recorded demonstration, including the reflection on strengths and weaknesses.
* **`python3 demo/demo_run.py`** — runs the whole demonstration for you.

---

## Known limitations

Stated openly, as the reflection part of the assignment expects:

1. **One fixed account**, as the brief specifies. A real product would need a user table
   and a per-user random salt.
2. **A JSON file** suits a single-user console program, but two copies of the program
   running at once could overwrite each other. A database would be the next step.
3. **No audio playback** — the program manages song details, not music files.
4. **The lock-out is saved in `data/lock.txt`**, so closing the program during the five
   minutes does not hand back a fresh set of three attempts; the lock still ends on time by
   itself. The file is ignored by git, like the data file.
5. **No undo** — actions that delete things ask for confirmation first.
