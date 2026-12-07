"""Injectable clock abstractions.

Time-dependent behaviour (account lock-out, playlist timestamps, scheduled
reports) must be testable without sleeping for five real minutes.  Every
component therefore receives a :class:`Clock` instead of calling
``datetime.now`` directly.

Two implementations are provided:

``SystemClock``
    Real wall-clock time, used by the running application.
``ManualClock``
    A clock whose time is set and advanced explicitly - used by unit tests and
    by the demo scripts.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Protocol


class Clock(Protocol):
    """Minimal interface required by the application's time consumers."""

    def now(self) -> datetime:
        """Return the current time as a timezone-aware UTC ``datetime``."""
        ...


class SystemClock:
    """Production clock backed by the operating system's UTC time."""

    def now(self) -> datetime:
        """Return ``datetime.now(timezone.utc)``."""
        return datetime.now(timezone.utc)


class ManualClock:
    """Deterministic clock that only moves when :meth:`advance` is called."""

    def __init__(self, start: datetime | None = None) -> None:
        # A fixed default keeps test output reproducible.
        self._now = start or datetime(2026, 1, 1, 9, 0, 0, tzinfo=timezone.utc)

    def now(self) -> datetime:
        """Return the clock's frozen current time."""
        return self._now

    def advance(self, seconds: float = 0, **kwargs: float) -> datetime:
        """Move the clock forward by ``seconds`` or ``timedelta`` keyword args.

        Examples
        --------
        >>> clock.advance(300)                       # five minutes
        >>> clock.advance(minutes=5, hours=1)
        """
        self._now += timedelta(seconds=seconds, **kwargs)
        return self._now

    def set(self, moment: datetime) -> None:
        """Jump the clock to an explicit moment (must be timezone aware)."""
        if moment.tzinfo is None:
            raise ValueError("ManualClock requires a timezone-aware datetime")
        self._now = moment
