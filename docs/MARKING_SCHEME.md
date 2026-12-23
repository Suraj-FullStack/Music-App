# Evidence map against the marking scheme

Every marking criterion, with the code and the tests that satisfy it, so each claim can be
checked quickly.

Run everything with:

```bash
pip install -r requirements-dev.txt
python3 -m pytest -q
```

Result: **265 passed, 100% coverage** (statements and branches, every module).

---

## 1. User authentication (5%)

**Requirement:** ask for a username and password; accept `user123` / `Givemetheykey123`;
ask again if they are wrong; allow three attempts, then lock for five minutes.

| Requirement | Where | Test |
|---|---|---|
| Ask for the details | `app.py` → `login_screen` | `test_the_right_details_bring_up_the_menu` |
| Accept the right details | `auth.py` → `Login.attempt` | `test_correct_details_sign_the_user_in` |
| The username is case-sensitive | `username.strip() != USERNAME` | `test_the_username_must_match_the_capitals` |
| Ask again after a mistake | the `while` loop in `login_screen` | `test_a_wrong_password_asks_again` |
| Three failures lock the account | `Login._failed` | `test_three_failures_lock_the_account` |
| The lock lasts five minutes | `Login.seconds_locked`, `LOCK_MINUTES` | `test_the_lock_lasts_five_minutes` |
| The lock survives a restart | `Login._remember_lock`, `_load_lock` | `test_a_saved_lock_is_still_locked_after_a_restart` |
| A locked account refuses even the right password | `Login.attempt` checks the lock first | `test_a_locked_account_rejects_even_the_right_password` |
| The menu only appears after signing in | `run()` returns 1 when the login fails | `test_three_wrong_attempts_lock_the_account` |

The password itself is never in the source code — only its SHA-256 hash is stored, and the
hash of what the user types is compared against it. The login screen does not print the
account details, so the password is never shown on screen.

---

## 2. Use of OOP (5%)

**Requirement:** functions that break a large task into small steps; classes that split the
system into parts.

| Idea | Where |
|---|---|
| Classes | `Song`, `Playlist`, `Library`, `Duplicate`, `Login`, `JsonStorage`, `Console`, `MusicPlaylistApp` |
| Inheritance | `ValidationError`, `NotFoundError`, `FileError`, `AuthError` all inherit from `PlaylistError` |
| Composition | `MusicPlaylistApp` *has* a `Library`, a `Login`, a `Console` and a `JsonStorage` |
| Encapsulation | `Library._items` is private; `Playlist.add_song` keeps the rules |
| Properties | `Song.key`, `Playlist.key`, `Library.playlists`, `Library.song_count`, `Duplicate.playlists` |
| Special methods | `__len__` and `__iter__` on `Playlist` and `Library` |
| Class methods | `Song.from_dict`, `Playlist.from_dict`, `Library.from_dict` |
| Passing objects in | the storage, login, console and random generator are all parameters, so tests can replace them |
| Constants | `MENU`, `GENRES`, `MAX_TEXT`, `MAX_ATTEMPTS`, `EXPORT_FORMATS` |

Each menu option is its own method (`add_song`, `change_song`, …), so one large job — the
menu — is broken into twelve short, named pieces.

Count them:

```bash
grep -c "def " playlist_sorter/*.py
```

---

## 3. Source code documentation (5%)

| Type | Example |
|---|---|
| Module docstrings saying what the file is for | `fileio.py` explains the text format with an example |
| Class docstrings | `Library`, `Playlist`, `Login`, `JsonStorage` |
| Method docstrings | every public method has one, saying what it does |
| Comments explaining the awkward parts | the temporary-file swap in `storage.py`, the `Track 2` / `Track 10` sort in `utils.py` |
| Comments explaining decisions | why genre is left out of the duplicate check, why the password hash is stored |
| A docstring example | the text format block at the top of `fileio.py` |
| Parameter explanations | every function and method docstring names its parameters — e.g. `Login.attempt(username, password)`, `Playlist.shuffle(rng)`, `Console.choose(question, options)`, `JsonStorage.__init__(path, backup)` |
| Return values | the docstrings say what is returned and when an error is raised ("Returns True once the user is signed in, or False if the account has been locked") |
| Type hints on every function | `def add_song(self) -> None:`, `def choose_playlist(self) -> Playlist:`, `def attempt(self, username: str, password: str) -> bool:` — all nine modules |
| Test docstrings | all 265 test functions have a one-line docstring saying which rule they check |
| Comments explaining tricky logic | the `handlers` dict and `while True:` in `app.menu_loop`, the clash check in `models.replace_song`, the `Path.replace` swap in `storage.py` |

