"""Read-only, external, post-hoc poller over OpenGateLLM's `usage` table.

Never imports, patches, or executes any OpenGateLLM code: the only
coupling to OpenGateLLM is the SQL column list in models.UsageRow, which
must be re-checked against api/infrastructure/postgres/models.py of the
exact OpenGateLLM version/image digest deployed before trusting this
against a new instance (see docs/ARCHITECTURE_DECISION.md §2).

The cursor is `id` alone, not `(created, id)`: a real `\\d usage` against
a running instance (2026-12-24) showed only `usage_pkey PRIMARY KEY
btree(id)` -- no index at all on `created`. `id` is a plain auto-increment
integer that only grows with insertion order, so `WHERE id > :after_id
ORDER BY id` is both correct (a row observed after another always has a
higher id) and the one query shape that actually uses an index here;
`(created, id)` would force a sort or a sequential scan as the table
grows -- see docs/QUALIFICATION_PLAN.md §5.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Protocol

from opengatellm_neomundi.cursor_store import CursorStore, InMemoryCursorStore
from opengatellm_neomundi.models import UsageRow
from opengatellm_neomundi.sink import MeasurementSink, SubmissionResult

_SELECT_NEW_ROWS = """
    SELECT id, created, user_id, key_id, router_id, provider_id,
           router_name, provider_model_name, request_id, endpoint,
           latency, ttft, status, prompt_tokens, completion_tokens,
           total_tokens, cost, kwh, kgco2eq
    FROM usage
    WHERE id > %(after_id)s
    ORDER BY id ASC
    LIMIT %(batch_size)s
"""


class _Cursor(Protocol):
    def execute(self, query: str, params: dict) -> None: ...
    def fetchall(self) -> list[tuple]: ...


class _Connection(Protocol):
    def cursor(self) -> _Cursor: ...
    def close(self) -> None: ...


@dataclass(frozen=True, slots=True)
class PollResult:
    rows_read: int
    submitted: list[SubmissionResult] = field(default_factory=list)
    refused: list[SubmissionResult] = field(default_factory=list)
    cursor_advanced_to: int | None = None


def _row_from_tuple(t: tuple) -> UsageRow:
    return UsageRow(
        id=t[0],
        created=t[1],
        user_id=t[2],
        key_id=t[3],
        router_id=t[4],
        provider_id=t[5],
        router_name=t[6],
        provider_model_name=t[7],
        request_id=t[8],
        endpoint=t[9],
        latency=t[10],
        ttft=t[11],
        status=t[12],
        prompt_tokens=t[13],
        completion_tokens=t[14],
        total_tokens=t[15],
        cost=t[16],
        kwh=t[17],
        kgco2eq=t[18],
    )


class UsageTablePoller:
    """Polls `usage` for rows with `id` greater than the last confirmed cursor.

    The cursor only advances past a row once `sink.submit()` has returned
    (submitted or cleanly refused) -- if the sink call raises, the cursor
    stays put and that row is retried on the next cycle (see the
    "measurement backend unreachable" refusal in INTEGRATION.yaml). A row
    that is cleanly refused (e.g. no token usage) still advances the
    cursor: it was correctly handled, not lost.

    With no `cursor_store`, the cursor lives in memory only and a process
    restart replays every row from `after` (0, meaning "from the start")
    -- fine for a one-shot test instance, not for anything billed. Pass a
    `FileCursorStore` (see cursor_store.py) to persist it across restarts.
    """

    def __init__(
        self,
        *,
        dsn: str | None,
        sink: MeasurementSink,
        connect: Callable[[str], _Connection] | None = None,
        batch_size: int = 500,
        after: int = 0,
        cursor_store: CursorStore | None = None,
    ) -> None:
        if connect is None:
            if dsn is None:
                raise ValueError("dsn is required unless a fake `connect` is injected for tests")
            import psycopg  # imported lazily: tests inject a fake `connect` instead

            connect = psycopg.connect
        self._dsn = dsn
        self._sink = sink
        self._connect = connect
        self._batch_size = batch_size
        self._cursor_store = cursor_store if cursor_store is not None else InMemoryCursorStore()
        loaded = self._cursor_store.load()
        self._after = loaded if loaded is not None else after

    def run_once(self) -> PollResult:
        conn = self._connect(self._dsn)  # type: ignore[arg-type]
        try:
            cur = conn.cursor()
            cur.execute(
                _SELECT_NEW_ROWS,
                {
                    "after_id": self._after,
                    "batch_size": self._batch_size,
                },
            )
            rows = [_row_from_tuple(t) for t in cur.fetchall()]
        finally:
            conn.close()

        submitted: list[SubmissionResult] = []
        refused: list[SubmissionResult] = []
        for row in rows:
            result = self._sink.submit(row)  # raises -> cursor stays, caller retries
            (submitted if result.submitted else refused).append(result)
            self._after = row.id
            self._cursor_store.save(self._after)

        return PollResult(
            rows_read=len(rows),
            submitted=submitted,
            refused=refused,
            cursor_advanced_to=self._after if rows else None,
        )
