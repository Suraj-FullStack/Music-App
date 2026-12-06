# 10-minute demonstration script

Copy this script almost word-for-word while screen-recording. It covers every
implemented feature, the source code, and the required critical reflection, in
the allotted ten minutes.

**Before you press record**

```bash
cd music_playlist_sorter
python3 demo/demo_run.py --outdir demo-out     # warms up demo-out/playlists.txt
python3 -m playlist_sorter --data demo/demo-library.json --no-colour
```

Open in a second window: `playlist_sorter/services.py` and
`playlist_sorter/auth.py` (for the code walk-through), and a text editor showing
`demo-out/playlists.txt`.

Login: **`user123` / `Givemetheykey123`**

---

## 0:00 – 0:30 · Introduction

> "This is my Music Playlist Sorter — a console application written in Python. It
> lets one authenticated user manage several playlists of songs, detect duplicated
> songs across playlists, sort and shuffle, and import or export playlist files.
>
> The code is organised into twelve shallow modules: a domain model, a service
> layer, a storage layer, file import/export, and a console presentation layer.
> There are **311 automated tests** covering 92% of statements. I'll demonstrate
> every one of the eleven required operations, then walk through the code and
> reflect on strengths and weaknesses."

---

## 0:30 – 1:30 · Authentication (5%)

*Run the program. Type `user123`, then a wrong password twice.*

> "The program first asks for credentials. The username and password are checked
> against the coursework account. Notice that after each failure it tells me how
> many attempts remain — here **2**, then **1**."

*Type the correct password.*

> "With correct credentials the menu appears immediately: 'Login successful', then
> the option list. The counter is reset to three."

*Quit. Restart. Type three wrong passwords.*

> "Three consecutive failures lock the account for five minutes — the program
> reports the lock and exits without ever showing the menu. That satisfies the
> brief's requirement. Importantly, the password is **never stored in plain text**:
> `auth.py` keeps only a PBKDF2-HMAC-SHA256 digest with 120 000 iterations and
> compares it with `hmac.compare_digest`, which is constant-time. The lock-out is
> driven by an injected clock, which is how the tests verify the exact
> five-minute boundary without waiting five minutes."

*Wait for the lock to expire in real terms, or demo the reset. Restart and log in.*

---

## 1:30 – 2:45 · Show library, add song, duplicate rejection, edit song

*Option **11**.*

> "Option eleven shows the whole library. Each playlist is a ruled section with a
> padded, aligned table: position, song, singer, genre. The footer confirms four
> playlists, eighteen songs and sixteen unique titles."

*Option **1**, playlist `Workout`, song `Lose Yourself`, singer `Eminem`, genre
`Hip-Hop`.*

> "Adding a song takes three attributes — name, singer and genre — all validated:
> blank fields are rejected, and whitespace is normalised, so double spaces become
> a single space."

*Option **1** again with the same song.*

> "The same song cannot be added twice. The comparison ignores case and
> punctuation, so 'lose yourself' would collide too. The message tells me to use
> 'change song details' instead."

*Option **2**, playlist `Workout`, song `Lose Yourself`, new name
`Lose Yourself (Soundtrack)`, keep singer, genre `Soundtrack`.*

> "Editing a song: pressing Enter keeps the existing value, so I only change what
> I want. Notice the detail lines show the before-and-after values, and the song's
> internal identifier is preserved, so it is genuinely the same record."

---

## 2:45 – 4:00 · Rename, remove song, remove playlist

*Option **3**, `Chill Vibes` → `Evening Chill`.*

> "Renaming a playlist keeps every song with it. Playlist names must stay unique
> ignoring case, so renaming to 'workout' would be rejected."

*Option **5**, playlist `Road Trip`, song `Fast Car`.*

> "Removing a song: I can type the song number, the exact title, or
> 'Title by Singer'. If a title matches two different singers — two covers of
> 'Hallelujah', say — the program reports the ambiguity instead of guessing."

*Option **13**, create `Scratch Pad`, then option **4**, `Scratch Pad`, confirm `y`.*

> "Removing a playlist asks for confirmation first, because it deletes the
> playlist **and every song inside it**. The result reports how many songs were
> deleted."

---

## 4:00 – 5:30 · Duplicate detection — the headline feature (option 6)

*Option **6**.*

> "This is the most interesting requirement: identify duplicated songs in one or
> more playlists and display all the playlists that contain a duplicate.
>
> The system found **two** duplicated songs: 'Africa' by Toto, and 'Bohemian
> Rhapsody' by Queen. For each one it lists every playlist it appears in, and the
> song's position in that playlist — 'Africa' is song 3 in Road Trip and song 5 in
> Late Night Drive. It then prints the summary line: 'Playlists containing a
> duplicated song: Late Night Drive, Road Trip'.
>
> Underneath, the matching key is the normalized title **plus** singer. So
> 'Hey Jude!' and 'hey jude' by 'the beatles' are correctly treated as the same
> song, while two different artists covering the same title are not. A song
> appearing in three playlists is reported as a single group, not three pairs."

