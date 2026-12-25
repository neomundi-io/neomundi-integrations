"""Where the tail cursor survives a process restart, and across rotation.

Adapted from the same `FileCursorStore` shape used by this catalogue's
`opengatellm` connector (`integrations/opengatellm/src/opengatellm_neomundi
/cursor_store.py`): write to a temp file then rename over the target, so a
crash mid-write leaves either the old cursor or the new one, never a
half-written file.

The cursor itself is different in shape, because the underlying source is
different: `opengatellm` polls a database row id; this module tails a
growing text file that a log rotator (`logrotate`, or Squid's own `squid -k
rotate`) periodically truncates or replaces. A byte offset alone survives
append-only growth but is silently wrong across rotation (replaying a
stale offset into a brand-new file either skips real lines or reads
garbage from the middle of an unrelated line) -- so the cursor also
carries the file's inode, and `has_rotated` below is what the tailer uses
to detect the mismatch and restart from the top of the new file. On a
filesystem that does not expose a stable inode (confirmed: Windows'
`os.stat().st_ino` is effectively always `0` for a regular file opened
through the default access pattern -- see LIMITATIONS.md #5), rotation
detection falls back to "the file is now shorter than our stored offset",
which catches a truncate-and-rewrite rotation but not a rename-based one
where a same-sized or larger file appears at the same path.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True, slots=True)
class TailCursor:
    inode: int
    offset: int


class CursorStore(Protocol):
    def load(self) -> TailCursor | None: ...
    def save(self, cursor: TailCursor) -> None: ...


class InMemoryCursorStore:
    """Default when no store is given: does not survive a restart."""

    def __init__(self) -> None:
        self._cursor: TailCursor | None = None

    def load(self) -> TailCursor | None:
        return self._cursor

    def save(self, cursor: TailCursor) -> None:
        self._cursor = cursor


class FileCursorStore:
    """Persists the tail cursor (inode + byte offset) as one JSON object."""

    def __init__(self, path: str | Path) -> None:
        self._path = Path(path)

    def load(self) -> TailCursor | None:
        if not self._path.exists():
            return None
        data = json.loads(self._path.read_text(encoding="utf-8"))
        return TailCursor(inode=data["inode"], offset=data["offset"])

    def save(self, cursor: TailCursor) -> None:
        payload = json.dumps({"inode": cursor.inode, "offset": cursor.offset})
        tmp_path = self._path.with_suffix(self._path.suffix + ".tmp")
        tmp_path.write_text(payload, encoding="utf-8")
        tmp_path.replace(self._path)
