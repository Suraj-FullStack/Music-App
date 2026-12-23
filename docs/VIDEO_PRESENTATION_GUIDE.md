# 10–15 minute video presentation — complete recording guide

This is everything you need to record the 35% demonstration yourself: setup, a timed
word-for-word script, the exact keystrokes, and a checklist against the marking scheme.

**I cannot record the video for you.** The marking scheme asks for *your* presentation of
*your* work — your voice, your understanding, your reflection. A narrated video made by
anyone else would not be your demonstration and would not survive a viva question. What
follows removes every other obstacle.

Total prep time: about 20 minutes. Recording: about 3 takes, roughly 45 minutes.

---

## Part A — Before you press record

### A1. Install (once)

```bash
cd Music-App
python3 -m pytest -q            # must print: 265 passed
```

On Windows use `python -m` instead of `python3 -m`.

### A2. Put the program into a known starting state

Always do this immediately before each take. It builds the same three playlists every
time, so your video never depends on leftover data:

```bash
python3 demo/prepare_demo.py
```

You should see `playlists: 3  (Road Trip, Chill Vibes, Workout)` and `repeats: 1`.

To start from empty instead (useful if you want to demo creating the first playlist):

```bash
python3 demo/prepare_demo.py --reset
```

### A3. Make the text readable on video

Small terminal text is the single biggest cause of lost marks — the marker cannot see
your code. Do all four:

1. **Maximise the terminal window**, then set the font size so roughly 90 characters fit
   across. Test with `python3 -m playlist_sorter --help`.
2. **Turn colour ON** for the recording. Do *not* pass `--no-colour` — the coloured
   `[OK]` / `[!]` / `[X]` markers read far better on video.
3. **Set the window to a fixed size** and never resize mid-take.
4. In your editor, set the font size to ~18pt and **turn off the minimap**, so the code
   fills the frame.

### A4. Have these ready

| Window | Purpose |
|---|---|
| Terminal, project root | runs the program |
| Editor with `playlist_sorter/models.py` open | code walk-through |
| Editor with `playlist_sorter/auth.py` open | authentication explanation |
| A file manager or second terminal | to open the exported file on camera |

### A5. Recording tools

Any of these is fine:

- **Windows**: Xbox Game Bar (`Win + G`) — free, built in.
- **macOS**: QuickTime Player → File → New Screen Recording, or `Cmd + Shift + 5`.
- **Linux**: `Ctrl + Alt + Shift + R` (GNOME), or OBS Studio.
- **OBS Studio** (all platforms, best quality): add a "Display Capture" source, set output
  to 1080p 30fps, and add a microphone source.

**Record your microphone.** A silent video with on-screen captions scores badly on
"clear, coherent" presentation. Speak as you go, in your own words.

> **Tip:** record the terminal and the editor as one continuous take. Do not cut between
> feature demos — a single unbroken session proves the features really work together.

---

## Part B — The script

Times are cumulative. Total ≈ 14 minutes, which sits safely inside the 10–15 minute
window. If you speak faster you will land near 12; if you stumble you have headroom.

**Legend:** `⌨` = keys you type. `🗣` = what you say. `👁` = what the marker should see.

---

### 0:00 – 0:50 · Introduction

👁 Full-screen terminal, project root, nothing running yet.

🗣
> "Hello, my name is [YOUR NAME], and this is my Music Playlist Sorter.
>
> It is a console application written in Python. There are no windows, buttons or web
> pages — the program prints text and I type text back. That was a deliberate choice in
> the brief: it lets the marks go on the programming rather than on layout and styling.
>
> The system lets a signed-in user keep several playlists, add, edit and remove songs,
> find songs that appear in more than one playlist, sort and shuffle, and import or
> export playlist files.
>
> The code is about 2,000 lines across eight modules, and there are 265 automated tests
> which I will show you at the end."

---

### 0:50 – 2:20 · A clear view of the source code

👁 Switch to the editor. Show the folder structure first, then open `models.py`.

🗣
> "Before I use it, here is how it is built. Eight modules, arranged so each one has a
> single responsibility:
>
> — `models.py` holds the data and the rules: songs, playlists and the library.
> — `auth.py` handles the login and the five-minute lock.
> — `storage.py` saves and loads the JSON data file.
> — `fileio.py` imports and exports text, CSV and JSON files.
> — `ui.py` does all the printing and asking — every prompt the user sees is here.
> — `app.py` is the menu, and wires the other six together.
> — `utils.py` and `errors.py` are small shared helpers.
>
> That separation is the OOP part: `ui.py` never touches a file, `models.py` never prints
> anything, and `app.py` is the only place that knows about both."