Every module (`app.py`, `auth.py`, `errors.py`, `fileio.py`, `models.py`, `storage.py`,
`ui.py`, `utils.py`) starts with a docstring, every class has one, and there are no
undocumented public functions.

---

## 4. System features (40%)

| # | Required operation | Code | Tests |
|---|---|---|---|
| 1 | Add song (name, singer, genre) | `app.add_song`, `Playlist.add_song` | `test_option_1_adds_a_song_to_a_new_playlist`, `test_adding_the_same_song_twice_is_rejected` |
| 2 | Change song details | `app.change_song`, `Playlist.replace_song` | `test_option_2_changes_the_name`, `test_option_2_will_not_create_a_duplicate`, `test_replace_song_keeps_the_place_in_the_playlist`, `test_replace_song_rejects_a_song_number_that_does_not_exist` |
| 3 | Rename playlist | `app.rename_playlist`, `Library.rename` | `test_option_3_renames_the_playlist`, `test_rename_cannot_clash_with_another_playlist` |
| 4 | Remove playlist and its songs | `app.remove_playlist`, `Library.remove` | `test_option_4_removes_the_playlist_and_its_songs` |
| 5 | Remove a song | `app.remove_song`, `Playlist.remove` | `test_option_5_removes_one_song`, `test_option_5_can_find_the_song_by_name` |
| 6 | Find duplicated songs | `Library.find_duplicates` | `test_find_duplicates_finds_a_song_in_two_playlists`, `test_option_6_reports_the_duplicate_and_its_playlists` |
| 7 | Sort playlists by name | `Library.sort_by_name` | `test_option_7_sorts_the_playlists` |
| 8 | Sort songs in each playlist | `Playlist.sort_by_name` | `test_option_8_sorts_songs_in_every_playlist`, `test_sort_by_name_compares_numbers_numerically` |
| 9 | Shuffle stored songs | `Playlist.shuffle` | `test_option_9_keeps_every_song`, `test_shuffle_keeps_every_song`, `test_shuffle_actually_changes_the_order` |
| 10 | Export to a readable file | `fileio.render_text`, `export_library` | `test_export_ends_with_one_line_per_playlist`, `test_option_10_exports_a_text_file` |
| 11 | A numbered menu to choose from | `MENU`, `app.menu_loop` | `test_the_menu_lists_every_option` |
| — | Download/import a playlist from a file | `fileio.read_playlist_file` | `test_option_12_imports_a_text_file`, `test_option_12_merges_into_an_existing_playlist` |
| — | Automated testing (10%) | 265 tests, 100% coverage | the whole `tests/` folder |

Details worth mentioning in the demonstration:

* **Duplicate detection** ignores capitals and punctuation, and reports every playlist and
  song number where the song appears.
* **Export** writes a table per playlist, then the "playlist name: songs" line the brief
  asks for. CSV and JSON are also offered.
* **Sorting** compares numbers properly, so `Track 2` comes before `Track 10`.
* **Deleting** a playlist asks for confirmation first.
* **Errors** name the problem and the way out — a missing playlist lists the ones that do
  exist.

---

## 5. System testing (10%)

```
tests/test_utils.py     10   the small helpers
tests/test_models.py    61   songs, playlists, duplicates, library rules, replace_song
tests/test_auth.py      22   the password, the lock-out, the saved lock, unwritable lock file
tests/test_storage.py   12   saving, loading, backups, broken files
tests/test_io.py        49   importing three formats, and the export report
tests/test_ui.py        43   printing, colour, prompts, tables, retry loops
tests/test_app.py       61   the whole menu, driven by scripted answers
tests/test_cli.py        7   the real program, run as a subprocess
                       ---
                       265

Coverage                              100%   (1,009 statements, 296 branches, 0 missed)
```

