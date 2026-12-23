"""Tests for the login screen logic: credentials and the lock-out."""

from datetime import datetime, timedelta

import pytest

from playlist_sorter.auth import MAX_ATTEMPTS, Login, hash_password
from playlist_sorter.errors import AuthError

RIGHT_USER = "user123"
RIGHT_PASSWORD = "Givemetheykey123"


class FakeClock:
    """A clock the tests can move forward instantly."""

    def __init__(self):
        self.time = datetime(2026, 1, 1, 9, 0, 0)

    def __call__(self):
        return self.time

    def wait(self, minutes):
        self.time += timedelta(minutes=minutes)


def test_hash_password_is_sha256():
    """The hash is plain SHA-256 of the password (checked against a known value)."""
    # A known value, printed with: hashlib.sha256(b"abc")
    assert hash_password("abc") == (
        "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    )


def test_correct_details_sign_the_user_in():
    """Correct details sign the user in."""
    login = Login(FakeClock())
    assert login.attempt(RIGHT_USER, RIGHT_PASSWORD) is True
    assert login.signed_in is True


def test_the_username_ignores_spaces_around_it():
    """The username ignores spaces around it."""
    login = Login(FakeClock())
    assert login.attempt("  user123  ", RIGHT_PASSWORD) is True


def test_the_username_must_match_the_capitals():
    """The username must match the capitals."""
    # The brief gives the account as user123, so "USER123" is not the same
    # username and must be refused.
    login = Login(FakeClock())
    with pytest.raises(AuthError):
        login.attempt("USER123", RIGHT_PASSWORD)
    assert login.signed_in is False
    assert login.failed_attempts == 1


def test_a_wrong_password_is_rejected():
    """A wrong password is rejected."""
    login = Login(FakeClock())
    with pytest.raises(AuthError):
        login.attempt(RIGHT_USER, "wrong")
    assert login.signed_in is False


def test_a_wrong_username_is_rejected():
    """A wrong username is rejected."""
    login = Login(FakeClock())
    with pytest.raises(AuthError):
        login.attempt("someone", RIGHT_PASSWORD)


def test_blank_details_are_rejected():
    """Blank details are rejected."""
    login = Login(FakeClock())
    with pytest.raises(AuthError):
        login.attempt("", "")


def test_failed_attempts_are_counted():
    """Each wrong attempt adds one to the failure count."""
    login = Login(FakeClock())
    for _ in range(2):
        with pytest.raises(AuthError):
            login.attempt(RIGHT_USER, "wrong")
    assert login.failed_attempts == 2
    assert login.locked is False


def test_three_failures_lock_the_account():
    """The third failure in a row starts the five-minute lock."""
    login = Login(FakeClock())
    for _ in range(MAX_ATTEMPTS):
        with pytest.raises(AuthError):
            login.attempt(RIGHT_USER, "wrong")
    assert login.locked is True


def test_a_locked_account_rejects_even_the_right_password():
    """A locked account rejects even the right password."""
    login = Login(FakeClock())
    for _ in range(MAX_ATTEMPTS):
        with pytest.raises(AuthError):
            login.attempt(RIGHT_USER, "wrong")
    with pytest.raises(AuthError) as error:
        login.attempt(RIGHT_USER, RIGHT_PASSWORD)
    assert "locked" in str(error.value).lower()


def test_the_lock_lasts_five_minutes():
    """The lock lasts five minutes."""
    clock = FakeClock()
    login = Login(clock)
    for _ in range(MAX_ATTEMPTS):
        with pytest.raises(AuthError):
            login.attempt(RIGHT_USER, "wrong")

    assert login.seconds_locked() == 5 * 60 + 1

    clock.wait(4)
    assert login.locked is True

    clock.wait(1)
    assert login.locked is False


def test_the_account_works_again_after_the_lock_ends():
    """The right details work again once the five minutes have passed."""
    clock = FakeClock()
    login = Login(clock)
    for _ in range(MAX_ATTEMPTS):
        with pytest.raises(AuthError):
            login.attempt(RIGHT_USER, "wrong")
    clock.wait(6)
    assert login.attempt(RIGHT_USER, RIGHT_PASSWORD) is True


def test_a_successful_login_clears_the_failures():
    """A successful login clears the failures."""
    login = Login(FakeClock())
    with pytest.raises(AuthError):
        login.attempt(RIGHT_USER, "wrong")
    login.attempt(RIGHT_USER, RIGHT_PASSWORD)
    assert login.failed_attempts == 0


def test_signing_out_clears_the_signed_in_flag():
    """Signing out clears the signed-in flag."""
    login = Login(FakeClock())
    login.attempt(RIGHT_USER, RIGHT_PASSWORD)
    login.sign_out()
    assert login.signed_in is False


# ---------------------------------------------------------------------------
# The saved lock: closing the program must not give a fresh set of attempts
# ---------------------------------------------------------------------------
def test_the_lock_is_written_to_the_lock_file(tmp_path):
    """The lock is written to the lock file."""
    lock_file = tmp_path / "lock.txt"
    login = Login(FakeClock(), lock_file=str(lock_file))
    for _ in range(MAX_ATTEMPTS):
        with pytest.raises(AuthError):
            login.attempt(RIGHT_USER, "wrong")

    assert lock_file.exists()
    # The file holds the time the lock ends, so the next run knows when.
    assert lock_file.read_text(encoding="utf-8").strip() == "2026-01-01T09:05:00"


def test_a_saved_lock_is_still_locked_after_a_restart(tmp_path):
    """A saved lock is still locked after a restart."""
    lock_file = tmp_path / "lock.txt"
    clock = FakeClock()
    first = Login(clock, lock_file=str(lock_file))
    for _ in range(MAX_ATTEMPTS):
        with pytest.raises(AuthError):
            first.attempt(RIGHT_USER, "wrong")

    # The program is closed and opened again one minute later.
    clock.wait(1)
    second = Login(clock, lock_file=str(lock_file))

    assert second.locked is True
    assert second.seconds_locked() == 4 * 60 + 1
    with pytest.raises(AuthError):
        second.attempt(RIGHT_USER, RIGHT_PASSWORD)


def test_a_saved_lock_wears_off_by_itself(tmp_path):
    """A saved lock wears off by itself."""
    lock_file = tmp_path / "lock.txt"
    clock = FakeClock()
    first = Login(clock, lock_file=str(lock_file))
    for _ in range(MAX_ATTEMPTS):
        with pytest.raises(AuthError):
            first.attempt(RIGHT_USER, "wrong")

    # More than five minutes pass before the program is opened again.
    clock.wait(10)
    second = Login(clock, lock_file=str(lock_file))

    assert second.locked is False
    assert second.attempt(RIGHT_USER, RIGHT_PASSWORD) is True
    # The old file is tidied away once the lock has ended.
    assert lock_file.exists() is False


def test_a_damaged_lock_file_means_no_lock(tmp_path):
    """A damaged lock file means no lock."""
    lock_file = tmp_path / "lock.txt"
    lock_file.write_text("not a date", encoding="utf-8")
    login = Login(FakeClock(), lock_file=str(lock_file))
    assert login.locked is False
    assert login.attempt(RIGHT_USER, RIGHT_PASSWORD) is True


def test_a_missing_lock_file_means_no_lock(tmp_path):
    """A missing lock file means no lock."""
    login = Login(FakeClock(), lock_file=str(tmp_path / "lock.txt"))
    assert login.locked is False


def test_the_lock_file_is_removed_after_signing_in(tmp_path):
    """The lock file is removed after signing in."""
    lock_file = tmp_path / "lock.txt"
    clock = FakeClock()
    login = Login(clock, lock_file=str(lock_file))
    for _ in range(MAX_ATTEMPTS):
        with pytest.raises(AuthError):
            login.attempt(RIGHT_USER, "wrong")
    clock.wait(6)

    assert login.attempt(RIGHT_USER, RIGHT_PASSWORD) is True
    assert lock_file.exists() is False


def test_a_lock_file_that_cannot_be_written_still_locks_the_account(tmp_path):
    """A lock file that cannot be written still locks the account."""
    # The lock's folder is really a file, so the lock cannot be saved at all.
    # That must not stop the account being locked.
    blocker = tmp_path / "data"
    blocker.write_text("not a folder", encoding="utf-8")
    lock_file = blocker / "lock.txt"
    login = Login(FakeClock(), lock_file=str(lock_file))

    for _ in range(MAX_ATTEMPTS):
        with pytest.raises(AuthError):
            login.attempt(RIGHT_USER, "wrong")

    assert login.locked is True
    with pytest.raises(AuthError, match="Account locked"):
        login.attempt(RIGHT_USER, RIGHT_PASSWORD)


def test_a_lock_file_that_cannot_be_deleted_does_not_stop_signing_in(tmp_path):
    """A lock file that cannot be deleted does not stop signing in."""
    # Same trick: the lock's folder is a file, so the old lock cannot be
    # deleted.  Signing in after a lock has run out must still work.
    blocker = tmp_path / "data"
    blocker.write_text("not a folder", encoding="utf-8")
    lock_file = blocker / "lock.txt"
    login = Login(FakeClock(), lock_file=str(lock_file))

    assert login.attempt(RIGHT_USER, RIGHT_PASSWORD) is True
    assert login.signed_in is True
