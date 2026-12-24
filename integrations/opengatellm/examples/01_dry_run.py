"""Dry run: shows the shape of a poll cycle without touching any network.

Runnable as published -- no key, no database, no provider, no cost. This
is the honest equivalent of what a real run looks like, with the two real
dependencies (the OpenGateLLM database and the NeoMundi API) replaced by
in-memory fakes -- it demonstrates the plumbing, not a qualified result.
See ../LIMITATIONS.md and ../docs/ARCHITECTURE_DECISION.md before treating
any number here as a measurement.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from opengatellm_neomundi.poller import UsageTablePoller
from opengatellm_neomundi.sink import MeasurementSink


class _InMemoryCursor:
    def __init__(self, rows):
        self._rows = rows

    def execute(self, query, params):
        pass

    def fetchall(self):
        return self._rows


class _InMemoryConnection:
    def __init__(self, rows):
        self._rows = rows

    def cursor(self):
        return _InMemoryCursor(self._rows)

    def close(self):
        pass


@dataclass
class _EchoClient:
    """Stands in for NeoMundiClient: never opens a socket."""

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        return False

    def govern(self, **kwargs):
        print(f"  (dry run) would call NeoMundiClient.govern({kwargs})")

        class _Result:
            request_id = "dry-run-no-request-id"

        return _Result()


def main() -> None:
    # Column order and types match the real `usage` schema confirmed
    # 2026-12-24 (\d usage against a running instance): id is a plain
    # auto-increment integer, latency/ttft are integer milliseconds.
    fake_rows = [
        (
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
        ),
        (
            # No token usage reported -- this row will be refused, not estimated.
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
            300,
            None,
            200,
            None,
            None,
            None,
            None,
            None,
            None,
        ),
    ]

    sink = MeasurementSink(
        base_url="https://api.neomundi.io",
        api_key="ct_test_dry_run",
        client_factory=lambda: _EchoClient(),
    )
    poller = UsageTablePoller(
        dsn=None,
        sink=sink,
        connect=lambda _dsn: _InMemoryConnection(fake_rows),
    )

    result = poller.run_once()
    print(
        f"rows_read={result.rows_read} submitted={len(result.submitted)} refused={len(result.refused)}"
    )
    for refusal in result.refused:
        print(f"  refused row {refusal.row_id}: {refusal.reason}")


if __name__ == "__main__":
    main()
