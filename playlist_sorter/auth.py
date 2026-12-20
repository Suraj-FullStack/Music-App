"""Login handling for the playlist sorter.

Only one account is needed for the coursework, so the username and a hash of
the password are stored as constants.  The password itself is never written
in the source: ``PASSWORD_HASH`` is the SHA-256 digest of the real password.

The class also does the two things the brief asks for:

* it counts failed attempts and asks again (the menu code does the asking);
* after three failures it locks the account for five minutes.
"""

import hashlib
from datetime import datetime, timedelta

from .errors import AuthError

USERNAME = "user123"

# SHA-256 of "Givemetheykey123".  You can check it with:
#   python3 -c "import hashlib; print(hashlib.sha256(b'Givemetheykey123').hexdigest())"
PASSWORD_HASH = "304ab1acf4cff56c565da38e8c0ccd8fe59352451d3ac01e54cdd996dde9b1f3"

MAX_ATTEMPTS = 3
LOCK_MINUTES = 5


def hash_password(password):
    """Return the SHA-256 hash of ``password`` as a hexadecimal string."""
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


class Login:
    """Keep track of who is signed in and how many attempts have failed.

    ``clock`` is only there so the tests can pretend five minutes have passed
    without having to wait for them.  Normally it is left out and the real time
    is used.
    """

    def __init__(self, clock=None):
        """Start signed out, with no failed attempts and no lock.

        ``clock`` is a function returning the current time.  Leaving it out
        uses the real clock; the tests pass in a fake one so they can jump
        forward five minutes instead of waiting.
        """
        self._clock = clock or datetime.now
        self.failed_attempts = 0
        self.signed_in = False
        self._locked_until = None

    @property
    def locked(self):
        """True while the five-minute lock is still running."""
        return self.seconds_locked() > 0

    def seconds_locked(self):
        """Return how many seconds are left on the lock (0 if not locked)."""
        if self._locked_until is None:
            return 0
        left = (self._locked_until - self._clock()).total_seconds()
        if left <= 0:
            # The lock has run out, so let the user try again.
            self._locked_until = None
            self.failed_attempts = 0
            return 0
        return int(left) + 1

    def attempt(self, username, password):
        """Check one login attempt.

        Returns True on success.  Raises ``AuthError`` with a message for the
        user when the details are wrong or the account is locked.
        """
        if self.locked:
            minutes, seconds = divmod(self.seconds_locked(), 60)
            raise AuthError(
                f"Account locked. Try again in {minutes}m {seconds:02d}s."
            )

        if not username.strip() or not password.strip():
            raise AuthError("Please type both the username and the password.")

        # The username must match exactly, including capital letters.  Only
        # spaces around it are ignored, because those are easy to type by
        # accident.
        if username.strip() != USERNAME:
            self._failed()
            raise AuthError("Wrong username. Please try again.")

        if hash_password(password) != PASSWORD_HASH:
            self._failed()
            raise AuthError("Wrong password. Please try again.")

        self.failed_attempts = 0
        self.signed_in = True
        return True

    def _failed(self):
        """Record a failure and start the lock once there have been too many."""
        self.failed_attempts += 1
        if self.failed_attempts >= MAX_ATTEMPTS:
            self._locked_until = self._clock() + timedelta(minutes=LOCK_MINUTES)

    def sign_out(self):
        """Mark the user as signed out (called when they choose option 0)."""
        self.signed_in = False
