"""Where recently-seen record IDs survive a process restart.

Logpush delivery is documented by third-party integration guides as
"at-least-once" (occasional duplicate batches); this was **not**
independently confirmed against Cloudflare's own Logpush documentation in
this session -- see docs/ARCHITECTURE_DECISION.md and LIMITATIONS.md.
This store exists regardless, as a defensive measure cheap enough to keep
even if that property turns out to not hold: a bounded set of the most
recently seen `RequestID`/`SessionID` values, so a redelivered batch does
not get classified and risk-qualified twice.

This is a different shape from `squid`'s `FileCursorStore`: Logpush
delivers discrete batch files, not one ever-growing tailed file, so there
is no byte offset to track -- only "have I seen this record's id before."
"""

from __future__ import annotations

import json
from collections import deque
from pathlib import Path
from typing import Protocol

#: How many ids to remember. Bounded, not unbounded -- a real deployment
#: processes far more records than this over its lifetime, and this store
#: only needs to catch a redelivery of the *same* recent batch, not every
#: id ever seen.
_DEFAULT_CAPACITY = 10_000


class DedupStore(Protocol):
    def seen(self, record_id: str) -> bool: ...
    def mark_seen(self, record_id: str) -> None: ...


class InMemoryDedupStore:
    """Default when no store is given: does not survive a restart."""

    def __init__(self, capacity: int = _DEFAULT_CAPACITY) -> None:
        self._ids: deque[str] = deque(maxlen=capacity)
        self._set: set[str] = set()

    def seen(self, record_id: str) -> bool:
        return record_id in self._set

    def mark_seen(self, record_id: str) -> None:
        if record_id in self._set:
            return
        if len(self._ids) == self._ids.maxlen:
            oldest = self._ids.popleft()
            self._set.discard(oldest)
        self._ids.append(record_id)
        self._set.add(record_id)

    def snapshot(self) -> list[str]:
        """The currently remembered ids, oldest first."""
        return list(self._ids)


class FileDedupStore:
    """Persists the recently-seen id set as one JSON array on disk.

    Writes to a temp file then renames over the target -- a crash mid-write
    leaves either the old state or the new one, never a half-written file,
    matching the write pattern already used by `squid`'s `FileCursorStore`.
    """

    def __init__(self, path: str | Path, capacity: int = _DEFAULT_CAPACITY) -> None:
        self._path = Path(path)
        self._memory = InMemoryDedupStore(capacity=capacity)
        if self._path.exists():
            stored = json.loads(self._path.read_text(encoding="utf-8"))
            for record_id in stored.get("ids", []):
                self._memory.mark_seen(record_id)

    def seen(self, record_id: str) -> bool:
        return self._memory.seen(record_id)

    def mark_seen(self, record_id: str) -> None:
        if self._memory.seen(record_id):
            return
        self._memory.mark_seen(record_id)
        payload = json.dumps({"ids": self._memory.snapshot()})
        tmp_path = self._path.with_suffix(self._path.suffix + ".tmp")
        tmp_path.write_text(payload, encoding="utf-8")
        tmp_path.replace(self._path)
