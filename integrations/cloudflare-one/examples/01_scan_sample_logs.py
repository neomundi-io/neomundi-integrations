#!/usr/bin/env python3
"""Reproducible end-to-end run: scan bundled, synthetic Logpush batches.

Runs with no key, no network socket, no Cloudflare account -- see
docs/ARCHITECTURE_DECISION.md for why that is possible at all for this
connector. `sample_gateway_http.ndjson`, `sample_gateway_network.ndjson`
and `sample_policy.yaml` are fabricated for this example; they are not
data from any real Cloudflare account.

    python examples/01_scan_sample_logs.py
"""

from __future__ import annotations

import socket
from pathlib import Path

import yaml
from cloudflare_one_neomundi import AccessPolicy, AIdomainClassifier, scan_file

_HERE = Path(__file__).resolve().parent


def _forbid_sockets() -> None:
    """Prove the claim in the module docstring, not just assert it."""

    def _raise(*_args, **_kwargs):
        raise AssertionError("this example must never open a network socket")

    socket.socket = _raise  # type: ignore[assignment]


def _print_report(label: str, report) -> None:
    print(f"-- {label} --")
    print("Authorized by the example policy (sample_policy.yaml):")
    for row in report.authorized:
        print(
            f"  {row.vendor:12s} {row.domain:20s} {row.event_count:2d} event(s), "
            f"{row.distinct_users} user(s), {row.distinct_devices} device(s)"
        )
    print("NOT authorized -- not reviewed, not necessarily forbidden:")
    for row in report.unauthorized:
        print(
            f"  {row.vendor:12s} {row.domain:20s} {row.event_count:2d} event(s), "
            f"{row.distinct_users} user(s), {row.distinct_devices} device(s)"
        )
    print()


def main() -> None:
    _forbid_sockets()

    policy_data = yaml.safe_load((_HERE / "sample_policy.yaml").read_text(encoding="utf-8"))
    policy = AccessPolicy(allowed_domains=frozenset(policy_data["allowed_domains"]))
    classifier = AIdomainClassifier.from_default_list()

    http_result = scan_file(
        _HERE / "sample_gateway_http.ndjson",
        dataset="http",
        classifier=classifier,
        policy=policy,
    )
    print(
        f"gateway_http: {http_result.lines_read} lines read, "
        f"{len(http_result.unparseable)} unparseable, "
        f"{len(http_result.events)} AI-domain events"
    )
    _print_report("gateway_http", http_result.report)

    network_result = scan_file(
        _HERE / "sample_gateway_network.ndjson",
        dataset="network",
        classifier=classifier,
        policy=policy,
    )
    print(
        f"gateway_network: {network_result.lines_read} lines read, "
        f"{len(network_result.events)} AI-domain events"
    )
    _print_report("gateway_network", network_result.report)


if __name__ == "__main__":
    main()
