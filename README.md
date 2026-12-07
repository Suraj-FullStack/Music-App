# Music Playlist Sorter — Console Edition

A fully tested, object-oriented **console application in Python** that manages
music playlists: authenticate, add/edit/remove songs, rename and remove
playlists, detect duplicated songs across playlists, sort and shuffle, and
import/export readable text reports.

Built to the coursework brief: 11 required operations, 5% authentication, 5% OOP,
5% source documentation, 40% features, 10% automated testing.

> **No pip install required.** The application uses only the Python standard
> library. `pytest` is needed *only* to run the test suite.

---

## 1. Quick start

```bash
cd music_playlist_sorter

# Run the application (creates data/library.json on first save)
python3 -m playlist_sorter

# Run against a throw-away in-memory library (nothing is saved)
python3 -m playlist_sorter --ephemeral

# Disable colours (recommended when screen-recording the demo)
python3 -m playlist_sorter --no-colour

# Use a specific data file
python3 -m playlist_sorter --data data/my-library.json
```

**Login credentials (fixed by the specification):**

| Username  | Password          |
|-----------|-------------------|
| `user123` | `Givemetheykey123`|

Three consecutive failed attempts lock the account for **five minutes**.

---

## 2. Menu — mapping to the specification

Options **1–10 follow the brief's own numbered task list**, so the screen can be
cross-checked against the task sheet line by line. Options 11–14 are supporting
operations.

| Option | Feature                                        | Brief item |
|-------:|------------------------------------------------|------------|
| 1      | Add a song to a playlist                       | 1          |
| 2      | Change song details (name, singer, genre)      | 2          |
| 3      | Rename a playlist                              | 3          |
| 4      | Remove a playlist **and all its songs**        | 4          |
| 5      | Remove a song from a playlist                  | 5          |
| 6      | Find duplicated songs across playlists         | 6          |
| 7      | Sort playlists by name (A→Z)                   | 7          |
| 8      | Sort songs in each playlist by name (A→Z)      | 8          |
| 9      | Shuffle stored songs in each playlist          | 9          |
| 10     | Export playlists and songs to a file           | 10         |
| 11     | Show all playlists and songs                   | display    |
| 12     | Import / download a playlist from a file       | download   |
| 13     | Create an empty playlist                       | support    |
| 14     | Load the demo library                          | support    |
| 0      | Sign out                                       | —          |

---

## 3. Architecture

Twelve shallow, single-purpose modules. Each layer only talks to the layer below
it, so every concern is independently testable.

```
                    ┌──────────────────────────┐
   keyboard ───────►│  app.py                  │  login screen + menu dispatch
                    │  MusicPlaylistApp        │  (one _handle_* per option)
                    └───────┬──────────┬───────┘
                            │          │
              ┌─────────────▼──┐   ┌───▼──────────────┐
              │ auth.py        │   │ console.py       │  colours, tables,
              │ LoginManager   │   │ ConsoleUI        │  validated prompts
              │ PBKDF2 + lock  │   └──────────────────┘
              └────────────────┘
                            │
                    ┌───────▼──────────────────┐
                    │ services.py              │  use-case façade:
                    │ PlaylistService          │  1 method = 1 menu option
                    └───┬──────────┬───────────┘
                        │          │
        ┌───────────────▼──┐   ┌───▼─────────────────┐
        │ models.py        │   │ fileio.py           │  import parsers +
        │ Song/Playlist/   │   │ PlaylistExporter    │  readable reports
        │ Library          │   │ PlaylistImporter    │
        └───────┬──────────┘   └───┬─────────────────┘
                │                  │
        ┌───────▼──────┐   ┌───────▼───────┐
        │ utils.py     │   │ storage.py    │  atomic JSON writes,
        │ errors.py    │   │ JsonStorage   │  backups, quarantine
        │ clock.py     │   │ MemoryStorage │
        └──────────────┘   └───────────────┘
```

### Why these design choices earn marks

