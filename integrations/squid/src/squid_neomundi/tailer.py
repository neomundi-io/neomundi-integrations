"""Read-only, external, post-hoc tailer over Squid's `access.log` file.

Never imports, patches, or executes Squid itself: the only coupling to
Squid is the logformat this file's fields are read against (see
parser.py), which must be re-checked against the exact `access_log`
directive of the instance actually deployed before trusting this -- see
docs/ARCHITECTURE_DECISION.md #2. This mirrors the external, read-only,
post-hoc attachment pattern already used by this catalogue's `opengatellm`
connector, adapted from "poll a database row id" to "tail a growing text
file that gets rotated" -- see cursor_store.py's module docstring for the
one structural difference that follows from that.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from squid_neomundi.cursor_store import CursorStore, InMemoryCursorStore, TailCursor
from squid_neomundi.models import AccessLogLine
from squid_neomundi.parser import ParseError, parse_line


@dataclass(frozen=True, slots=True)
class TailResult:
    lines: tuple[AccessLogLine, ...]
    unparseable: tuple[str, ...]
    rotation_detected: bool
    cursor_advanced_to: TailCursor


def _stable_inode(path: Path) -> int:
    """`st_ino` where the platform makes it meaningful, else a stand-in.

    Confirmed (see LIMITATIONS.md #5): on Windows, `Path.stat().st_ino`
    through Python's default stdlib access path is `0` for a regular file,
    not a usable per-file identity. Rather than store that `0` and have
    every file on that platform look identical to the cursor, the file's
    own creation metadata (`st_ctime`) is used as the stand-in there: it
    still changes when logrotate replaces the file, which is the only
    property this module needs from it. This is declared, not hidden --
    the module docstring and LIMITATIONS.md both say exactly which
    rotation pattern this stand-in does and does not catch.
    """
    stat = path.stat()
    if stat.st_ino:
        return stat.st_ino
    return int(stat.st_ctime_ns)


class AccessLogTailer:
    """Tails one Squid `access.log` file from the last confirmed cursor.

    A line that fails to parse is collected in `TailResult.unparseable`
    and skipped -- never silently dropped, never raised past the caller
    (criterion 3 in `../../CONTRIBUTING.md`: no exception from an
    integration reaches the host). The cursor advances past every line
    read, parseable or not: a malformed line is not retried forever.
    """

    def __init__(
        self,
        path: str | Path,
        *,
        cursor_store: CursorStore | None = None,
    ) -> None:
        self._path = Path(path)
        self._cursor_store = cursor_store if cursor_store is not None else InMemoryCursorStore()

    def read_new_lines(self) -> TailResult:
        if not self._path.exists():
            raise FileNotFoundError(f"access.log not found: {self._path}")

        current_inode = _stable_inode(self._path)
        size = self._path.stat().st_size
        stored = self._cursor_store.load()

        rotation_detected = False
        if stored is None:
            offset = 0
        elif stored.inode != current_inode or size < stored.offset:
            # Either the file identity changed (rename-based rotation) or
            # it is now shorter than where we left off (truncate-based
            # rotation, or a `copytruncate` logrotate policy). Either way,
            # replaying `stored.offset` into this file is wrong -- restart
            # from the top rather than skip or misread.
            rotation_detected = True
            offset = 0
        else:
            offset = stored.offset

        lines: list[AccessLogLine] = []
        unparseable: list[str] = []
        with self._path.open("r", encoding="utf-8", errors="replace") as handle:
            handle.seek(offset)
            while True:
                # `readline()`, not `for line in handle`: the latter reads
                # ahead in internal chunks, which makes `handle.tell()`
                # raise ("telling position disabled by next() call") --
                # `readline()` is the one iteration form that keeps the
                # file position exactly at the end of the line just read.
                raw_line = handle.readline()
                if not raw_line:
                    break
                if not raw_line.endswith("\n"):
                    # An in-progress write: the writer has not flushed the
                    # trailing newline yet. Do not consume this partial
                    # line -- it is read again, complete, on the next call.
                    break
                try:
                    lines.append(parse_line(raw_line))
                except ParseError:
                    unparseable.append(raw_line.rstrip("\n"))
                offset = handle.tell()

        new_cursor = TailCursor(inode=current_inode, offset=offset)
        self._cursor_store.save(new_cursor)

        return TailResult(
            lines=tuple(lines),
            unparseable=tuple(unparseable),
            rotation_detected=rotation_detected,
            cursor_advanced_to=new_cursor,
        )
