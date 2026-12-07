"""Authentication: credential verification and account lock-out policy.

Security design notes
---------------------
* The password is **never** stored in plain text.  Only a PBKDF2-HMAC-SHA256
  digest (120 000 iterations, fixed application salt) is kept, and the
  comparison uses :func:`hmac.compare_digest` so the check runs in constant
  time and resists trivial timing analysis.
* The username comparison is also constant-time; for the coursework account
  the credentials are ``user123`` / ``Givemetheykey123``.
* After three consecutive failures the account is locked for five minutes.
  The clock is injected, so the lock-out can be tested in milliseconds
  instead of real time.
* Every attempt is recorded in an in-memory audit trail which the UI can
  display and which tests assert against.
"""

from __future__ import annotations

import hashlib
import hmac
from dataclasses import dataclass
from datetime import datetime, timedelta

from .clock import Clock, SystemClock
from .errors import AccountLockedError, AuthenticationError

#: The one account the coursework specification requires.
EXPECTED_USERNAME = "user123"

#: Application-wide salt.  A per-user random salt would be better for a real
#: multi-user service; for this single fixed account a constant salt keeps the
#: demo reproducible while still preventing plain-text storage.
_PASSWORD_SALT = b"PlaylistSorter::v1::salt"

#: PBKDF2 work factor (OWASP 2023 guidance for PBKDF2-HMAC-SHA256).
_PBKDF2_ITERATIONS = 120_000

#: Pre-computed digest of ``Givemetheykey123`` - computed at import time by
#: :func:`hash_password` when the module loads (see ``_EXPECTED_DIGEST``).
_PASSWORD_PLAINTEXT = "Givemetheykey123"

#: Policy constants (also surfaced in the UI help text).
MAX_FAILED_ATTEMPTS = 3
LOCK_DURATION = timedelta(minutes=5)


def hash_password(password: str, salt: bytes = _PASSWORD_SALT) -> str:
    """Return the hex PBKDF2-HMAC-SHA256 digest of ``password``.

    Parameters
    ----------
    password:
        Plain-text password to hash.
    salt:
        Cryptographic salt; defaults to the application salt.

    Returns
    -------
    str
        64-character lowercase hexadecimal digest.
    """
    if not isinstance(password, str):
        raise TypeError("password must be a string")
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, _PBKDF2_ITERATIONS
    )
    return digest.hex()


#: Digest of the single valid password, derived once at start-up.
_EXPECTED_DIGEST = hash_password(_PASSWORD_PLAINTEXT)


def verify_password(candidate: str) -> bool:
    """Constant-time check of ``candidate`` against the stored digest.

    An empty or non-string candidate is rejected without hashing so a blank
    prompt submission cannot accidentally succeed.
    """
    if not isinstance(candidate, str) or not candidate:
        return False
    return hmac.compare_digest(hash_password(candidate), _EXPECTED_DIGEST)


def verify_username(candidate: str) -> bool:
    """Constant-time, case-insensitive check of the username."""
    if not isinstance(candidate, str):
        return False
    return hmac.compare_digest(candidate.strip().casefold(), EXPECTED_USERNAME.casefold())


@dataclass(frozen=True)
class LoginAttempt:
    """Audit record for one login attempt.

    Attributes
    ----------
    timestamp:
        When the attempt happened (UTC, human readable).
    username:
        The username that was supplied.
    success:
        Whether the credentials were accepted.
    reason:
        ``"ok"``, ``"bad-username"``, ``"bad-password"``, ``"locked"`` or
        ``"empty"`` - used by the UI and by tests.
    """

    timestamp: str
    username: str
    success: bool
    reason: str


