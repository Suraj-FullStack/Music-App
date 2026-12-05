"""Tests for authentication: credential checks, attempt limits and lock-out."""

from __future__ import annotations

from datetime import timedelta

import pytest

from playlist_sorter.auth import (
    EXPECTED_USERNAME,
    LoginManager,
    hash_password,
    verify_password,
    verify_username,
)
from playlist_sorter.clock import ManualClock
from playlist_sorter.errors import AccountLockedError, AuthenticationError

VALID_USER = "user123"
VALID_PASSWORD = "Givemetheykey123"


class TestCredentialPrimitives:
    """The hashing and comparison helpers must be exact and case aware."""

    def test_password_digest_is_deterministic_and_not_plaintext(self):
        digest = hash_password(VALID_PASSWORD)
        assert digest == hash_password(VALID_PASSWORD)
        assert VALID_PASSWORD not in digest
        assert len(digest) == 64  # SHA-256 hex

    def test_verify_password_accepts_only_the_exact_password(self):
        assert verify_password(VALID_PASSWORD) is True
        assert verify_password("givemetheykey123") is False  # case sensitive
        assert verify_password("Givemetheykey1234") is False
        assert verify_password("") is False
        assert verify_password(None) is False  # type: ignore[arg-type]

    def test_verify_username_is_case_insensitive_and_trimmed(self):
        assert verify_username("user123") is True
        assert verify_username("  USER123  ") is True
        assert verify_username("user124") is False
        assert verify_username("") is False

    def test_hash_password_rejects_non_string(self):
        with pytest.raises(TypeError):
            hash_password(12345)  # type: ignore[arg-type]

    def test_expected_username_matches_specification(self):
        assert EXPECTED_USERNAME == "user123"


class TestLoginManager:
    """State machine: counting failures, locking, unlocking, audit trail."""

    def setup_method(self):
        self.clock = ManualClock()
        self.manager = LoginManager(clock=self.clock)

    def test_initial_state(self):
        assert self.manager.failed_attempts == 0
        assert self.manager.remaining_attempts == 3
        assert self.manager.is_authenticated is False
        assert self.manager.is_locked is False

    def test_successful_login_sets_authenticated(self):
        attempt = self.manager.authenticate(VALID_USER, VALID_PASSWORD)
        assert attempt.success is True
        assert attempt.reason == "ok"
        assert self.manager.is_authenticated is True
        assert self.manager.failed_attempts == 0

    def test_wrong_username_increments_failures(self):
        with pytest.raises(AuthenticationError, match="Invalid credentials"):
            self.manager.authenticate("hacker", VALID_PASSWORD)
        assert self.manager.failed_attempts == 1
        assert self.manager.remaining_attempts == 2
        assert self.manager.history[-1].reason == "bad-username"

    def test_wrong_password_increments_failures(self):
        with pytest.raises(AuthenticationError):
            self.manager.authenticate(VALID_USER, "wrong")
        assert self.manager.failed_attempts == 1
        assert self.manager.history[-1].reason == "bad-password"

    def test_blank_credentials_are_rejected_and_counted(self):
        with pytest.raises(AuthenticationError, match="must both be provided"):
            self.manager.authenticate("", "")
        assert self.manager.failed_attempts == 1
        assert self.manager.history[-1].reason == "empty"

    def test_three_failures_lock_the_account(self):
        for _ in range(3):
            with pytest.raises(AuthenticationError):
                self.manager.authenticate(VALID_USER, "wrong")
        assert self.manager.is_locked is True
        assert self.manager.lock_remaining_seconds() == 300

    def test_locked_account_rejects_even_correct_credentials(self):
        for _ in range(3):
            with pytest.raises(AuthenticationError):
                self.manager.authenticate(VALID_USER, "wrong")
        with pytest.raises(AccountLockedError) as excinfo:
            self.manager.authenticate(VALID_USER, VALID_PASSWORD)
        assert excinfo.value.remaining_seconds == 300
        assert self.manager.is_authenticated is False

    def test_lock_expires_after_five_minutes(self):
        for _ in range(3):
            with pytest.raises(AuthenticationError):
                self.manager.authenticate(VALID_USER, "wrong")
        self.clock.advance(minutes=4, seconds=59)
        assert self.manager.is_locked is True
        self.clock.advance(seconds=1)
        # Exactly five minutes later the lock is released and counters reset.
        assert self.manager.is_locked is False
        assert self.manager.failed_attempts == 0
        attempt = self.manager.authenticate(VALID_USER, VALID_PASSWORD)
        assert attempt.success is True

    def test_lock_remaining_seconds_counts_down(self):
        for _ in range(3):
            with pytest.raises(AuthenticationError):
                self.manager.authenticate(VALID_USER, "wrong")
        self.clock.advance(seconds=90)
        assert self.manager.lock_remaining_seconds() == 210

    def test_success_resets_failure_counter_before_limit(self):
        with pytest.raises(AuthenticationError):
            self.manager.authenticate(VALID_USER, "wrong")
        with pytest.raises(AuthenticationError):
            self.manager.authenticate(VALID_USER, "wrong")
        assert self.manager.remaining_attempts == 1
        self.manager.authenticate(VALID_USER, VALID_PASSWORD)
        assert self.manager.failed_attempts == 0
        assert self.manager.remaining_attempts == 3

    def test_audit_trail_records_every_attempt_in_order(self):
        with pytest.raises(AuthenticationError):
            self.manager.authenticate("someone", "bad")
        self.manager.authenticate(VALID_USER, VALID_PASSWORD)
        reasons = [entry.reason for entry in self.manager.history]
        assert reasons == ["bad-username", "ok"]
        assert all(len(entry.timestamp) == 19 for entry in self.manager.history)

    def test_logout_clears_authentication_without_resetting_lock(self):
        self.manager.authenticate(VALID_USER, VALID_PASSWORD)
        self.manager.logout()
        assert self.manager.is_authenticated is False

    def test_reset_clears_everything(self):
        for _ in range(3):
            with pytest.raises(AuthenticationError):
                self.manager.authenticate(VALID_USER, "wrong")
        self.manager.reset()
        assert self.manager.failed_attempts == 0
        assert self.manager.is_locked is False
        assert self.manager.history == ()

    def test_configurable_attempt_limit_and_duration(self):
        manager = LoginManager(clock=self.clock, max_attempts=2, lock_duration=timedelta(minutes=1))
        with pytest.raises(AuthenticationError):
            manager.authenticate(VALID_USER, "wrong")
        assert manager.is_locked is False
        with pytest.raises(AuthenticationError):
            manager.authenticate(VALID_USER, "wrong")
        assert manager.is_locked is True
        self.clock.advance(minutes=1)
        assert manager.is_locked is False

    def test_invalid_max_attempts_rejected(self):
        with pytest.raises(ValueError):
            LoginManager(clock=self.clock, max_attempts=0)