| Concern | Design | Benefit |
|---|---|---|
| Authentication | PBKDF2-HMAC-SHA256, 120 000 iterations, `hmac.compare_digest` | Password never stored in plain text; constant-time comparison |
| Lock-out | State machine over an **injected clock** | The 5-minute lock is tested in milliseconds, not real time |
| Duplicates | Normalised `(title, singer)` key via `casefold()` + punctuation stripping | `"Hey Jude!"` and `"hey jude"` are correctly detected |
| Sorting | Natural sort key | `Track 2` sorts before `Track 10`; leading "The" ignored |
| Persistence | Temp file + `os.replace()` + `.bak` rotation + corrupt-file quarantine | A crash can never half-write; corrupt data is preserved, never deleted |
| Errors | Single `PlaylistSorterError` hierarchy | UI shows friendly messages; genuine bugs still surface |
| Randomness | Injected `random.Random` | Shuffling is reproducible in tests |
| Presentation | Injected `output` / `input_fn` callables | Whole menu flows are testable without a terminal |

---

## 4. Automated testing

```bash
pip install -r requirements-dev.txt     # pytest (+ optional coverage)
python3 -m pytest                       # run everything
python3 -m pytest -v                    # verbose, one line per test
python3 -m pytest --cov=playlist_sorter --cov-report=term-missing
```

**Current status: `311 passed`, 92% statement coverage.**

| Test file | Tests | What it proves |
|---|---:|---|
| `tests/test_utils.py` | 23 | Normalisation, natural sort, padding, filenames |
| `tests/test_models.py` | 49 | Field validation, duplicate rules, library invariants |
| `tests/test_auth.py` | 20 | Credentials, attempt counting, lock/unlock, audit log |
| `tests/test_storage.py` | 17 | Round-trips, atomic writes, backups, corruption recovery |
| `tests/test_import_export.py` | 49 | All 3 import formats + readable export layout |
| `tests/test_services.py` | 87 | **One test class per specification feature** |
| `tests/test_app_flows.py` | 56 | End-to-end: scripted keystrokes → real output |
| `tests/test_cli.py` | 10 | `python -m playlist_sorter` as a real subprocess |
| **Total** | **311** | |

Testing techniques demonstrated:

* **Unit testing** — pure functions and model invariants.
* **Fixture-based isolation** — `tmp_path` data files, `MemoryStorage`, seeded RNG.
* **Time travel** — `ManualClock` proves the lock expires after exactly 5 minutes.
* **Parametrised testing** — the same assertion across many inputs/extensions.
* **Property-style checks** — shuffling preserves membership; sorting preserves set.
* **End-to-end scripted input** — a `ScriptedConsole` feeds answers and asserts
  every one was consumed, so a swallowed prompt can't make a test pass.
* **Subprocess integration** — real `stdin`/`stdout`, exit codes, no tracebacks.
* **Negative testing** — every error path is asserted, not just the happy path.

---

## 5. Import file formats

**Plain text** (`.txt`, `.playlist`) — comments start with `#`:

```
# Optional comment line
Playlist: Road Trip
Bohemian Rhapsody | Queen | Rock
Hotel California | Eagles | Rock

Playlist: Chill Vibes
Weightless | Marconi Union | Ambient
```

Genre defaults to `Unknown` if omitted; a tab may replace `|`. Songs appearing
before the first `Playlist:` header go into a playlist named after the file.
Malformed lines are **skipped and reported with their line number** — an import
never aborts because of one bad line.

**CSV** (`.csv`) — columns located by header name, aliases accepted
(`song`/`title`, `singer`/`artist`, `genre`/`type`); a blank playlist cell
inherits the previous row.

**JSON** (`.json`) — either `{"playlists": [...]}` or a bare playlist list.

Bundled samples: `samples/road_trip.txt`, `samples/chill_vibes.csv`,
`samples/workout.json`.

---

## 6. Export report