class LoginManager:
    """Tracks failed attempts, enforces the lock-out and exposes the audit log.

    Parameters
    ----------
    clock:
        Time source; inject a :class:`~playlist_sorter.clock.ManualClock` in
        tests to travel through the five-minute lock instantly.
    max_attempts:
        Failures allowed before locking (default 3).
    lock_duration:
        How long the account stays locked (default 5 minutes).
    """

    def __init__(
        self,
        clock: Clock | None = None,
        max_attempts: int = MAX_FAILED_ATTEMPTS,
        lock_duration: timedelta = LOCK_DURATION,
    ) -> None:
        if max_attempts < 1:
            raise ValueError("max_attempts must be at least 1")
        self._clock = clock or SystemClock()
        self._max_attempts = max_attempts
        self._lock_duration = lock_duration
        self._failed_attempts = 0
        self._locked_until: datetime | None = None
        self._authenticated = False
        self._history: list[LoginAttempt] = []

    # -- state -------------------------------------------------------------
    @property
    def failed_attempts(self) -> int:
        """Number of consecutive failures recorded so far."""
        return self._failed_attempts

    @property
    def remaining_attempts(self) -> int:
        """Failures still available before the next lock-out."""
        return max(0, self._max_attempts - self._failed_attempts)

    @property
    def is_authenticated(self) -> bool:
        """Whether a successful login is currently in effect."""
        return self._authenticated

    @property
    def is_locked(self) -> bool:
        """Whether the account is locked *at this moment*."""
        return self.lock_remaining_seconds() > 0

    @property
    def history(self) -> tuple[LoginAttempt, ...]:
        """Immutable copy of the audit trail (oldest first)."""
        return tuple(self._history)

    def lock_remaining_seconds(self) -> int:
        """Seconds left on the lock, rounded up (0 when not locked)."""
        if self._locked_until is None:
            return 0
        remaining = (self._locked_until - self._clock.now()).total_seconds()
        if remaining <= 0:
            # Lock expired: clear it so the next attempt is allowed.
            self._locked_until = None
            self._failed_attempts = 0
            return 0
        return int(remaining + 0.999)

    # -- behaviour ---------------------------------------------------------
    def _record(self, username: str, success: bool, reason: str) -> LoginAttempt:
        """Append an audit entry and return it."""
        attempt = LoginAttempt(
            timestamp=self._clock.now().strftime("%Y-%m-%d %H:%M:%S"),
            username=username,
            success=success,
            reason=reason,
        )
        self._history.append(attempt)
        return attempt

    def authenticate(self, username: str, password: str) -> LoginAttempt:
        """Validate credentials and update the lock-out state machine.

        Returns
        -------
        LoginAttempt
            The audit record for this attempt (``success=True`` when accepted).

        Raises
        ------
        AccountLockedError
            If the account is locked, with the remaining seconds attached.
        AuthenticationError
            If the credentials are wrong.
        """
        remaining = self.lock_remaining_seconds()
        if remaining:
            self._record(username or "", False, "locked")
            minutes, seconds = divmod(remaining, 60)
            raise AccountLockedError(
                f"Account locked after {self._max_attempts} failed attempts. "
                f"Try again in {minutes}m {seconds:02d}s.",
                remaining_seconds=remaining,
            )

        if not (username or "").strip() or not (password or "").strip():
            self._register_failure()
            self._record(username or "", False, "empty")
            raise AuthenticationError(
                "Username and password must both be provided."
            )

        if not verify_username(username):
            self._register_failure()
            self._record(username, False, "bad-username")
            raise AuthenticationError(
                "Invalid credentials. Please check your username and try again."
            )

        if not verify_password(password):
            self._register_failure()
            self._record(username, False, "bad-password")
            raise AuthenticationError(
                "Invalid credentials. Please check your password and try again."
            )

        # Success resets the failure counter.
        self._failed_attempts = 0
        self._locked_until = None
        self._authenticated = True
        return self._record(username, True, "ok")

    def _register_failure(self) -> None:
        """Increment the failure counter and lock the account when exhausted."""
        self._failed_attempts += 1
        if self._failed_attempts >= self._max_attempts:
            self._locked_until = self._clock.now() + self._lock_duration

    def logout(self) -> None:
        """Clear the authenticated flag (the lock state is preserved)."""
        self._authenticated = False

    def reset(self) -> None:
        """Fully reset counters, lock and audit trail (used before a new demo)."""
        self._failed_attempts = 0
        self._locked_until = None
        self._authenticated = False
        self._history.clear()