### The five features the brief asks to be tested

The brief asks for automated tests covering at least five features. Each one below has its
own test file and its own named tests, so a marker can run a single file and see the
feature working:

| # | Feature | Test file | Example tests |
|---|---|---|---|
| 1 | Add a song, and reject a duplicate | `tests/test_app.py`, `tests/test_models.py` | `test_option_1_adds_a_song_to_a_new_playlist`, `test_adding_the_same_song_twice_is_rejected` |
| 2 | Find duplicated songs across playlists | `tests/test_models.py`, `tests/test_app.py` | `test_find_duplicates_finds_a_song_in_two_playlists`, `test_option_6_reports_the_duplicate_and_its_playlists` |
| 3 | Sort playlists and songs by name | `tests/test_models.py`, `tests/test_app.py` | `test_sort_by_name_orders_the_playlists`, `test_sort_by_name_compares_numbers_numerically` |
| 4 | Shuffle stored songs | `tests/test_models.py`, `tests/test_app.py` | `test_shuffle_keeps_every_song`, `test_shuffle_actually_changes_the_order` |
| 5 | Export playlists and songs to a readable file | `tests/test_io.py`, `tests/test_app.py` | `test_export_ends_with_one_line_per_playlist`, `test_option_10_exports_a_text_file` |
| 6 | Import a playlist from a file | `tests/test_io.py`, `tests/test_app.py` | `test_option_12_imports_a_text_file`, `test_read_csv_keeps_the_last_playlist_name` |
| 7 | Login and the five-minute lock-out | `tests/test_auth.py`, `tests/test_app.py` | `test_three_failures_lock_the_account`, `test_a_saved_lock_is_still_locked_after_a_restart` |

Run one feature on its own, for example:

```bash
python3 -m pytest tests/test_auth.py -v
python3 -m pytest tests/test_io.py -k export -v
```

`docs/test_results.txt` holds the full verbose output of the last run, and
`docs/coverage_html/index.html` is the HTML coverage report (100% overall).

What the tests show:

1. **Unit tests** for each rule on its own (`test_models.py`).
2. **Tests for every feature**, at least two each — well past the "at least five" the brief
   asks for (see the feature table above).
3. **Temporary folders** (`tmp_path`) so tests never touch the real data file.
4. **Pretend time** — `FakeClock` checks the full five-minute lock without waiting.
5. **Fixed random seed** so the shuffle test is repeatable.
6. **The whole menu driven by scripted answers** (`FakeConsole`), including the login.
7. **The real program as a subprocess** (`test_cli.py`), which checks the exit codes, that
   data survives a restart, and that a broken data file is reported rather than crashing.
8. **Every line and branch is exercised** — `pytest --cov` reports 100% statement and
   branch coverage across all nine modules, including the error paths (a lock file that
   cannot be written, a damaged data file, an unwritable export path).

---

## 6. Demonstration (35%)

`docs/DEMONSTRATION_SCRIPT.md` is a timed, word-for-word script covering every option, the
code walk-through and the reflection.

`demo/demo_run.py` runs the whole demonstration for you:

```bash
python3 demo/demo_run.py
```

It prints the suggested timings, drives the real program through every feature, and ends by
printing the exported report, so nothing is missed while recording.

**Checklist**

- [ ] 0:00–1:00 login, a wrong password, the three-attempt lock
- [ ] 1:00–3:00 show the library, add a song, change a song
- [ ] 3:00–4:30 rename a playlist, remove a song, remove a playlist
- [ ] 4:30–6:00 **duplicated songs** — name the playlists and the song numbers
- [ ] 6:00–7:30 sort playlists, sort songs (`Track 2` before `Track 10`), shuffle
- [ ] 7:30–9:00 import a file, export a report, open it in an editor
- [ ] 9:00–10:00 walk through the code: `models.py`, `app.py`, `auth.py`
- [ ] Say the strengths and weaknesses out loud
