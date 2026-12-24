"""Login handling for the playlist sorter.

Only one account is needed for the coursework, so the username and a hash of
the password are stored as constants.  The password itself is never written
in the source: ``PASSWORD_HASH`` is the SHA-256 digest of the real password.

The class also does the two things the brief asks for:

* it counts failed attempts and asks again (the menu code does the asking);
* after three failures it locks the account for five minutes.

The end time of the lock is also written to a small file (``data/lock.txt``)
so that closing the program and opening it again does not give the user a
fresh set of three attempts.
"""

import hashlib
import math
from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path

from .errors import AuthError

USERNAME = "user123"

# SHA-256 of "Givemetheykey123".  You can check it with:
#   python3 -c "import hashlib; print(hashlib.sha256(b'Givemetheykey123').hexdigest())"
PASSWORD_HASH = "304ab1acf4cff56c565da38e8c0ccd8fe59352451d3ac01e54cdd996dde9b1f3"

MAX_ATTEMPTS = 3
LOCK_MINUTES = 5


def hash_password(password: str) -> str:
    """Return the SHA-256 hash of ``password`` as a hexadecimal string."""
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


class Login:
    """Keep track of who is signed in and how many attempts have failed.

    ``clock`` is only there so the tests can pretend five minutes have passed
    without having to wait for them.  Normally it is left out and the real time
    is used.

    ``lock_file`` is an optional path where the end time of the lock is
    remembered.  Leaving it out keeps the lock in memory only, which is what
    the tests of the plain login use.
    """

    def __init__(
        self,
        clock: Callable[[], datetime] | None = None,
        lock_file: str | None = None,
    ) -> None:
        """Start signed out, with no failed attempts and no lock.

        ``clock`` is a function returning the current time.  Leaving it out
        uses the real clock; the tests pass in a fake one so they can jump
        forward five minutes instead of waiting.

        If ``lock_file`` is given, a lock left by an earlier run of the program
        is picked up straight away.
        """
        self._clock = clock or datetime.now
        self._lock_file = Path(lock_file) if lock_file else None
        self.failed_attempts = 0
        self.signed_in = False
        self._locked_until: datetime | None = None
        self._load_lock()

    @property
    def locked(self) -> bool:
        """True while the five-minute lock is still running."""
        return self.seconds_locked() > 0

    def seconds_locked(self) -> int:
        """Return how many seconds are left on the lock (0 if not locked)."""
        if self._locked_until is None:
            return 0
        left = (self._locked_until - self._clock()).total_seconds()
        if left <= 0:
            # The lock has run out, so let the user try again.
            self._locked_until = None
            self.failed_attempts = 0
            self._forget_lock()
            return 0
        # Rounded up, so a part-second still left counts as a whole second.
        return math.ceil(left)

    def lock_message(self) -> str:
        """Return a sentence saying how long is left on the lock."""
        minutes, seconds = divmod(self.seconds_locked(), 60)
        return f"Account locked. Try again in {minutes}m {seconds:02d}s."

    def attempt(self, username: str, password: str) -> bool:
        """Check one login attempt.

        ``username`` and ``password`` are exactly what the user typed; the
        password is hashed before it is compared.  Returns True on success.
        Raises ``AuthError`` with a message for the user when the details are
        wrong or the account is locked.
        """
        if self.locked:
            raise AuthError(self.lock_message())

        if not username.strip() or not password.strip():
            raise AuthError("Please type both the username and the password.")

        # The username must match exactly, including capital letters.  Only
        # spaces around it are ignored, because those are easy to type by
        # accident.
        if username.strip() != USERNAME:
            self._failed()
            raise AuthError(self._after_failure("Wrong username. Please try again."))

        if hash_password(password) != PASSWORD_HASH:
            self._failed()
            raise AuthError(self._after_failure("Wrong password. Please try again."))

        self.failed_attempts = 0
        self.signed_in = True
        self._forget_lock()
        return True

    def _failed(self) -> None:
        """Record a failure and start the lock once there have been too many."""
        self.failed_attempts += 1
        if self.failed_attempts >= MAX_ATTEMPTS:
            self._locked_until = self._clock() + timedelta(minutes=LOCK_MINUTES)
            self._remember_lock()

    def _after_failure(self, message: str) -> str:
        """Return ``message``, or the lock message if this failure started the lock."""
        if self.locked:
            return self.lock_message()
        return message

    def sign_out(self) -> None:
        """Mark the user as signed out (called when they choose option 0)."""
        self.signed_in = False

    # -- the saved lock ----------------------------------------------------
    def _load_lock(self) -> None:
        """Pick up a lock that was saved by an earlier run of the program.

        A missing, empty or damaged file simply means there is no lock.  A
        saved time that has already passed is deleted so the folder does not
        collect old files.
        """
        if self._lock_file is None or not self._lock_file.exists():
            return
        try:
            saved = datetime.fromisoformat(self._lock_file.read_text(encoding="utf-8").strip())
        except (OSError, ValueError):
            self._forget_lock()
            return

        if saved > self._clock():
            self._locked_until = saved
            # Treat a saved lock as "three failures used up", so the counter
            # and the lock never disagree.
            self.failed_attempts = MAX_ATTEMPTS
        else:
            self._forget_lock()

    def _remember_lock(self) -> None:
        """Save the time the lock ends so a restart cannot skip it.

        Problems writing the file are ignored on purpose: a read-only folder
        should not stop the user from signing in once the lock has been shown.
        """
        if self._lock_file is None or self._locked_until is None:
            return
        try:
            self._lock_file.parent.mkdir(parents=True, exist_ok=True)
            self._lock_file.write_text(self._locked_until.isoformat(), encoding="utf-8")
        except OSError:
            pass

    def _forget_lock(self) -> None:
        """Delete the saved lock, if there is one."""
        if self._lock_file is None:
            return
        try:
            self._lock_file.unlink(missing_ok=True)
        except OSError:
            pass