👁 Scroll `models.py` slowly. Point at each one.

🗣
> "Three main classes. `Song` is a dataclass — it has a `__post_init__` that validates and
> tidies the text the moment the object is created, which means a `Song` can never exist
> in an invalid state anywhere in the program.
>
> Here is `key` — the pair of name and singer used for duplicate detection. It goes
> through `normalise`, which lowercases and strips punctuation, so 'Africa' and 'AFRICA'
> are treated as the same song.
>
> `Playlist` wraps a list of songs and adds the rules: `add_song` refuses duplicates,
> `index_of` accepts either a number or a name, `sort_by_name` and `shuffle` work on the
> songs.
>
> `Library` holds every playlist, keyed by its normalised name, so 'road trip' and 'Road
> Trip' can never both exist.
>
> Every function and class has a docstring — I checked that programmatically: 127 out of
> 127 are documented."

👁 Open `auth.py`, show lines 18–25.

🗣
> "For authentication, the username is a constant, but the password is not stored. Only
> its SHA-256 hash is — line 22. When I log in, the program hashes what I type and compares
> the hashes. You can see the real password is never in the source."

---

### 2:20 – 3:30 · Feature: login and authentication

👁 Back to terminal.

⌨
```bash
python3 -m playlist_sorter
```

Type the **wrong** password first: `user123`, then `wrongpass`.

👁 `[X] Wrong password. Please try again.` then `[!] 2 attempts left…`

🗣
> "The brief requires the details to be asked for again if they are wrong, and the account
> to lock after three failures. Here is one wrong attempt: it says how many attempts are
> left so the user is never surprised by the lock."

⌨ Correct details: `user123`, then `Givemetheykey123`.

👁 `[OK] Welcome, user123.` and the menu appears.

🗣
> "Correct details get me in. The status bar at the top shows playlists, songs, and how
> many songs are repeated — that number is live."

---

### 3:30 – 5:00 · Features 1–5: add, change, rename, remove playlist, remove song

**Feature 1 — add a song.**

⌨ `1` → `Road Trip` → `Gimme Shelter` → `The Rolling Stones` → `Rock`

👁 `[OK] Added 'Gimme Shelter' by The Rolling Stones to 'Road Trip'.` and the updated table.

🗣
> "Feature one: add a song with a name, singer and genre. Notice the playlist name or its
> number both work. The table reprints immediately so I can confirm it landed. Genre
> defaults to 'Unknown' if I just press Enter."

**Feature 2 — change song details.**

⌨ (press Enter at the pause) `2` → `Road Trip` → `Gimme Shelter` → Enter → Enter → `Classic Rock`

👁 `[OK] Updated song 4 in 'Road Trip'.` — genre now Classic Rock.

🗣
> "Feature two changes a song's details. Pressing Enter keeps the current value, so I only
> retype what I want to change — here, just the genre."

**Feature 3 — rename a playlist.**

⌨ (Enter) `3` → `Chill Vibes` → `Evening Chill`

👁 `[OK] Renamed the playlist to 'Evening Chill'.`

🗣
> "Feature three renames a playlist. The library rejects a name that is already in use —
> it is checked case-insensitively."

**Feature 5 — remove one song.**

⌨ (Enter) `5` → `Road Trip` → `Hotel California`

👁 `[OK] Removed 'Hotel California' by Eagles from 'Road Trip'.`

🗣
> "Feature five removes a single song, found by name rather than number — quicker than
> counting rows."

---

### 5:00 – 6:00 · Feature 6: duplicated songs

⌨ (Enter) `6`

👁 The duplicate report.

```
-- Duplicated songs ------------------------------------------------------
  [!] Found 1 repeated song.

  Africa by Toto
      playlist 'Road Trip', song 2
      playlist 'Evening Chill', song 1

  Playlists containing a repeated song: Road Trip, Evening Chill
```

🗣
> "Feature six finds songs that appear in more than one playlist — and the brief says show
> every playlist that contains them, which is the list at the bottom.
>
> The matching ignores capitals and punctuation, so if I had typed 'AFRICA' it would still
> be the same song. This is the feature I am most pleased with, and I will come back to
> one limitation of it in my reflection."

---

### 6:00 – 7:00 · Features 7–9: sort playlists, sort songs, shuffle

**Feature 7 — sort playlists by name.**

⌨ (Enter) `7`

