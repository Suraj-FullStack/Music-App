# Music Playlist Sorter — Console Edition

A fully tested, object-oriented **console application written in Python** that manages
music playlists: log in, add / edit / remove songs, rename and delete playlists, detect
duplicated songs across playlists, sort and shuffle, and import/export readable playlist
files.

Built to the coursework brief — 11 required operations, authentication with lock-out,
OOP design, full source documentation and an automated test suite.

| | |
|---|---|
| **Language** | Python 3.10+ (no third-party runtime libraries) |
| **Interface** | Console / terminal — text in, text out |
| **Tests** | 311 automated tests, 92% statement coverage |
| **Data storage** | A single JSON file (`data/library.json`) |

---

## Table of contents

1. [What does "console-based" mean?](#1-what-does-console-based-mean)
2. [What you need installed](#2-what-you-need-installed)
3. [Setting up on your device](#3-setting-up-on-your-device)
4. [Running the program](#4-running-the-program)
5. [Logging in](#5-logging-in)
6. [The menu explained](#6-the-menu-explained)
7. [A sample session](#7-a-sample-session)
8. [Running the automated tests](#8-running-the-automated-tests)
9. [Where your data is saved](#9-where-your-data-is-saved)
10. [Project structure](#10-project-structure)
11. [Troubleshooting](#11-troubleshooting)

---

## 1. What does "console-based" mean?

This is the part most people find confusing, so it is worth being precise.

**A console-based program has no windows, no buttons, no clickable menus and no mouse
input.** It runs *inside a text terminal* — the window where you normally type commands.
The program and you communicate in two ways only:

* **The program prints text** to the screen, one line at a time.
* **You type text** and press **Enter** to answer.

Instead of clicking "Add song", you type `1` and press Enter. Instead of typing into a
text box, you type the song name at a prompt and press Enter. That is the entire
interaction model.

```
  Select an option (1-14, 0 to sign out): 1        ← you type 1, press Enter
  Playlist name: Workout                           ← program asks
  Song name: Lose Yourself                         ← you type, press Enter
  Singer name: Eminem
  Genre (type) [Unknown]: Hip-Hop

  ✔ Added 'Lose Yourself' by Eminem to playlist 'Workout'.
```

### Why the brief asks for a console application

The assignment assesses **your programming ability**, not your graphic design. A text
interface removes layout, styling and event-handling work, so the marks can focus on:

* object-oriented design (classes, methods, separation of concerns),
* correct business logic (duplicate detection, sorting, validation),
* error handling and input validation,
* and automated testing.

Console programs are also *testable*: text can be fed in and text checked out
automatically, which is exactly what the 311 tests in this project do.

### How to open a terminal

| System | How to open a terminal |
|---|---|
| **Windows** | Press `Win`, type `cmd` (or `PowerShell`), press Enter |
| **macOS** | Press `Cmd + Space`, type `Terminal`, press Enter |
| **Linux** | `Ctrl + Alt + T`, or search "Terminal" in your app menu |

Everything below is typed into that window.

---

## 2. What you need installed

**Python 3.10 or newer.** That is the only requirement to *run* the program.

The application imports nothing outside Python's standard library — no `pip install` is
needed to use it. `pytest` is only needed if you want to run the test suite.

Check your version:

```bash
python3 --version      # macOS / Linux
python --version       # Windows
```

You want to see `Python 3.10.x` or higher. If the command is not found, or shows 3.9 or
lower, install from <https://www.python.org/downloads/>.

> **Windows note:** during installation, tick **"Add python.exe to PATH"** on the first
> installer screen. If you miss it, re-run the installer and choose *Modify*.

---

## 3. Setting up on your device

### Step 1 — Get the code

**Option A: clone with git** (recommended if you have git)

```bash
git clone https://github.com/Suraj-FullStack/Music-App.git
cd Music-App
```

**Option B: download the ZIP** — open the repository page on GitHub, click the green
**Code** button → **Download ZIP**, then extract it. Open a terminal *inside* the
extracted folder.

Verify you are in the right place — you should see `playlist_sorter` and `tests` in the
listing:

```bash
ls          # macOS / Linux
dir         # Windows
```

### Step 2 — (Optional) create a virtual environment

A virtual environment keeps this project's packages separate from everything else on your
machine. It is good practice, and takes ten seconds.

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

Your prompt will gain a `(.venv)` prefix. That means it worked.

If PowerShell refuses with *"running scripts is disabled"*, run this once and retry:

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

### Step 3 — (Optional) install the test dependency

Only needed to run the test suite. The application itself needs nothing.

```bash
pip install -r requirements-dev.txt
```

That installs `pytest` and the optional `pytest-cov` coverage reporter.

### Step 4 — Confirm the setup works

```bash
python3 -m pytest -q
```

Expected result:

```
311 passed in 5.43s
```

> On Windows use `python -m pytest -q` if `python3` is not recognised.

If you see 311 passing tests, everything is wired correctly and you can run the app.

---

## 4. Running the program

From the project root (the folder containing `playlist_sorter/`):

```bash
python3 -m playlist_sorter
```

On Windows, if `python3` is not found:

```bat
python -m playlist_sorter
```

### Useful options

| Command | What it does |
|---|---|
| `python3 -m playlist_sorter` | Normal run — saves to `data/library.json` |
| `python3 -m playlist_sorter --ephemeral` | Runs in memory only; **nothing is saved** (great for experimenting) |
| `python3 -m playlist_sorter --no-colour` | Turns off colour — **use this when screen-recording** your demo |
| `python3 -m playlist_sorter --data my-lib.json` | Uses a different data file |
| `python3 -m playlist_sorter --help` | Lists all options |

### Demo library in one keystroke

Once inside the program, choose option **14** to load a ready-made library of 4 playlists
and 18 songs. It deliberately contains two duplicated songs, so option **6** has something
interesting to report immediately.

---

## 5. Logging in

The specification fixes one account:

| Username | Password |
|---|---|
| `user123` | `Givemetheykey123` |

* Three consecutive failures **lock the account for five minutes** — the program reports
  this and exits.
* The password is never stored in plain text. Only a **PBKDF2-HMAC-SHA256** digest
  (120 000 iterations) is kept, and it is compared in constant time.
* On a real terminal the password is **not echoed** as you type (`getpass`).

---

## 6. The menu explained

Options **1–10 follow the specification's own numbered task list**, so you can check the
screen against the assignment brief line by line.

| Option | Feature | Brief item |
|---:|---|---|
| 1 | Add a song to a playlist | 1 |
| 2 | Change song details (name, singer, genre) | 2 |
| 3 | Rename a playlist | 3 |
| 4 | Remove a playlist **and all its songs** | 4 |
| 5 | Remove a song from a playlist | 5 |
| 6 | Find duplicated songs across playlists | 6 |
| 7 | Sort playlists by name (A→Z) | 7 |
| 8 | Sort songs in each playlist by name (A→Z) | 8 |
| 9 | Shuffle stored songs in each playlist | 9 |
| 10 | Export playlists and songs to a file | 10 |
| 11 | Show all playlists and songs | display |
| 12 | Import / download a playlist from a file | download |
| 13 | Create an empty playlist | support |
| 14 | Load the demo library | support |
| 0 | Sign out | — |

### Tips for using the menu

* **You can type a playlist's number instead of its name.** When the program lists
  `Existing playlists: Road Trip, Chill Vibes, ...`, typing `2` picks *Chill Vibes*.
* **Songs can be selected three ways:** by number (`2`), by exact title (`Africa`), or as
  `Title by Singer` (`Africa by Toto`). The last form matters when two artists covered the
  same song.
* **Press Enter to keep a value.** When editing a song, a blank answer leaves that field
  unchanged.
* **Every mistake is recoverable.** A typo prints a message and re-asks; it never crashes
  the program or loses your data.
* **`0` or `q`** signs out.

---

## 7. A sample session

Reading this is the fastest way to understand the console interaction model.

```
  Username: user123
  Password:            ← nothing appears while typing (password hidden)

  ✔ Welcome, user123. Login successful at 2026-01-12 10:14:02 UTC.

    1. Add a song to a playlist
    2. Change song details (name, singer, genre)
    ...
   14. Load the demo library (presentation helper)
    0. Sign out

  Select an option (1-14, 0 to sign out): 14

  ✔ Loaded demo library: Road Trip, Chill Vibes, Late Night Drive, Workout.

  Select an option (1-14, 0 to sign out): 6

── Duplicate song report ────────────────────────────────────────────────
  ⚠ Found 2 duplicated songs across 2 playlists: Late Night Drive, Road Trip.

  1. Africa — Toto  (2 playlists)
       • playlist 'Road Trip', song #4
       • playlist 'Late Night Drive', song #5
  2. Bohemian Rhapsody — Queen  (2 playlists)
       • playlist 'Road Trip', song #1
       • playlist 'Late Night Drive', song #2

  ℹ Playlists containing a duplicated song: Late Night Drive, Road Trip

  Select an option (1-14, 0 to sign out): 10

  Export what?
  1. All playlists
  2. One playlist
  Export what?: 1
  File format:
  1. Plain text (.txt) — recommended
  2. CSV (.csv)
  3. JSON (.json)
  File format: 1
  Output file path [exports/playlists.txt]:

  ✔ Exported to 'exports/playlists.txt' (text format).

  Select an option (1-14, 0 to sign out): 0

  ℹ Signed out. Goodbye!
```

The exported file is designed to be read by a human — an aligned table per playlist, then
a one-line summary as the brief requires:

```
==============================================================================
 MUSIC PLAYLIST SORTER — PLAYLIST EXPORT
==============================================================================
 Generated  : 2026-01-12 10:15:33 UTC
 Playlists  : 1
 Songs      : 2

------------------------------------------------------------------------------
 PLAYLIST 1/1 : Road Trip
------------------------------------------------------------------------------
    #  SONG                              SINGER                  GENRE
  ---  --------------------------------  ----------------------  -------------
    1  Bohemian Rhapsody                 Queen                   Rock
    2  Africa                            Toto                    Rock

==============================================================================
 SUMMARY — each line is one playlist
==============================================================================
Road Trip: Bohemian Rhapsody — Queen, Africa — Toto
```

---

## 8. Running the automated tests

```bash
python3 -m pytest                    # run everything
python3 -m pytest -v                 # one line per test name
python3 -m pytest tests/test_auth.py # one file
python3 -m pytest -k duplicate       # only tests whose name matches "duplicate"
```

With coverage (requires `pytest-cov`):

```bash
python3 -m pytest --cov=playlist_sorter --cov-report=term-missing
```

**Current result: 311 passed, 92% statement coverage.**

| Test file | Tests | Covers |
|---|---:|---|
| `tests/test_utils.py` | 23 | Normalisation, natural sorting, padding |
| `tests/test_models.py` | 49 | Field validation, duplicate rules, library invariants |
| `tests/test_auth.py` | 20 | Credentials, attempt counting, lock-out timing |
| `tests/test_storage.py` | 17 | JSON round-trips, atomic writes, corruption recovery |
| `tests/test_import_export.py` | 49 | Text / CSV / JSON import + report layout |
| `tests/test_services.py` | 87 | **One test class per specification feature** |
| `tests/test_app_flows.py` | 56 | End-to-end: scripted keystrokes → real output |
| `tests/test_cli.py` | 10 | `python -m playlist_sorter` as a real subprocess |

---

## 9. Where your data is saved

By default the library is stored in **`data/library.json`** — created automatically the
first time you change something. You can open it in any text editor; it is deliberately
readable:

```json
{
  "schema_version": 1,
  "saved_at": "2026-01-12 10:15:33",
  "playlists": [
    {
      "name": "Road Trip",
      "songs": [
        { "name": "Africa", "singer": "Toto", "genre": "Rock" }
      ]
    }
  ]
}
```

Safety measures worth knowing:

* Writes are **atomic** — data goes to a temporary file first, then replaces the original,
  so a crash cannot leave a half-written library.
* The previous version is kept as **`data/library.json.bak`**.
* If the file is ever corrupted it is renamed to
  `data/library.json.invalid-json-<timestamp>` — **never silently deleted**.

To wipe everything and start fresh, just delete `data/library.json`.

---

## 10. Project structure

```
Music-App/
├── playlist_sorter/          # the application package
│   ├── __init__.py           # public API and package overview
│   ├── __main__.py           # enables `python -m playlist_sorter`
│   ├── app.py                # login screen + numbered menu
│   ├── auth.py               # PBKDF2 credentials + lock-out state machine
│   ├── clock.py              # real vs manual clock (makes time testable)
│   ├── console.py            # colours, tables, validated prompts
│   ├── demo_data.py          # realistic demo library
│   ├── errors.py             # exception hierarchy
│   ├── fileio.py             # import parsers + export reports
│   ├── models.py             # Song / Playlist / Library domain model
│   ├── services.py           # one method per menu option
│   ├── storage.py            # atomic JSON persistence
│   └── utils.py              # pure helpers (normalise, natural sort, pad)
├── tests/                    # 311 automated tests
├── samples/                  # example import files (.txt, .csv, .json)
├── demo/demo_run.py          # narrated demonstration runner
├── docs/                     # demo script + marking-scheme evidence map
├── data/                     # library.json lives here at runtime
├── pyproject.toml            # project metadata + pytest configuration
├── requirements-dev.txt      # pytest (test-only dependency)
└── README.md
```

### Why the code is split like this

Each layer only talks to the layer beneath it:

```
  app.py        the menu and screen  ── asks questions, shows answers
      │
  services.py   one method per menu option ── "the verbs"
      │
  models.py     Song / Playlist / Library ── "the rules"
      │
  storage.py    save and load JSON
```

This means the music rules can be tested without a terminal, and the terminal can be
tested without touching real files — which is why full menu flows can be tested
automatically.

---

## 11. Troubleshooting

**`python3: command not found` (Windows)**
Use `python` instead of `python3`. Still failing? Python is not on your PATH — re-run the
installer, choose *Modify*, and tick **Add python.exe to PATH**.

**`No module named playlist_sorter`**
You are in the wrong folder. `cd` into the project root — the one that directly contains
the `playlist_sorter` folder — and try again.

**`No module named pytest`**
Install the test dependency: `pip install -r requirements-dev.txt`. The application itself
does not need it.

**Colour codes appear as `←[36m` gibberish**
Your terminal does not support ANSI colour. Run with `--no-colour`.

**"Account locked" and I want to try again**
That is the required 5-minute lock after three failed logins. Close the program, wait five
minutes, and run it again. (The lock is in memory, so restarting the program also clears
it.)

**The password I type shows nothing**
That is correct — it is hidden on purpose. Type it and press Enter.

**I want a clean slate for testing**
Either delete `data/library.json`, or run with `--ephemeral` so nothing is saved at all.

---

## Further documentation

* **[docs/MARKING_SCHEME.md](docs/MARKING_SCHEME.md)** — maps every marking criterion to
  the exact code and tests that satisfy it.
* **[docs/DEMONSTRATION_SCRIPT.md](docs/DEMONSTRATION_SCRIPT.md)** — a timed,
  word-for-word script for the 10-minute recorded presentation, including the required
  critical reflection on strengths and weaknesses.
* **`python3 demo/demo_run.py`** — generates that whole demonstration unattended.

---

## Known limitations

Stated openly, as required by the critical-reflection component:

1. **A single fixed account**, exactly as the brief specifies. A real product would need a
   user table with a per-user random salt.
2. **JSON storage** suits a single-user console tool but would not survive concurrent
   writers; a database would be the next step.
3. **No audio playback** — the system manages metadata, not media files.
4. **The lock-out is in memory**, so restarting the program clears it. The brief allows a
   message-only lock; persisting it would be a small change to `storage.py`.
5. **No undo** — destructive actions ask for confirmation instead.
