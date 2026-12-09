"""Tests that run the real program, as a user would, from a terminal.

These start ``python -m playlist_sorter`` and feed it answers on standard
input, which checks the command line, the login screen and the menu together.
"""

import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def run_program(answers, data_file):
    """Start the program and return its output."""
    result = subprocess.run(
        [sys.executable, "-m", "playlist_sorter", "--data", str(data_file), "--no-colour"],
        input="\n".join(answers) + "\n",
        capture_output=True,
        text=True,
        cwd=PROJECT_ROOT,
        timeout=60,
    )
    return result


def test_the_program_starts_and_shows_the_login_screen(tmp_path):
    result = run_program(["user123", "Givemetheykey123", "0"], tmp_path / "library.json")
    assert result.returncode == 0
    assert "Username" in result.stdout
    assert "MUSIC PLAYLIST SORTER" in result.stdout


def test_the_wrong_password_is_rejected(tmp_path):
    result = run_program(["user123", "wrong", "0"], tmp_path / "library.json")
    assert "Wrong password" in result.stdout


def test_three_failures_lock_the_account(tmp_path):
    answers = ["user123", "wrong"] * 3
    result = run_program(answers, tmp_path / "library.json")
    assert "locked for 5 minutes" in result.stdout
    assert result.returncode == 1


def test_a_playlist_survives_a_restart(tmp_path):
    data = tmp_path / "library.json"

    # First run: create a playlist and add a song.
    run_program(
        ["user123", "Givemetheykey123", "1", "Road Trip", "Africa", "Toto", "Rock", "0"],
        data,
    )
    assert data.exists()

    # Second run: the song is still listed.
    result = run_program(["user123", "Givemetheykey123", "11", "0"], data)
    assert "Africa" in result.stdout


def test_export_from_the_command_line(tmp_path):
    data = tmp_path / "library.json"
    out = tmp_path / "report.txt"

    run_program(
        ["user123", "Givemetheykey123", "1", "Road Trip", "Africa", "Toto", "Rock", "0"],
        data,
    )
    run_program(
        ["user123", "Givemetheykey123", "10", "1", "1", str(out), "0"],
        data,
    )

    assert out.exists()
    assert "Road Trip: Africa" in out.read_text(encoding="utf-8")


def test_a_broken_data_file_is_reported(tmp_path):
    data = tmp_path / "library.json"
    data.write_text("{ not json", encoding="utf-8")
    result = run_program(["user123", "Givemetheykey123", "0"], data)
    assert result.returncode == 2
    assert "not valid JSON" in result.stdout


def test_importing_the_sample_file(tmp_path):
    sample = PROJECT_ROOT / "samples" / "road_trip.txt"
    result = run_program(
        ["user123", "Givemetheykey123", "12", str(sample), "0"],
        tmp_path / "library.json",
    )
    assert "songs added" in result.stdout