👁 `[OK] Sorted 3 playlists by name.` then `1. Evening Chill  2. Road Trip  3. Workout`

🗣
> "Feature seven sorts the playlists alphabetically. Before this they were in creation
> order."

**Feature 8 — sort songs in each playlist.**

⌨ (Enter) `8` → `1` (All playlists)

👁 `[OK] Sorted the songs in 3 playlists.` Look at Workout: `Track 2` now before `Track 10`.

🗣
> "Feature eight sorts the songs inside each playlist. Watch the Workout list: 'Track 2'
> now comes before 'Track 10'. A normal string sort would put 'Track 10' first, because
> '1' comes before '2'. I wrote a natural sort key that compares digit runs as numbers, so
> it orders the way a person reads."

**Feature 9 — shuffle.**

⌨ (Enter) `9` → `2` (One playlist) → `Workout`

👁 `[OK] Shuffled 3 songs in 'Workout'.` — order changes, all three still there.

🗣
> "Feature nine shuffles the stored songs. It shuffles the actual saved order, not just
> the display — and the count confirms no song was lost."

---

### 7:00 – 9:00 · Feature 10: export to a file (the important one)

⌨ (Enter) `10` → `1` (All playlists) → `1` (Plain text) → accept the default path (Enter)

👁 A preview, then `[OK] Exported to 'exports/playlists.txt' in plain text (.txt) format.`

🗣
> "Feature ten is the export. It previews the report first, then writes it. There are
> three formats — plain text, CSV and JSON."

👁 Now open the file on camera and scroll it.

```bash
cat exports/playlists.txt
```

🗣
> "The brief asks specifically for each line to have the playlist name followed by the
> list of songs, and that is the summary block at the bottom. It will read:
>
> `Evening Chill: Africa, Sunset`
> `Road Trip: Africa, Bohemian Rhapsody, Gimme Shelter`
> `Workout:` followed by the three songs in whatever order they were shuffled into.
>
> The Workout line is deliberately different every time, because I shuffled that playlist
> a moment ago. That is the proof I mentioned: the shuffle changed the *saved* order, not
> just what the screen happened to show.
>
> Above the summary is the full readable report — a table per playlist with singer and
> genre, so the file is useful to a person, not just to a program."

---

### 9:00 – 10:30 · Features 11–13 and the import

**Feature 11 — show everything.**

⌨ (Enter) `11`

👁 Every playlist with its songs, then the totals line.

🗣
> "Feature eleven is the overview — every playlist and every song, plus the totals."

**Feature 12 — import (the "download" requirement).**

⌨ (Enter) `12` → `samples/road_trip.txt`

👁 `[OK] Read 2 playlists from 'samples/road_trip.txt'.` and counts of added/skipped.

🗣
> "Feature twelve is the download requirement: importing playlists from a file. It reads
> text, CSV or JSON. It *merges* rather than overwrites — if a playlist name already
> exists, the songs are added to it, and songs already there are skipped, so I can never
> lose data by importing twice.
>
> Watch the count: seven songs added, two duplicates skipped. Those two are 'Bohemian
> Rhapsody' and 'Africa', which were already in Road Trip. Road Trip grew from three
> songs to seven instead of being replaced, and it also created the new 'Coastal Drive'
> playlist from the file."

**Feature 13 — create an empty playlist.**

⌨ (Enter) `13` → `Demo List`

👁 `[OK] Created playlist 'Demo List'.`

🗣
> "Feature thirteen creates an empty playlist, ready to fill."

⌨ (Enter) `0` to sign out.

👁 `Signed out. Goodbye!`

---

### 10:30 – 12:30 · Testing

⌨
```bash
python3 -m pytest -q
```

👁 `265 passed in 0.9s`

🗣
> "The brief asks for at least five features tested automatically. There are 265 tests.
>
> They are layered. Unit tests check each rule on its own — for example that three wrong
> passwords start the lock, and that 'Track 2' sorts before 'Track 10'.
>
> Then there are whole-menu tests: a fake console feeds scripted answers in and checks
> what is printed, so a complete session is tested without a keyboard.
>
> Then there are tests that run the real program as a subprocess, which is the closest to
> what you have just watched."

⌨
```bash
python3 -m pytest -q --cov=playlist_sorter --cov-report=term
```

👁 Coverage table — total 100%.

