#!/usr/bin/env python3
"""Reproducible end-to-end run: scan a bundled, synthetic Netskope event log.

Runs with no key, no network socket, no Netskope account. The bundled
sample log carries only synthetic, fabricated metadata -- no real user,
no real device, no real traffic.

    python examples/01_scan_sample_log.py
"""

from __future__ import annotations

import socket
from pathlib import Path

import yaml
from netskope_neomundi import AccessPolicy, AIdomainClassifier, scan_file

_HERE = Path(__file__).resolve().parent


def _forbid_sockets() -> None:
    def _raise(*_args, **_kwargs):
        raise AssertionError("this example must never open a network socket")

    socket.socket = _raise  # type: ignore[assignment]


def main() -> None:
    _forbid_sockets()

    policy_data = yaml.safe_load((_HERE / "sample_policy.yaml").read_text(encoding="utf-8"))
    policy = AccessPolicy(allowed_domains=frozenset(policy_data["allowed_domains"]))
    classifier = AIdomainClassifier.from_default_list()

    result = scan_file(
        _HERE / "sample_netskope_events.ndjson", classifier=classifier, policy=policy
    )

    print(f"Lines read: {result.lines_read}")
    print(f"Unparseable: {len(result.unparseable)}")
    print(f"AI-domain events classified: {len(result.events)}")
    print()

    print("Authorized by the example policy:")
    for row in result.report.authorized:
        print(
            f"  {row.vendor:12s} {row.domain:20s} {row.event_count:2d} event(s), "
            f"{row.distinct_users} user(s), {row.distinct_devices} device(s), "
            f"{row.total_bytes} bytes"
        )

    print()
    print("NOT authorized -- not reviewed, not necessarily forbidden:")
    for row in result.report.unauthorized:
        print(
            f"  {row.vendor:12s} {row.domain:20s} {row.event_count:2d} event(s), "
            f"{row.distinct_users} user(s), {row.distinct_devices} device(s), "
            f"{row.total_bytes} bytes"
        )


if __name__ == "__main__":
    main()
