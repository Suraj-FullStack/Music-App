# 10-minute demonstration script

Read this almost word-for-word while screen-recording. It covers every feature, the
source code, and the reflection, in the ten minutes allowed.

**Before you press record**

```bash
python3 -m pytest -q                              # shows the tests passing
python3 -m playlist_sorter --no-colour             # start clean
```

Open in a second window:

* `playlist_sorter/models.py` and `playlist_sorter/auth.py`, for the code walk-through;
* a text editor, ready for the exported file.

Login: **`user123` / `Givemetheykey123`**

---

## 0:00 – 0:30 · Introduction

> "This is my Music Playlist Sorter. It is a console application written in Python: there
> are no windows or buttons, the program prints text and I type text back.
>
> It lets one signed-in user keep several playlists, add, edit and remove songs, find
> songs that appear in more than one playlist, sort and shuffle, and import or export
> playlist files.
>
> The code is split into nine small modules: the data classes, the login, storage, file
> import and export, the screen, and the menu. There are **153 automated tests**. I'll
> demonstrate all eleven required operations, then show the code and reflect on it."

---

## 0:30 – 1:30 · Logging in (5%)

*Type `user123`, then a wrong password.*

> "The program asks for a username and a password. I'll get the password wrong on
> purpose. It tells me it is wrong and says **2 attempts left**. That counter is the
> brief's three-attempt rule."

*Type the correct password.*

> "With the right details it signs me in and shows the menu. The counter is back to three.
>
> The password is never written in the source. `auth.py` stores only the **SHA-256 hash**
> of 'Givemetheykey123', and it compares the hash of what I type with that. A wrong
> attempt adds one to a counter, and on the third the account locks."

*Sign out (`0`), restart, and get the password wrong three times.*

> "Three failures lock the account for five minutes. The program says so and stops. It
> never shows the menu. The brief allows the lock to be a message rather than a saved
> timer, but the lock logic itself is real and the tests check the full five minutes."

---

## 1:30 – 2:45 · Show the library, add a song, edit a song

*Restart, log in. Option **12**, path `samples/road_trip.txt`.*

> "First I'll import the sample playlist file so there is something to work with. This is
> option 12, which is the brief's 'download a playlist from a file' requirement. It reads
> three playlists and eleven songs."

*Option **11**.*

> "Option eleven shows everything. Each playlist is a heading with a table of songs:
> number, song, singer and genre. The counts at the top of the screen update too."

*Option **1**, playlist `Road Trip`, song `Mr. Blue Sky`, singer `Electric Light
Orchestra`, genre `Rock`.*

> "Option one adds a song. Name, singer and genre are all checked: an empty field is
> rejected and extra spaces are tidied up."

*Option **1** again with the same song.*

> "The same song cannot go into a playlist twice. The check ignores capitals and
> punctuation, so 'mr blue sky' would also be refused. It tells me to use option two
> instead."

*Option **2**, `Road Trip`, song number, keep the name and singer, change the genre.*

> "Option two changes a song's details. Pressing Enter keeps the current value, so I only
> change the genre here. The song keeps its identifier, so it is the same record, updated."

---

## 2:45 – 4:00 · Rename, remove a song, remove a playlist

*Option **3**, `Workout` → `Gym`.*

> "Renaming a playlist keeps its songs. Names have to stay unique ignoring capitals, so
> renaming it to 'road trip' would be refused."

*Option **5**, playlist `Gym`, song `Stronger`.*

> "Option five removes one song. I can type the number, the name, or 'name by singer'. If
> two covers of the same title were in the playlist, it would ask which one rather than
> guess."

*Option **4**, playlist `Chill Vibes`, answer `y`.*

> "Option four removes a whole playlist **and every song inside it**. It asks first,
> because this cannot be undone, and then reports how many songs went."

---

## 4:00 – 5:30 · Duplicated songs (option 6) — the main feature

*Option **6**.*

> "This is the most interesting requirement: find songs that appear in more than one
> playlist, and show every playlist that contains them.
>
> The report lists each repeated song once, then each playlist and song number where it
> appears. At the end it prints the summary line: the playlists that contain a repeat.
>
> The matching key is the normalised **name plus singer**. So 'Africa' and 'africa!' by
> Toto count as the same song, but two different singers doing the same title do not. If
> a song is in three playlists, it appears once with three lines underneath, not as three
> separate pairs."

