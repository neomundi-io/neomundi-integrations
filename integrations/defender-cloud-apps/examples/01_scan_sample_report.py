#!/usr/bin/env python3
"""Reproducible end-to-end run: scan a bundled, synthetic aggregated report.

Runs with no key, no network socket, no Microsoft tenant. The bundled
sample report carries only synthetic, fabricated metadata -- no real
user, no real app telemetry.

    python examples/01_scan_sample_report.py
"""

from __future__ import annotations

import socket
from pathlib import Path

import yaml
from defender_cloud_apps_neomundi import AccessPolicy, AIdomainClassifier, scan_file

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
        _HERE / "sample_aggregated_apps_details.json", classifier=classifier, policy=policy
    )

    print(f"Apps read: {result.apps_read}")
    print(f"Unparseable: {len(result.unparseable)}")
    print(f"AI-vendor apps classified: {len(result.classified)}")
    print()

    print("Authorized by the example policy:")
    for row in result.report.authorized:
        flag = " <- disagrees with Defender" if row.disagrees_with_defender else ""
        upload = f"{row.upload_bytes_total}B" if row.upload_bytes_total is not None else "n/a"
        print(
            f"  {row.vendor:12s} {row.app_count} app(s), {row.transaction_count} transaction(s), "
            f"{row.user_count_sum} user-count(sum), upload {upload}, risk {row.max_risk_score}{flag}"
        )

    print()
    print("NOT authorized -- not reviewed, not necessarily forbidden:")
    for row in result.report.unauthorized:
        flag = " <- disagrees with Defender" if row.disagrees_with_defender else ""
        upload = f"{row.upload_bytes_total}B" if row.upload_bytes_total is not None else "n/a"
        print(
            f"  {row.vendor:12s} {row.app_count} app(s), {row.transaction_count} transaction(s), "
            f"{row.user_count_sum} user-count(sum), upload {upload}, risk {row.max_risk_score}{flag}"
        )


if __name__ == "__main__":
    main()