---

## 5:30 – 7:00 · Sorting and shuffling (options 7, 8, 9)

*Option **7**.*

> "Sorting playlists by name, ascending. This is a *natural*, case-insensitive
> sort: 'Mix 2' comes before 'Mix 10', and a leading 'The' is ignored so 'The
> Beatles' files under B. Compare the order now — Chill Vibes, Late Night Drive,
> Road Trip, Workout — with the creation order at the start of the demo."

*Option **8**, all playlists.*

> "Sorting songs inside each playlist. Watch the playlist that contains 'Track 2'
> and 'Track 10' — Track 2 comes first, which a naive string sort would get wrong."

*Option **9**, single playlist `Road Trip`.*

> "Shuffling randomises the order but never loses a song. The random number
> generator is injected, which is why the automated test can shuffle with a fixed
> seed and assert the result is reproducible — a random feature that is still
> deterministic enough to test."

---

## 7:00 – 8:30 · Import and export (options 12 and 10)

*Option **12**, path `samples/road_trip.txt`.*

> "Downloading a playlist from a file. The text format is just 'Playlist:' headers
> with 'song | singer | genre' lines — but CSV and JSON are supported too.
>
> Two new playlists were created. Crucially, if a playlist with that name already
> existed it would be **merged**, not overwritten — new songs are appended and
> exact duplicates are skipped. And a malformed line is skipped with its line
> number rather than aborting the whole import."

*Option **10**, all playlists, plain text, path `demo-out/playlists.txt`.*

> "Exporting: the program previews the report on screen first, then writes it. Let
> me open the file."

*Switch to the text editor showing `demo-out/playlists.txt`.*

> "Each playlist gets a ruled section with an aligned table, and at the bottom —
> exactly as the brief requests — one line per playlist: the playlist name
> followed by the list of songs. The columns are padded with a Unicode-aware width
> calculation, so non-Latin titles still line up. CSV and JSON exports are also
> available."

---

## 8:30 – 10:00 · Source code walk-through and reflection

*Switch to the editor showing `services.py`.*

> "Structurally, the code is layered. `app.py` only translates menu choices into
> service calls — it contains no music logic. `services.py` has exactly one public
> method per menu option, and it is the only place that resolves 'which playlist
> did the user mean' and 'which song did they mean'. `models.py` owns every rule:
> field validation, the no-duplicates-within-a-playlist rule, and the duplicate
> detection algorithm. `storage.py` writes JSON atomically — it writes to a temp
> file, fsyncs, then `os.replace`, and rotates a `.bak` so a crash can never
> half-write the library. A corrupted file is renamed aside, never deleted.
>
> Every class and method has a docstring with parameters, return values and the
> exceptions it raises; complex expressions carry inline rationale."

*Switch to `auth.py`.*

> "This is where the password hashing lives. The digest is computed once at import
> and compared in constant time."

**Strengths**

> "Three things I'm pleased with: the **seam design** — because the clock, the
> random generator, the storage backend and the input/output all get injected,
> I could write 56 end-to-end tests that type keystrokes and check real output, and
> lock-out tests that run in microseconds. Second, **error handling** — every
> failure path produces a message that tells the user what to do next, and lists
> valid alternatives like the available playlist names. Third, **data safety** —
> atomic writes, backups, confirmation prompts, and corrupt-file quarantine."

**Weaknesses**

> "The weaknesses are equally clear. The account is a single hard-coded user, as
> the brief specifies, but a real product would need a user table with per-user
> salts. JSON storage is right for a single-user console tool but would not
> survive concurrent writers. The lock-out is in-memory, so closing the program
> clears it — the brief explicitly allows a message-only lock, but persisting it
> would be a one-line change. There is no undo; I mitigated that with confirmation
> prompts instead. Finally, the system manages metadata only — there's no audio
> playback."

> "That's all fourteen menu options demonstrated, plus 311 passing automated tests.
> Thank you."

---

## Timing cheat-sheet

| Time | Section | Menu options |
|---|---|---|
| 0:00 | Intro | — |
| 0:30 | Authentication | login, lock-out |
| 1:30 | Show / add / edit | 11, 1, 2 |
| 2:45 | Rename / remove | 3, 5, 13, 4 |
| 4:00 | Duplicates | 6 |
| 5:30 | Sort / shuffle | 7, 8, 9 |
| 7:00 | Import / export | 12, 10 |
| 8:30 | Code + reflection | source files |

## Talking points that earn the top band

1. Name the **design decision**, not just the behaviour ("the clock is injected
   *so that* the five-minute lock is testable").
2. Say the word **test** at least once per feature — the marker is awarding 10%
   for testing evidence.
3. State **strengths and weaknesses explicitly**, with the mitigation for each
   weakness.
4. When showing code, show the **docstring** — 5% of the marks are for source
   documentation.
5. Never skip a feature: the scheme deducts marks per undemonstrated feature.
