#!/usr/bin/env python3
"""Reproducible end-to-end run: scan a bundled, synthetic Squid access.log.

Runs with no key, no network socket, no NeoMundi account -- see
docs/ARCHITECTURE_DECISION.md for why that is possible at all for this
connector. `sample_access.log` and `sample_policy.yaml` are fabricated for
this example; they are not data from any real network or organisation.

    python examples/01_scan_sample_log.py
"""

from __future__ import annotations

import socket
from pathlib import Path

import yaml

from squid_neomundi import AIdomainClassifier, AccessPolicy, scan_once

_HERE = Path(__file__).resolve().parent


def _forbid_sockets() -> None:
    """Prove the claim in the module docstring, not just assert it."""

    def _raise(*_args, **_kwargs):
        raise AssertionError("this example must never open a network socket")

    socket.socket = _raise  # type: ignore[assignment]


def main() -> None:
    _forbid_sockets()

    policy_data = yaml.safe_load((_HERE / "sample_policy.yaml").read_text(encoding="utf-8"))
    policy = AccessPolicy(allowed_domains=frozenset(policy_data["allowed_domains"]))
    classifier = AIdomainClassifier.from_default_list()

    result = scan_once(
        str(_HERE / "sample_access.log"),
        classifier=classifier,
        policy=policy,
    )

    print(f"Lines read: {len(result.tail.lines)}")
    print(f"Unparseable lines: {len(result.tail.unparseable)}")
    for bad in result.tail.unparseable:
        print(f"  - {bad!r}")
    print(f"AI-domain events classified: {len(result.events)}")
    print()

    print("Authorized by the example policy (sample_policy.yaml):")
    for row in result.report.authorized:
        print(
            f"  {row.vendor:12s} {row.domain:20s} {row.event_count:2d} event(s), "
            f"{row.distinct_clients} client(s), {row.total_bytes} bytes"
        )

    print()
    print("NOT authorized by the example policy -- not reviewed, not necessarily forbidden:")
    for row in result.report.unauthorized:
        print(
            f"  {row.vendor:12s} {row.domain:20s} {row.event_count:2d} event(s), "
            f"{row.distinct_clients} client(s), {row.total_bytes} bytes"
        )


if __name__ == "__main__":
    main()