`option 10` previews on screen, then writes a file. Each playlist gets a ruled
section with a padded, aligned song table, followed by a one-line-per-playlist
summary exactly as the brief requests:

```
==============================================================================
 MUSIC PLAYLIST SORTER — PLAYLIST EXPORT
==============================================================================
 Generated  : 2026-01-01 09:05:00 UTC
 Playlists  : 1
 Songs      : 2

------------------------------------------------------------------------------
 PLAYLIST 1/1 : Road Trip
 Created: 2026-01-01 09:00:00 | Updated: 2026-01-01 09:00:00 | Songs: 2
------------------------------------------------------------------------------
    #  SONG                              SINGER                  GENRE
  ---  --------------------------------  ----------------------  -------------
    1  Bohemian Rhapsody                 Queen                   Rock
    2  Africa                            Toto                    Rock

==============================================================================
 SUMMARY — each line is one playlist
==============================================================================
Road Trip: Bohemian Rhapsody — Queen, Africa — Toto
==============================================================================
```

CSV and JSON exports are also available for interoperability.

---

## 7. Data storage

* Default file: `data/library.json` (pretty-printed, human-readable, UTF-8).
* Writes are **atomic** (`tempfile` in the same directory → `os.replace`).
* The previous version is rotated to `library.json.bak`.
* Unparseable files are renamed `library.json.invalid-json-<timestamp>` and a
  clear `StorageError` is raised — **no data is ever silently lost**.
* Records are re-validated on load, so a hand-edited file with a duplicate
  playlist name or an empty title is reported rather than loaded.

---

## 8. Demonstration

```bash
python3 demo/demo_run.py                 # full narrated 10-minute runbook
python3 demo/demo_run.py --pause         # stop between sections (rehearsal)
python3 demo/demo_run.py --outdir demo-out
```

The script drives the **real** application and service layer with scripted
keystrokes, prints talking points with suggested timings, and finishes by
displaying the exported report file. Use it to rehearse, or screen-record it.

See **`docs/DEMONSTRATION_SCRIPT.md`** for a word-by-word presentation script
including the required critical reflection on strengths and weaknesses, and
**`docs/MARKING_SCHEME.md`** for a criterion-by-criterion evidence map.

---

## 9. Project layout

```
music_playlist_sorter/
├── playlist_sorter/          # the application package
│   ├── __init__.py           # public API + package overview
│   ├── __main__.py           # python -m playlist_sorter
│   ├── app.py                # login screen + 14-option menu
│   ├── auth.py               # PBKDF2 credentials + lock-out state machine
│   ├── clock.py              # SystemClock / ManualClock (testability)
│   ├── console.py            # ConsoleUI: colours, tables, validated prompts
│   ├── demo_data.py          # realistic demo library
│   ├── errors.py             # exception hierarchy
│   ├── fileio.py             # import parsers + export reports
│   ├── models.py             # Song / Playlist / Library domain model
│   ├── services.py           # PlaylistService: one method per menu option
│   ├── storage.py            # atomic JSON persistence
│   └── utils.py              # pure helpers (normalise, natural sort, pad)
├── tests/                    # 311 automated tests (8 files)
├── samples/                  # example import files (txt, csv, json)
├── demo/demo_run.py          # narrated demonstration runner
├── docs/                     # demonstration script + marking evidence map
├── data/                     # library.json lives here at runtime
├── pyproject.toml
├── requirements-dev.txt
└── README.md
```

---

## 10. Known limitations (discussed in the demonstration)

1. A **single fixed account** (`user123`) — exactly as specified, but a real
   product would need a user table with per-user salts.
2. **JSON storage** is ideal for a single-user console tool but does not scale to
   concurrent writers; a database would be the next step.
3. **No audio playback** — the system manages metadata, not media files.
4. **Lock-out is in-memory**, so closing the program clears it. The brief
   explicitly allows "the locking feature can be by means of displaying a message
   only"; persisting it would be a one-line change to `JsonStorage`.
5. **No undo** — destructive actions ask for confirmation instead.