🗣
> "Statement coverage is 99 percent. Every module is at 100 except the menu, which is at
> 99 — and even there, no statements are missed. The only two gaps are partial branches:
> the menu's while-loop always leaves through its break, never its condition, and there is
> a defensive 'unknown format' error in the export that cannot be reached because the
> format is chosen from a fixed list.
>
> One thing worth saying: writing the tests found a real bug. Saving to a path that was a
> folder crashed with a raw Python error instead of my friendly message, because the
> backup copy ran outside the error handler. I moved it inside. That is the value of the
> testing — it caught something I would not have tried by hand."

---

### 12:30 – 14:00 · Critical reflection

👁 Back to the terminal, menu visible.

🗣
> "Finally, an honest reflection on what I built.
>
> **The strengths.** First, the separation of concerns: `ui.py` never touches a file and
> `models.py` never prints, which made the whole thing testable and made the 265 tests
> possible. Second, the small details that make it feel finished rather than a checklist:
> natural number sorting, case-insensitive duplicate matching, atomic saves that keep a
> backup so a crash mid-write cannot corrupt the data. Third, the error messages name the
> problem and the way out — if I ask for a playlist that does not exist, it lists the ones
> that do.
>
> **The weaknesses.** I want to be specific about three.
>
> The first is that the lock is stored in a plain text file, `data/lock.txt`, so a user
> who can open the project folder could delete that file and get a fresh set of three
> attempts. Storing it somewhere the user cannot edit would fix it — on a real system that
> would be a server, not the user's own disk. I kept the file because it is what makes the
> lock survive a restart, and it is easy to show in the demonstration.
>
> The second is that genre is free text. There is a suggested list on screen, but I do not
> enforce it, so 'Rock', 'rock' and 'Rock!!' become three different genres and the data is
> less tidy than it could be.
>
> The third is that the on-screen and exported tables truncate long values with '...' so
> the columns stay lined up. The full name is still kept in the data and still appears in
> the summary lines, but in the table a very long song title gets shortened. If I had more
> time I would wrap the text instead of truncating.
>
> Overall, the system does everything the brief asks, and I am most confident in the parts
> where I tested the failure cases rather than only the happy path."

---

### 14:00 – 14:30 · Close

🗣
> "To summarise: this is a console playlist manager with authentication, full add, edit
> and delete control, duplicate detection across playlists, natural sorting, shuffling,
> and import and export in three formats — built as eight focused modules, documented
> throughout, and covered by 265 automated tests. Thank you for watching."

👁 Stop recording.

---

## Part C — Your exact keystroke card

Print this or keep it on a second screen. This is the whole session in order.

```text
# start            python3 demo/prepare_demo.py
#                  python3 -m playlist_sorter

user123              wrongpass          <-- 1 deliberate failure
user123              Givemetheykey123   <-- success

1                    Road Trip
                     Gimme Shelter
                     The Rolling Stones
                     Rock
                     [Enter]

2                    Road Trip
                     Gimme Shelter
                     [Enter] [Enter]    <-- keep name and singer
                     Classic Rock

3                    Chill Vibes
                     Evening Chill

5                    Road Trip
                     Hotel California

6                    <-- duplicate report

7                    <-- sort playlists

8                    1                  <-- all playlists
6                    <-- show duplicates again if you want

9                    2   Workout        <-- shuffle one playlist

10                   1   1   [Enter]    <-- all, text, default path

11                   <-- show everything

12                   samples/road_trip.txt

13                   Demo List              <-- empty playlist

4                    Coastal Drive          <-- 3 songs, from the import
                     y                     <-- confirm the delete

0                    <-- sign out
```

Every pause prompt is just **Enter**. If you ever get lost, type `0` to sign out cleanly
and start the take again.

> **Why `Coastal Drive` and not `Demo List` for option 4?** Because `Demo List` is empty.
> Deleting it shows *"and its 0 songs"*, which does not demonstrate the part of the brief
> that matters — that removing a playlist removes **all its songs too**. `Coastal Drive`
> was created by the import and has 3 songs, so the message reads *"Delete 'Coastal Drive'
> and its 3 songs?"* and proves the point. You are deleting an imported copy, not your
> original work, and `python3 demo/prepare_demo.py` rebuilds everything anyway.

---

## Part D — Marking-scheme checklist

Tick each row before you submit the video. The demonstration is 35% and a missing feature
is a deduction.

