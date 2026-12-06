"""Integration tests for the command-line entry point.

These run the application as a *subprocess* (``python -m playlist_sorter``) so
they verify what a marker actually types in a terminal: argument parsing, real
``stdin``/``stdout`` wiring, exit codes and process-level behaviour.  They are
slower than the in-process tests but prove the packaged program really runs.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
VALID_USER = "user123"
VALID_PASSWORD = "Givemetheykey123"


def run_cli(args: list[str], stdin_text: str, timeout: int = 60) -> subprocess.CompletedProcess:
    """Run ``python -m playlist_sorter`` with the given args and stdin."""
    return subprocess.run(
        [sys.executable, "-m", "playlist_sorter", *args],
        input=stdin_text,
        capture_output=True,
        text=True,
        timeout=timeout,
        cwd=str(PROJECT_ROOT),
        env={"PYTHONPATH": str(PROJECT_ROOT), "PATH": "/usr/bin:/bin:/usr/local/bin"},
    )


class TestCliSmoke:
    """The program must start, authenticate and exit with meaningful codes."""

    def test_help_flag_documents_options(self):
        result = run_cli(["--help"], "")
        assert result.returncode == 0
        assert "--data" in result.stdout
        assert "--ephemeral" in result.stdout

    def test_full_session_show_and_quit(self):
        result = run_cli(
            ["--ephemeral", "--no-colour"],
            f"{VALID_USER}\n{VALID_PASSWORD}\n14\n\n11\n\n0\n",
        )
        assert result.returncode == 0, result.stderr
        assert "Login successful" in result.stdout
        assert "Loaded demo library" in result.stdout
        assert "Bohemian Rhapsody" in result.stdout
        assert "Goodbye" in result.stdout
        assert result.stderr == "", "no tracebacks or warnings expected"

    def test_invalid_credentials_are_rejected(self):
        result = run_cli(
            ["--ephemeral", "--no-colour"],
            f"{VALID_USER}\nwrong\n{VALID_USER}\n{VALID_PASSWORD}\n0\n",
        )
        assert result.returncode == 0
        assert "Invalid credentials" in result.stdout
        assert "2 attempts remaining" in result.stdout
        assert "Login successful" in result.stdout

    def test_lockout_exits_with_code_1(self):
        result = run_cli(
            ["--ephemeral", "--no-colour"],
            f"{VALID_USER}\nbad\n{VALID_USER}\nbad\n{VALID_USER}\nbad\n",
        )
        assert result.returncode == 1
        assert "Account locked" in result.stdout

    def test_eof_does_not_produce_a_traceback(self):
        result = run_cli(["--ephemeral", "--no-colour"], "")
        assert result.returncode == 0
        assert "Traceback" not in result.stderr


class TestCliPersistence:
    """A real data file must be created, read back and modified."""

    def test_changes_survive_process_restart(self, tmp_path: Path):
        data = tmp_path / "library.json"
        first = run_cli(
            ["--data", str(data), "--no-colour"],
            f"{VALID_USER}\n{VALID_PASSWORD}\n13\nFresh Mix\n\n"
            "1\nFresh Mix\nAfrica\nToto\nRock\n\n0\n",
        )
        assert first.returncode == 0, first.stderr
        assert data.is_file()

        document = json.loads(data.read_text(encoding="utf-8"))
        assert document["playlists"][0]["name"] == "Fresh Mix"
        assert document["playlists"][0]["songs"][0]["name"] == "Africa"

        # Option 11 is "Show all playlists and songs" in the renumbered menu.
        second = run_cli(
            ["--data", str(data), "--no-colour"],
            f"{VALID_USER}\n{VALID_PASSWORD}\n11\n\n0\n",
        )
        assert second.returncode == 0
        assert "Fresh Mix" in second.stdout
        assert "Africa" in second.stdout

    def test_import_export_round_trip_via_cli(self, tmp_path: Path):
        data = tmp_path / "library.json"
        sample = PROJECT_ROOT / "samples" / "road_trip.txt"
        exported = tmp_path / "out.txt"

        result = run_cli(
            ["--data", str(data), "--no-colour"],
            f"{VALID_USER}\n{VALID_PASSWORD}\n"
            f"12\n{sample}\n\n"
            f"10\n1\n1\n{exported}\n\n0\n",
        )
        assert result.returncode == 0, result.stderr
        assert exported.is_file()
        text = exported.read_text(encoding="utf-8")
        assert "Road Trip" in text
        assert "Bohemian Rhapsody" in text
        assert "MUSIC PLAYLIST SORTER" in text

    def test_corrupt_data_file_reports_cleanly(self, tmp_path: Path):
        data = tmp_path / "library.json"
        data.write_text("{ not valid json", encoding="utf-8")
        result = run_cli(["--data", str(data), "--no-colour"], "")
        assert result.returncode == 2
        assert "invalid JSON" in result.stdout + result.stderr
        assert "Traceback" not in result.stderr

    def test_ephemeral_mode_writes_no_file(self, tmp_path: Path):
        data = tmp_path / "should-not-exist.json"
        result = run_cli(
            ["--ephemeral", "--data", str(data), "--no-colour"],
            f"{VALID_USER}\n{VALID_PASSWORD}\n14\n\n0\n",
        )
        assert result.returncode == 0
        assert not data.exists()


class TestDemoScript:
    """The recorded-demo helper must run unattended and exit cleanly."""

    def test_demo_script_runs_all_features(self, tmp_path: Path):
        result = subprocess.run(
            [sys.executable, str(PROJECT_ROOT / "demo" / "demo_run.py"), "--outdir", str(tmp_path)],
            capture_output=True,
            text=True,
            timeout=120,
            cwd=str(PROJECT_ROOT),
            env={"PYTHONPATH": str(PROJECT_ROOT), "PATH": "/usr/bin:/bin:/usr/local/bin"},
        )
        assert result.returncode == 0, result.stderr
        assert "DEMONSTRATION" in result.stdout.upper()
        # The demo exports a report file it can show during the recording.
        assert list(tmp_path.glob("*.txt")), "demo should export at least one text report"
