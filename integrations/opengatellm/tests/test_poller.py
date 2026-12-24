from __future__ import annotations

from datetime import datetime

import pytest
from opengatellm_neomundi.cursor_store import FileCursorStore
from opengatellm_neomundi.poller import UsageTablePoller
from opengatellm_neomundi.sink import SubmissionResult

# Column order matches poller._row_from_tuple / the real `usage` schema
# confirmed 2026-12-24 (\d usage against a running instance): id is a
# plain auto-increment integer, latency/ttft are integer milliseconds.
_ROW_1 = (
    1,
    datetime(2026, 12, 24, 10, 0, 0),
    1,
    1,
    1,
    1,
    "my-router",
    "albert-large",
    "req-1",
    "/v1/chat/completions",
    500,
    100,
    200,
    100,
    28,
    128,
    0.002,
    0.0001,
    0.00004,
)
_ROW_2 = (
    2,
    datetime(2026, 12, 24, 10, 0, 5),
    1,
    1,
    1,
    1,
    "my-router",
    "albert-large",
    "req-2",
    "/v1/chat/completions",
    600,
    100,
    200,
    90,
    30,
    120,
    0.0019,
    0.0001,
    0.00004,
)


class _FakeCursor:
    def __init__(self, rows: list[tuple]):
        self._rows = rows
        self.last_query = None
        self.last_params = None

    def execute(self, query, params):
        self.last_query = query
        self.last_params = params

    def fetchall(self):
        return self._rows


class _FakeConnection:
    def __init__(self, rows: list[tuple]):
        self._cursor = _FakeCursor(rows)
        self.closed = False

    def cursor(self):
        return self._cursor

    def close(self):
        self.closed = True


class _FakeSink:
    def __init__(self, raise_on_row_id: int | None = None):
        self.submitted_rows: list[int] = []
        self._raise_on_row_id = raise_on_row_id

    def submit(self, row):
        if row.id == self._raise_on_row_id:
            raise ConnectionError("measurement backend unreachable (simulated)")
        self.submitted_rows.append(row.id)
        return SubmissionResult(
            row_id=row.id, submitted=True, request_id=f"req-{row.id}", reason=None
        )


def test_run_once_reads_rows_submits_and_advances_cursor():
    fake_conn = _FakeConnection([_ROW_1, _ROW_2])
    sink = _FakeSink()
    poller = UsageTablePoller(dsn=None, sink=sink, connect=lambda _dsn: fake_conn)

    result = poller.run_once()

    assert result.rows_read == 2
    assert len(result.submitted) == 2
    assert sink.submitted_rows == [1, 2]
    assert result.cursor_advanced_to == 2
    assert fake_conn.closed is True


def test_cursor_does_not_advance_past_a_row_the_sink_could_not_submit():
    fake_conn = _FakeConnection([_ROW_1, _ROW_2])
    sink = _FakeSink(raise_on_row_id=2)
    poller = UsageTablePoller(dsn=None, sink=sink, connect=lambda _dsn: fake_conn)

    with pytest.raises(ConnectionError):
        poller.run_once()

    # row 1 was confirmed submitted and the cursor moved past it; row 2
    # was never confirmed, so a retry next cycle must fetch it again.
    assert sink.submitted_rows == [1]
    assert poller._after == 1


def test_refused_row_still_advances_the_cursor():
    # A row the sink cleanly refuses (e.g. no token usage) was correctly
    # handled, not lost -- it must not be retried forever.
    fake_conn = _FakeConnection([_ROW_1])
    sink = _FakeSink()
    sink.submit = lambda row: SubmissionResult(
        row_id=row.id,
        submitted=False,
        request_id=None,
        reason="no_token_usage_reported_by_provider",
    )
    poller = UsageTablePoller(dsn=None, sink=sink, connect=lambda _dsn: fake_conn)

    result = poller.run_once()

    assert result.rows_read == 1
    assert len(result.refused) == 1
    assert result.cursor_advanced_to == 1


def test_requires_dsn_when_no_fake_connect_is_injected():
    with pytest.raises(ValueError):
        UsageTablePoller(dsn=None, sink=_FakeSink())


def test_cursor_survives_a_simulated_restart_via_file_store(tmp_path):
    cursor_path = tmp_path / "cursor.json"
    fake_conn = _FakeConnection([_ROW_1, _ROW_2])
    sink = _FakeSink()
    poller = UsageTablePoller(
        dsn=None,
        sink=sink,
        connect=lambda _dsn: fake_conn,
        cursor_store=FileCursorStore(cursor_path),
    )

    poller.run_once()

    # A brand new poller instance, as a restarted process would create,
    # must resume from the persisted cursor -- not from the beginning.
    fake_conn_2 = _FakeConnection([])  # nothing new on the real server
    restarted_poller = UsageTablePoller(
        dsn=None,
        sink=_FakeSink(),
        connect=lambda _dsn: fake_conn_2,
        cursor_store=FileCursorStore(cursor_path),
    )

    assert restarted_poller._after == 2