| Requirement | Shown at | Covered? |
|---|---|---|
| Clear view of the source code | 0:50–2:20 | ☐ |
| Modules / OOP explained | 0:50–2:20 | ☐ |
| Login + wrong details retry | 2:20–3:30 | ☐ |
| Lock after 3 failures | mention at 2:20 (see note) | ☐ |
| 1. Add song (name/singer/genre) | 3:30 | ☐ |
| 2. Change song details | 4:00 | ☐ |
| 3. Rename playlist | 4:20 | ☐ |
| 4. Remove playlist + its songs | 9:50 (see below) | ☐ |
| 5. Remove song from playlist | 4:50 | ☐ |
| 6. Duplicates across playlists | 5:00–6:00 | ☐ |
| 7. Sort playlists by name | 6:00 | ☐ |
| 8. Sort songs by name | 6:20 | ☐ |
| 9. Shuffle songs | 6:45 | ☐ |
| 10. Export to readable file | 7:00–9:00 | ☐ |
| 11. Numbered menu interface | shown every screen | ☐ |
| Download/import from a file | 9:40 | ☐ |
| Automated testing | 10:30–12:30 | ☐ |
| Critical reflection | 12:30–14:00 | ☐ |

### Two things the script above leaves optional — do not skip them

**Option 4 (remove a playlist with all its songs)** is in the marking checklist and the
main script above does not include it. Do it on camera, at the very end of the session,
straight after the import, on the playlist the import created:

⌨ `4` → `Coastal Drive` → `y`

👁 `Delete 'Coastal Drive' and its 3 songs? [y/N]:` then
`[OK] Removed 'Coastal Drive' and 3 songs.`

🗣
> "Feature four removes a whole playlist and every song in it. It asks for confirmation
> first, because this is the one destructive action that cannot be undone — and notice the
> message counts how many songs will go with it. Three songs, one action."

Then run `python3 demo/prepare_demo.py` again if you want to reset for another take.

> If you would rather show the *safer* branch too, answer `n` instead of `y`: it prints
> `Nothing was removed.` That demonstrates the confirmation actually guards the data. Ten
> seconds, and it is a good detail — but make sure you still show at least one real delete,
> or the marker cannot see that feature 4 works.

**The lock-out.** Rather than wasting 3 minutes of video typing wrong passwords, show it
in about 15 seconds with a tiny throwaway script — this is honest and very convincing:

```bash
python3 - <<'PY'
import sys; sys.path.insert(0, ".")
from playlist_sorter.auth import Login
login = Login()
for n in range(1, 4):
    try:
        login.attempt("user123", "wrong")
    except Exception as e:
        print(f"attempt {n}: {e}")
print("locked:", login.locked, "| seconds left:", login.seconds_locked())
PY
```

👁
```
attempt 1: Wrong password. Please try again.
attempt 2: Wrong password. Please try again.
attempt 3: Wrong password. Please try again.
locked: True | seconds left: 301
```

🗣
> "Three failures and the account locks. I am showing this through the class directly
> rather than typing three wrong passwords, because the lock is five real minutes and I
> did not want to spend the video waiting. The test suite also covers this — and it passes
> in a fake clock so it does not wait either."

---

## Part E — Troubleshooting while recording

| Problem | Fix |
|---|---|
| `No module named playlist_sorter` | You are in the wrong folder. `cd Music-App` first. |
| Menu has leftover data from a previous take | `python3 demo/prepare_demo.py` |
| You typed a wrong answer and are stuck | Type `0` at a menu prompt, or `Ctrl-C`, then restart the take. |
| Text too small on playback | Increase terminal and editor font size, re-record. |
| You forgot a feature | You do not need one perfect take. Record 0:00–7:00, then 7:00–end, and join them — but keep each segment continuous. |
| Colour codes look odd | Record in the real terminal, not through a pipe or a file redirect. |
| Microphone too quiet | Record a 10-second test and listen back before the full take. |

---

## Part F — What scores well, and what does not

From the marking scheme, the top band asks for a demonstration that is *"perfect, clear,
relevant, coherent and logically structured, showing all the implemented features, source
code explanation within the required allocated time."*

**Scores well**

- Naming the feature number as you use it ("feature six finds duplicated songs"). It makes
  the marker's checklist trivial to tick.
- Pointing at the exact line of code, not just scrolling.
- Saying why, not just what: "I chose a hash so the password is never in the source."
- Admitting real weaknesses with a concrete fix. This is the reflection marks.
- One continuous session, so the marker sees the features genuinely work together.

**Loses marks**

- Silence, or reading the script flatly without looking at the screen.
- Skipping a feature because it seems minor. Every one is worth marks.
- Vague reflection ("it could be improved"). Name the flaw, name the fix.
- Showing code you cannot explain if asked about it afterwards.
- Going over 15 minutes — the script above is timed to ~14 to leave room.