---

## 5:30 – 7:00 · Sorting and shuffling (options 7, 8, 9)

*Option **7**.*

> "Option seven sorts the playlists by name, A to Z. It is case-insensitive, so 'chill'
> and 'Chill' do not split the list."

*Option **8**, all playlists.*

> "Option eight sorts the songs inside each playlist. Look at 'Track 2' and 'Track 10':
> Track 2 comes first, because the sort compares the numbers rather than the letters. A
> plain text sort would put Track 10 first."

*Option **9**, one playlist.*

> "Option nine shuffles the stored order. It never loses a song — just reorders them. The
> random generator is passed in, which is how the test can shuffle with a fixed seed and
> get the same result every time."

---

## 7:00 – 8:30 · Import and export (options 12 and 10)

*Option **12** again, path `samples/chill_vibes.csv`.*

> "Importing works with text, CSV and JSON. This is a CSV file. Because 'Coastal Drive'
> is already there, the songs are **merged into it**, not used to replace it. Songs that
> are already in the playlist are skipped, so nothing is lost or doubled."

*Option **10**, all playlists, plain text, path `demo-out/playlists.txt`.*

> "Option ten exports to a file. The program shows me the report on screen first, then
> writes it."

*Switch to the text editor showing the exported file.*

> "Each playlist gets a heading and a lined-up table. At the bottom, exactly as the brief
> asks for, there is **one line per playlist: the name followed by its songs**. The
> columns are padded so the table stays straight in any text editor. CSV and JSON are
> offered too, for other programs."

---

## 8:30 – 10:00 · The code, and what I'd change

*Switch to `models.py`.*

> "The code is organised by responsibility. `models.py` holds `Song`, `Playlist` and
> `Library`, and every rule lives there: what makes a valid song, that a playlist cannot
> hold the same song twice, and the duplicate check. It never prints anything.
>
> `app.py` is the menu. Each option is its own short method that asks for the details,
> changes the library, saves it and shows the result. It has no music rules of its own.
>
> `ui.py` does all the printing and asking. Because the input and output are passed in,
> the tests can type answers and read the output without a real keyboard. That is how the
> whole menu is tested."

*Switch to `auth.py`.*

> "This is the login. The password is stored as a hash, compared with the hash of what is
> typed. The clock is passed in too, which is how the test checks the five-minute lock
> without waiting five minutes."

**Strengths**

> "Three things I am pleased with. First, the classes are small and each one has one job,
> so it is easy to say where any rule lives. Second, it is properly tested: 153 tests
> cover the data rules, the login and the lock, the files, and the whole menu driven by
> scripted answers. Third, it protects the user's data: the file is written to a
> temporary file and swapped in, a backup copy is kept, and deleting things asks first."

**Weaknesses**

> "The weaknesses are clear too. There is only one account, hard-coded, because the brief
> asks for that — a real system would need a table of users and a different random salt
> for each. The data is a single JSON file, which is fine for one person but would break
> if two copies ran at once. The five-minute lock is only remembered while the program is
> running, so restarting clears it — the brief allows that, and saving it would be a small
> change to `storage.py`. There is no undo, which is why deleting asks for confirmation.
> And there is no audio: it manages the details of songs, not the music files."

> "That is all eleven operations shown, plus the import, and 153 tests passing. Thank
> you."

---

## Timing cheat-sheet

| Time | Section | Options |
|---|---|---|
| 0:00 | Introduction | — |
| 0:30 | Login and the lock | login |
| 1:30 | Show, add, edit | 12, 11, 1, 2 |
| 2:45 | Rename and remove | 3, 5, 4 |
| 4:00 | Duplicated songs | 6 |
| 5:30 | Sort and shuffle | 7, 8, 9 |
| 7:00 | Import and export | 12, 10 |
| 8:30 | Code and reflection | `models.py`, `app.py`, `auth.py` |

## What gets the top marks

1. Name the **reason** for a decision, not just what it does — "the sort compares numbers
   so that Track 2 comes before Track 10".
2. Say the word **test** at least once per feature; 10% of the marks are for testing.
3. Say the **strengths and weaknesses** out loud, with the fix for each weakness.
4. When showing code, show the **docstrings** — 5% is for documentation.
5. Do not skip a feature. Marks are lost for each one that is not shown.
