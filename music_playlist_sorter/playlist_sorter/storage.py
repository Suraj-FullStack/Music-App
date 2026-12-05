"""Persistence: JSON storage with atomic writes, backups and recovery.

Why JSON and not a database?
----------------------------
The coursework requires a small console application whose data must survive
restarts without any external server.  A single JSON document is transparent,
human-readable and diff-friendly, which suits the "demonstrate the source
code" requirement.  Correctness is protected by four mechanisms:

1. **Atomic replace** - data is written to a temporary file in the same
   directory and then :func:`os.replace`-d over the original, so a crash can
   never leave a half-written library.
2. **Backups** - the previous good file is rotated to ``<name>.bak`` before
   each write, giving one level of manual recovery.
3. **Validation on load** - :class:`~playlist_sorter.models.Library` rebuilds
   and re-validates every record, so a corrupted field is reported instead of
   silently entering the in-memory model.
4. **Corruption quarantine** - if the file is not valid JSON (or fails
   validation) it is renamed to ``<name>.corrupt-<timestamp>`` and the caller
   receives a :class:`~playlist_sorter.errors.StorageError`; nothing is lost.
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
from pathlib import Path
from typing import Any

from .errors import StorageError, ValidationError
from .models import Library

#: Current on-disk schema version.  Incremented when the layout changes so a
#: future loader can migrate old files.
SCHEMA_VERSION = 1


class JsonStorage:
    """Load and save a :class:`Library` to a JSON file on disk.

    Parameters
    ----------
    path:
        Location of the data file (``data/library.json`` by default).
    create_parents:
        Create missing parent directories on first save.
    keep_backup:
        Rotate the previous file to ``<path>.bak`` before overwriting.
    """

    def __init__(
        self,
        path: str | os.PathLike[str],
        *,
        create_parents: bool = True,
        keep_backup: bool = True,
    ) -> None:
        self._path = Path(path)
        self._create_parents = create_parents
        self._keep_backup = keep_backup

    # -- introspection -----------------------------------------------------
    @property
    def path(self) -> Path:
        """Absolute path of the data file."""
        return self._path

    @property
    def backup_path(self) -> Path:
        """Path of the single-generation backup file."""
        return self._path.with_suffix(self._path.suffix + ".bak")

    def exists(self) -> bool:
        """Return ``True`` when the data file is present on disk."""
        return self._path.is_file()

    # -- loading -----------------------------------------------------------
    def load(self) -> Library:
        """Read the library from disk.

        Returns
        -------
        Library
            An empty library when the file does not exist yet (first run).

        Raises
        ------
        StorageError
            When the file exists but cannot be read, parsed or validated.
        """
        if not self._path.exists():
            return Library()

        try:
            raw = self._path.read_text(encoding="utf-8")
        except OSError as exc:
            raise StorageError(f"Cannot read data file {self._path}: {exc}") from exc

        if not raw.strip():
            # A zero-byte file is treated as "no playlists yet" rather than an
            # error, which keeps first-run behaviour predictable.
            return Library()

        try:
            document = json.loads(raw)
        except json.JSONDecodeError as exc:
            self._quarantine(reason="invalid-json")
            raise StorageError(
                f"Data file {self._path} contains invalid JSON "
                f"(line {exc.lineno}, column {exc.colno}). A copy was kept "
                f"alongside it so no data is lost."
            ) from exc

        version = document.get("schema_version") if isinstance(document, dict) else None
        if version is not None and version > SCHEMA_VERSION:
            raise StorageError(
                f"Data file was written by a newer version (schema {version}, "
                f"this build supports {SCHEMA_VERSION})."
            )

        try:
            return Library.from_dict(document)
        except ValidationError as exc:
            self._quarantine(reason="invalid-data")
            raise StorageError(
                f"Data file {self._path} is not a valid library: {exc} "
                f"A copy was kept alongside it."
            ) from exc

    def _quarantine(self, reason: str) -> None:
        """Rename an unreadable file aside so it is preserved for inspection."""
        try:
            from .utils import safe_filename, utc_now_iso

            stamp = safe_filename(utc_now_iso(), "snapshot").replace(" ", "_")
            target = self._path.with_name(f"{self._path.name}.{reason}-{stamp}")
            shutil.move(str(self._path), str(target))
        except OSError:
            # Quarantining is best-effort: never mask the original error.
            pass

    # -- saving ------------------------------------------------------------
    def save(self, library: Library) -> Path:
        """Atomically persist ``library`` and return the written path.

        Raises
        ------
        StorageError
            When the directory cannot be created or the write fails.
        """
        payload = library.to_dict()
        payload["schema_version"] = SCHEMA_VERSION
        text = json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=False) + "\n"

        if self._create_parents:
            try:
                self._path.parent.mkdir(parents=True, exist_ok=True)
            except OSError as exc:
                raise StorageError(
                    f"Cannot create data directory {self._path.parent}: {exc}"
                ) from exc

        if self._keep_backup and self._path.exists():
            try:
                shutil.copy2(self._path, self.backup_path)
            except OSError:
                # A failed backup must not block the save itself.
                pass

        temp_path: str | None = None
        try:
            # ``dir`` keeps the temp file on the same filesystem so the final
            # os.replace is atomic rather than a cross-device copy.
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=str(self._path.parent),
                prefix=f".{self._path.name}.",
                suffix=".tmp",
                delete=False,
            ) as handle:
                handle.write(text)
                handle.flush()
                os.fsync(handle.fileno())
                temp_path = handle.name
            os.replace(temp_path, self._path)
        except OSError as exc:
            if temp_path and os.path.exists(temp_path):
                try:
                    os.unlink(temp_path)
                except OSError:
                    pass
            raise StorageError(f"Cannot write data file {self._path}: {exc}") from exc
        return self._path

    # -- maintenance -------------------------------------------------------
    def read_raw(self) -> dict[str, Any] | None:
        """Return the raw JSON document (for diagnostics) or ``None``."""
        if not self.exists():
            return None
        try:
            return json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None

    def clear(self) -> None:
        """Delete the data file and its backup (used by ``--reset`` and tests)."""
        for candidate in (self._path, self.backup_path):
            try:
                candidate.unlink()
            except FileNotFoundError:
                continue
            except OSError as exc:
                raise StorageError(f"Cannot delete {candidate}: {exc}") from exc


class MemoryStorage:
    """In-memory stand-in for :class:`JsonStorage`.

    Used by unit tests and by ``--ephemeral`` demo runs so the real data file is
    never touched.  It exposes the same ``load``/``save``/``clear`` surface.
    """

    def __init__(self, library: Library | None = None) -> None:
        self._library = library or Library()
        self.save_count = 0

    def load(self) -> Library:
        """Return the stored library object."""
        return self._library

    def save(self, library: Library) -> None:
        """Replace the stored library with ``library``."""
        self._library = library
        self.save_count += 1

    def clear(self) -> None:
        """Discard all data."""
        self._library = Library()

    def exists(self) -> bool:
        """A memory store always "exists" once constructed."""
        return True
