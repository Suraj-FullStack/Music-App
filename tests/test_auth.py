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
    # A known value, printed with: hashlib.sha256(b"abc")
    assert hash_password("abc") == (
        "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    )


def test_correct_details_sign_the_user_in():
    login = Login(FakeClock())
    assert login.attempt(RIGHT_USER, RIGHT_PASSWORD) is True
    assert login.signed_in is True


def test_the_username_ignores_spaces_around_it():
    login = Login(FakeClock())
    assert login.attempt("  user123  ", RIGHT_PASSWORD) is True


def test_the_username_must_match_the_capitals():
    # The brief gives the account as user123, so "USER123" is not the same
    # username and must be refused.
    login = Login(FakeClock())
    with pytest.raises(AuthError):
        login.attempt("USER123", RIGHT_PASSWORD)
    assert login.signed_in is False
    assert login.failed_attempts == 1


def test_a_wrong_password_is_rejected():
    login = Login(FakeClock())
    with pytest.raises(AuthError):
        login.attempt(RIGHT_USER, "wrong")
    assert login.signed_in is False


def test_a_wrong_username_is_rejected():
    login = Login(FakeClock())
    with pytest.raises(AuthError):
        login.attempt("someone", RIGHT_PASSWORD)


def test_blank_details_are_rejected():
    login = Login(FakeClock())
    with pytest.raises(AuthError):
        login.attempt("", "")


def test_failed_attempts_are_counted():
    login = Login(FakeClock())
    for _ in range(2):
        with pytest.raises(AuthError):
            login.attempt(RIGHT_USER, "wrong")
    assert login.failed_attempts == 2
    assert login.locked is False


def test_three_failures_lock_the_account():
    login = Login(FakeClock())
    for _ in range(MAX_ATTEMPTS):
        with pytest.raises(AuthError):
            login.attempt(RIGHT_USER, "wrong")
    assert login.locked is True


def test_a_locked_account_rejects_even_the_right_password():
    login = Login(FakeClock())
    for _ in range(MAX_ATTEMPTS):
        with pytest.raises(AuthError):
            login.attempt(RIGHT_USER, "wrong")
    with pytest.raises(AuthError) as error:
        login.attempt(RIGHT_USER, RIGHT_PASSWORD)
    assert "locked" in str(error.value).lower()


def test_the_lock_lasts_five_minutes():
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
    clock = FakeClock()
    login = Login(clock)
    for _ in range(MAX_ATTEMPTS):
        with pytest.raises(AuthError):
            login.attempt(RIGHT_USER, "wrong")
    clock.wait(6)
    assert login.attempt(RIGHT_USER, RIGHT_PASSWORD) is True


def test_a_successful_login_clears_the_failures():
    login = Login(FakeClock())
    with pytest.raises(AuthError):
        login.attempt(RIGHT_USER, "wrong")
    login.attempt(RIGHT_USER, RIGHT_PASSWORD)
    assert login.failed_attempts == 0


def test_signing_out_clears_the_signed_in_flag():
    login = Login(FakeClock())
    login.attempt(RIGHT_USER, RIGHT_PASSWORD)
    login.sign_out()
    assert login.signed_in is False
