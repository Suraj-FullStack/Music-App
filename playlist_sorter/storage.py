"""Saving the library to a JSON file and loading it again.

The data lives in one JSON file so the user can open it in a text editor and
see exactly what the program stored.  A copy of the previous version is kept
as ``library.json.bak`` in case a save goes wrong.
"""

import json
import shutil
from pathlib import Path

from .errors import FileError, ValidationError
from .models import Library


class JsonStorage:
    """Read and write a :class:`Library` as a JSON file."""

    def __init__(self, path: str | Path, backup: bool = True) -> None:
        """Remember where the data file lives and whether to keep a backup.

        ``path`` is the JSON file to read and write.  ``backup`` turns the
        ``.bak`` copy on or off; the tests switch it off when the copy is not
        what they are checking.
        """
        self.path = Path(path)
        self.backup = backup

    def load(self) -> Library:
        """Read the library from disk.

        A missing or empty file simply means there is nothing saved yet, so an
        empty ``Library`` is returned.  A file that is not valid JSON is set
        aside (renamed to ``.broken``) so the program can start with no data
        instead of crashing.  Raises ``FileError`` for those two cases.
        """
        if not self.path.exists():
            return Library()

        text = self.path.read_text(encoding="utf-8")
        if not text.strip():
            return Library()

        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            broken = self.path.with_suffix(self.path.suffix + ".broken")
            shutil.move(str(self.path), str(broken))
            raise FileError(
                f"{self.path} was not valid JSON, so it was renamed to "
                f"{broken.name} and an empty library was loaded."
            ) from None

        try:
            return Library.from_dict(data)
        except ValidationError as error:
            raise FileError(f"{self.path} could not be loaded: {error}") from error

    def save(self, library: Library) -> None:
        """Write ``library`` to disk, keeping a backup of the older file.

        Raises ``FileError`` if the file cannot be written, so the menu can
        show the problem instead of the program stopping with a traceback.
        """
        # Write to a temporary file first, then swap it in.  If the program is
        # closed halfway through, the old data file is still intact.
        temp = self.path.with_suffix(self.path.suffix + ".tmp")
        try:
            # The backup is made inside the try as well: a read-only folder or
            # a directory in the way should be reported like any other save
            # problem instead of crashing with a raw error.
            if self.backup and self.path.is_file():
                shutil.copy2(self.path, self.path.with_suffix(self.path.suffix + ".bak"))

            self.path.parent.mkdir(parents=True, exist_ok=True)
            temp.write_text(
                json.dumps(library.to_dict(), indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
            temp.replace(self.path)
        except OSError as error:
            if temp.exists():
                temp.unlink()
            raise FileError(f"Could not save to {self.path}: {error}") from error
