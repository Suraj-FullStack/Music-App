"""Tests for playlist import (3 formats) and readable export reports."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from playlist_sorter.errors import ImportFileError, ValidationError
from playlist_sorter.fileio import (
    PlaylistExporter,
    PlaylistImporter,
    parse_playlist_csv,
    parse_playlist_file,
    parse_playlist_json,
    parse_playlist_text,
    sort_playlists_by_name,
)
from playlist_sorter.models import Library, Playlist, Song


# ---------------------------------------------------------------------------
# Text format parsing
# ---------------------------------------------------------------------------
class TestParseText:
    """The documented ``Playlist:`` + ``song | singer | genre`` grammar."""

    VALID = (
        "# a comment line\n"
        "\n"
        "Playlist: Road Trip\n"
        "Bohemian Rhapsody | Queen | Rock\n"
        "Hotel California | Eagles | Rock\n"
        "\n"
        "Playlist: Chill Vibes\n"
        "Weightless | Marconi Union | Ambient\n"
    )

    def test_parses_multiple_playlists_with_counts(self):
        report = parse_playlist_text(self.VALID, source_name="trips.txt")
        assert report.playlist_count == 2
        assert report.song_count == 3
        assert [p.name for p in report.playlists] == ["Road Trip", "Chill Vibes"]
        assert report.playlists[0].songs[0].name == "Bohemian Rhapsody"

    def test_genre_defaults_to_unknown_when_omitted(self):
        report = parse_playlist_text("Playlist: Mix\nAfrica | Toto\n")
        assert report.playlists[0].songs[0].genre == "Unknown"

    def test_tab_separator_is_accepted(self):
        report = parse_playlist_text("Playlist: Mix\nAfrica\tToto\tRock\n")
        song = report.playlists[0].songs[0]
        assert (song.name, song.singer, song.genre) == ("Africa", "Toto", "Rock")

    def test_songs_before_any_header_use_the_file_name(self):
        report = parse_playlist_text("Africa | Toto | Rock\n", source_name="africa.txt")
        assert report.playlists[0].name == "africa"
        assert report.song_count == 1

    def test_explicit_default_playlist_overrides_file_name(self):
        report = parse_playlist_text(
            "Africa | Toto | Rock\n", source_name="x.txt", default_playlist="Unsorted"
        )
        assert report.playlists[0].name == "Unsorted"

    def test_blank_and_comment_lines_are_ignored(self):
        report = parse_playlist_text(
            "# header\n\nPlaylist: Mix\n\n# note\nAfrica | Toto | Rock\n\n",
        )
        assert report.song_count == 1

    def test_malformed_line_is_skipped_and_reported_with_line_number(self):
        report = parse_playlist_text(
            "Playlist: Mix\nAfrica | Toto | Rock\nJustATitle\n",
        )
        assert report.song_count == 1
        assert report.has_issues
        assert report.issues[0].line_number == 3
        assert "song name | singer" in report.issues[0].message

    def test_duplicate_lines_are_skipped_not_fatal(self):
        report = parse_playlist_text(
            "Playlist: Mix\nAfrica | Toto | Rock\nafrica | toto | Pop\n"
        )
        assert report.song_count == 1
        assert report.has_issues
        assert "already" in report.issues[0].message

    def test_too_many_fields_is_reported(self):
        report = parse_playlist_text(
            "Playlist: Mix\nGood Song | Artist | Rock\nAfrica | Toto | Rock | 1982\n"
        )
        # The good line survives; the over-separated line is skipped and
        # explained rather than aborting the whole import.
        assert report.song_count == 1
        assert report.issues[0].line_number == 3
        assert "too many" in report.issues[0].message

    def test_empty_playlist_header_is_reported_and_songs_recover(self):
        # An empty header is recoverable: it is reported, and following songs
        # fall back to the file-derived playlist instead of being lost.
        report = parse_playlist_text("Playlist:\nAfrica | Toto | Rock\n")
        assert report.has_issues
        assert "empty playlist name" in report.issues[0].message
        assert report.song_count == 1
        assert report.playlists[0].name == "Imported Playlist"

    def test_file_with_no_parseable_content_raises(self):
        with pytest.raises(ImportFileError, match="No playlists could be read"):
            parse_playlist_text("this file is nonsense\n")

    def test_summary_mentions_playlists_and_songs(self):
        report = parse_playlist_text(self.VALID, source_name="trips.txt")
        summary = report.summary()
        assert "2 playlists" in summary
        assert "3 songs" in summary
        assert "trips.txt" in summary


class TestParseCsv:
    """CSV import locates columns by header name and inherits playlist cells."""

    CSV = (
        "playlist,song,singer,genre\n"
        "Road Trip,Africa,Toto,Rock\n"
        ",Fast Car,Tracy Chapman,Folk\n"  # inherits previous playlist
        "Chill,Weightless,Marconi Union,Ambient\n"
    )

    def test_parses_rows_and_inherits_playlist(self):
        report = parse_playlist_csv(self.CSV, source_name="x.csv")
        assert report.playlist_count == 2
        road = next(p for p in report.playlists if p.name == "Road Trip")
        assert [s.name for s in road.songs] == ["Africa", "Fast Car"]

    def test_header_is_case_insensitive_and_accepts_aliases(self):
        report = parse_playlist_csv(
            "Playlist,Title,Artist,Type\nMix,Nightcall,Kavinsky,Synthwave\n"
        )
        assert report.playlists[0].songs[0].singer == "Kavinsky"

    def test_missing_required_columns_raise(self):
        with pytest.raises(ImportFileError, match="must contain"):
            parse_playlist_csv("playlist,genre\nMix,Rock\n")

    def test_unrecognisable_header_raises(self):
        with pytest.raises(ImportFileError, match="no recognisable header"):
            parse_playlist_csv("a,b,c\n1,2,3\n")

    def test_empty_content_raises(self):
        with pytest.raises(ImportFileError, match="empty"):
            parse_playlist_csv("")

    def test_bad_row_is_reported_with_row_number(self):
        report = parse_playlist_csv(
            "playlist,song,singer,genre\nMix,Africa,,Rock\nMix,Good,Toto,Rock\n"
        )
        assert report.song_count == 1
        assert report.issues[0].line_number == 2


class TestParseJson:
    """JSON import accepts library documents and bare lists."""

    def test_parses_library_document(self):
        document = {
            "schema_version": 1,
            "playlists": [
                {"name": "Mix", "songs": [{"name": "A", "singer": "B", "genre": "C"}]}
            ],
        }
        report = parse_playlist_json(json.dumps(document))
        assert report.playlists[0].name == "Mix"
        assert report.song_count == 1

    def test_accepts_bare_list_of_playlists(self):
        report = parse_playlist_json(json.dumps([{"name": "Mix", "songs": []}]))
        assert report.playlist_count == 1

    def test_invalid_json_raises(self):
        with pytest.raises(ImportFileError, match="not valid JSON"):
            parse_playlist_json("{oops")

    def test_missing_playlists_key_raises(self):
        with pytest.raises(ImportFileError, match="playlists"):
            parse_playlist_json('{"other": 1}')


class TestParseFileDispatch:
    """Extension-based dispatch and file-system error handling."""

    def test_reads_txt_file(self, tmp_path: Path):
        path = tmp_path / "mix.txt"
        path.write_text("Playlist: Mix\nAfrica | Toto | Rock\n", encoding="utf-8")
        assert parse_playlist_file(path).song_count == 1

    def test_reads_playlist_extension(self, tmp_path: Path):
        path = tmp_path / "mix.playlist"
        path.write_text("Playlist: Mix\nAfrica | Toto | Rock\n", encoding="utf-8")
        assert parse_playlist_file(path).song_count == 1

    def test_reads_csv_and_json_by_extension(self, tmp_path: Path):
        csv_path = tmp_path / "mix.csv"
        csv_path.write_text("playlist,song,singer,genre\nMix,A,B,C\n", encoding="utf-8")
        assert parse_playlist_file(csv_path).song_count == 1

        json_path = tmp_path / "mix.json"
        json_path.write_text(
            json.dumps({"playlists": [{"name": "Mix", "songs": [{"name": "A", "singer": "B"}]}]}),
            encoding="utf-8",
        )
        assert parse_playlist_file(json_path).song_count == 1

    def test_missing_file_raises_friendly_error(self, tmp_path: Path):
        with pytest.raises(ImportFileError, match="does not exist"):
            parse_playlist_file(tmp_path / "nope.txt")

    def test_directory_path_raises_friendly_error(self, tmp_path: Path):
        with pytest.raises(ImportFileError, match="is a folder"):
            parse_playlist_file(tmp_path)

    def test_non_utf8_file_raises_friendly_error(self, tmp_path: Path):
        path = tmp_path / "binary.txt"
        path.write_bytes(b"\xff\xfe\x00\x01bad")
        with pytest.raises(ImportFileError, match="UTF-8"):
            parse_playlist_file(path)

    def test_sample_files_in_repository_are_valid(self):
        # The bundled demonstration files must always import cleanly.
        samples = Path(__file__).resolve().parents[1] / "samples"
        for name in ("road_trip.txt", "chill_vibes.csv", "workout.json"):
            report = parse_playlist_file(samples / name)
            assert report.song_count >= 3, f"{name} should contain several songs"


# ---------------------------------------------------------------------------
# Merging
# ---------------------------------------------------------------------------
class TestImporterMerge:
    """Importing must add new playlists and merge into existing ones."""

    def test_new_playlists_are_created(self):
        library = Library()
        importer = PlaylistImporter(library)
        report = parse_playlist_text("Playlist: Mix\nA | B | C\n")
        result = importer.merge(report)
        assert result.created == ["Mix"]
        assert result.songs_added == 1
        assert "1 new playlist" in result.summary()

    def test_existing_playlist_is_merged_not_overwritten(self):
        library = Library()
        existing = library.create_playlist("Mix")
        existing.add_song(Song("Keep Me", "Artist", "Pop"))

        report = parse_playlist_text("Playlist: Mix\nAdded | Artist | Rock\n")
        result = PlaylistImporter(library).merge(report)

        assert result.updated == ["Mix"]
        assert len(library.get_playlist("Mix")) == 2
        assert {s.name for s in library.get_playlist("Mix")} == {"Keep Me", "Added"}

    def test_duplicate_songs_across_import_are_skipped_and_counted(self):
        library = Library()
        existing = library.create_playlist("Mix")
        existing.add_song(Song("Africa", "Toto", "Rock"))

        report = parse_playlist_text("Playlist: Mix\nAfrica | Toto | Rock\nNew | X | Y\n")
        result = PlaylistImporter(library).merge(report)

        assert result.songs_added == 1
        assert result.songs_skipped == 1
        assert len(library.get_playlist("Mix")) == 2

    def test_issue_lines_are_forwarded_to_the_result(self):
        library = Library()
        report = parse_playlist_text("Playlist: Mix\nAfrica | Toto | Rock\nbroken\n")
        result = PlaylistImporter(library).merge(report)
        assert result.issues and "line 3" in result.issues[0]


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------
class TestExporter:
    """The exported text must be complete, aligned and easy to read."""

    def build(self) -> Library:
        library = Library()
        road = library.create_playlist("Road Trip")
        road.add_song(Song("Bohemian Rhapsody", "Queen", "Rock"))
        road.add_song(Song("Africa", "Toto", "Rock"))
        empty = library.create_playlist("Empty One")
        return library

    def test_text_report_contains_header_totals_and_every_song(self):
        exporter = PlaylistExporter(self.build())
        text = exporter.to_text(generated_at="2026-01-01 09:00:00")
        assert "MUSIC PLAYLIST SORTER" in text
        assert "Playlists  : 2" in text
        assert "Songs      : 2" in text
        assert "PLAYLIST 1/2 : Road Trip" in text
        assert "Bohemian Rhapsody" in text and "Queen" in text
        assert "2026-01-01 09:00:00" in text

    def test_each_playlist_has_a_column_header_row(self):
        text = PlaylistExporter(self.build()).to_text()
        assert text.count("SONG") >= 2
        assert text.count("SINGER") >= 2

    def test_one_line_summary_has_playlist_name_then_songs(self):
        text = PlaylistExporter(self.build()).to_text()
        summary_lines = [ln for ln in text.splitlines() if ln.startswith("Road Trip:")]
        assert summary_lines, "expected a 'Playlist: songs' summary line"
        assert "Bohemian Rhapsody" in summary_lines[0]
        assert "Africa" in summary_lines[0]

    def test_empty_playlist_is_labelled_not_silently_dropped(self):
        text = PlaylistExporter(self.build()).to_text()
        assert "Empty One" in text
        assert "(no songs in this playlist)" in text

    def test_empty_library_export_is_explicit(self):
        text = PlaylistExporter(Library()).to_text()
        assert "No playlists to export." in text

    def test_export_subset_only_includes_requested_playlist(self):
        library = self.build()
        text = PlaylistExporter(library).to_text([library.get_playlist("Road Trip")])
        assert "Road Trip" in text
        assert "Empty One" not in text

    def test_lines_are_padded_to_a_consistent_width(self):
        text = PlaylistExporter(self.build()).to_text()
        # Every song row of the same playlist must be the same width so the
        # columns line up, and the singer must start at the header's offset.
        rows = [ln for ln in text.splitlines() if ln.startswith("    1  ") or ln.startswith("    2  ")]
        assert rows, "expected numbered table rows"
        assert len({len(row) for row in rows}) == 1, "table rows must share one width"
        header = next(ln for ln in text.splitlines() if "SONG" in ln and "SINGER" in ln)
        assert len(header) == len(rows[0])
        assert header.index("SINGER") == rows[0].index("Queen")

    def test_csv_export_has_header_and_one_row_per_song(self):
        csv_text = PlaylistExporter(self.build()).to_csv()
        lines = csv_text.strip().splitlines()
        assert lines[0] == "playlist,position,song,singer,genre"
        assert len(lines) == 4  # header + 2 songs + 1 empty-playlist marker

    def test_json_export_round_trips_through_the_importer(self):
        library = self.build()
        payload = PlaylistExporter(library).to_json()
        report = parse_playlist_json(payload)
        assert report.playlist_count == 2
        assert report.song_count == 2

    def test_export_to_file_writes_utf8_and_creates_parents(self, tmp_path: Path):
        target = tmp_path / "nested" / "report.txt"
        exporter = PlaylistExporter(self.build())
        written = exporter.export_to_file(target)
        assert written == target
        assert target.is_file()
        assert "Road Trip" in target.read_text(encoding="utf-8")

    @pytest.mark.parametrize(
        "filename, fmt, needle",
        [
            ("out.txt", "text", "MUSIC PLAYLIST SORTER"),
            ("out.csv", "csv", "playlist,position"),
            ("out.json", "json", '"schema_version"'),
        ],
    )
    def test_auto_format_from_extension(self, tmp_path: Path, filename, fmt, needle):
        exporter = PlaylistExporter(self.build())
        target = exporter.export_to_file(tmp_path / filename, fmt="auto")
        assert needle in target.read_text(encoding="utf-8")

    def test_unknown_format_raises(self, tmp_path: Path):
        with pytest.raises(ImportFileError, match="Unknown export format"):
            PlaylistExporter(self.build()).export_to_file(tmp_path / "x.txt", fmt="pdf")

    def test_unwritable_path_raises_friendly_error(self, tmp_path: Path):
        blocker = tmp_path / "blocker"
        blocker.write_text("file", encoding="utf-8")
        with pytest.raises(ImportFileError, match="Cannot write"):
            PlaylistExporter(self.build()).export_to_file(blocker / "x.txt")


class TestSortHelper:
    """``sort_playlists_by_name`` is used by exporters and the CLI."""

    def test_sorts_case_insensitively(self):
        playlists = [Playlist("zebra"), Playlist("Apple"), Playlist("mango")]
        assert [p.name for p in sort_playlists_by_name(playlists)] == ["Apple", "mango", "zebra"]
