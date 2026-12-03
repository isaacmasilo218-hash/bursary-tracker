"""Saving and loading bursaries as a small JSON file."""

from __future__ import annotations

import json
import os
from pathlib import Path

from .models import Bursary

FORMAT_VERSION = 1


class StorageError(Exception):
    """Raised when the data file cannot be read or written."""


def default_path() -> Path:
    """Where data lives unless told otherwise: $BURSARY_TRACKER_FILE or ~/.bursary-tracker/bursaries.json."""
    override = os.environ.get("BURSARY_TRACKER_FILE")
    if override:
        return Path(override).expanduser()
    return Path.home() / ".bursary-tracker" / "bursaries.json"


class Store:
    """Reads and writes the list of bursaries.

    Writes go to a temporary file first and are then swapped into place, so a
    crash half-way through saving can never leave you with a corrupted file.
    """

    def __init__(self, path: Path) -> None:
        self.path = Path(path)

    def load(self) -> list[Bursary]:
        if not self.path.exists():
            return []
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            return [Bursary.from_dict(item) for item in raw["bursaries"]]
        except (json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
            # Refuse to continue rather than overwrite a file the user may want to repair.
            raise StorageError(
                f"could not read {self.path} ({exc}). "
                "Fix or move the file and try again."
            ) from exc

    def save(self, bursaries: list[Bursary]) -> None:
        payload = {
            "version": FORMAT_VERSION,
            "bursaries": [b.to_dict() for b in bursaries],
        }
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_name(self.path.name + ".tmp")
            tmp.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
            os.replace(tmp, self.path)
        except OSError as exc:
            raise StorageError(f"could not write {self.path}: {exc}") from exc

    @staticmethod
    def next_id(bursaries: list[Bursary]) -> int:
        """Ids are never reused within a file's lifetime unless the newest one is removed."""
        return max((b.id for b in bursaries), default=0) + 1
