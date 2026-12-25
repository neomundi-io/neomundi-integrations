"""Glue: read one Logpush batch file -> classify -> qualify, in one call.

This is the connector's entrypoint (see INTEGRATION.yaml -> entrypoint).
It never calls the NeoMundi API -- see ../../docs/ARCHITECTURE_DECISION.md
for why that is a structural property of what these two Logpush datasets
can provide, not a feature left unbuilt. Running this costs nothing and
opens no socket beyond reading a local file -- it does not fetch the
batch from R2/S3 itself; that is the caller's own Logpush consumer, same
division of responsibility as `squid`'s `AccessLogTailer` not fetching
`access.log` from a remote host.
"""

from __future__ import annotations

import gzip
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from cloudflare_one_neomundi.classifier import AIdomainClassifier
from cloudflare_one_neomundi.dedup_store import DedupStore, InMemoryDedupStore
from cloudflare_one_neomundi.models import NetworkAIAccessEvent
from cloudflare_one_neomundi.parser import (
    ParseError,
    extract_http_domain,
    extract_network_domain,
    parse_http_line,
    parse_network_line,
)
from cloudflare_one_neomundi.risk import AccessPolicy, RiskQualifier, RiskReport

Dataset = Literal["http", "network"]


@dataclass(frozen=True, slots=True)
class ScanResult:
    lines_read: int
    unparseable: tuple[str, ...]
    duplicates_skipped: int
    events: tuple[NetworkAIAccessEvent, ...]
    report: RiskReport


def _open_lines(path: str | Path):
    path = Path(path)
    if path.suffix == ".gz":
        return gzip.open(path, "rt", encoding="utf-8", errors="replace")
    return path.open("r", encoding="utf-8", errors="replace")


def scan_file(
    path: str | Path,
    *,
    dataset: Dataset,
    classifier: AIdomainClassifier,
    policy: AccessPolicy,
    dedup_store: DedupStore | None = None,
) -> ScanResult:
    """Read one Logpush batch file (plain NDJSON or `.gz`), classify, qualify.

    `dataset` names which Logpush job this file came from -- a real
    Logpush job is configured for exactly one dataset
    (https://developers.cloudflare.com/logs/get-started/, read
    2026-12-25), so this is never guessed or auto-detected.
    """
    store = dedup_store if dedup_store is not None else InMemoryDedupStore()

    lines_read = 0
    unparseable: list[str] = []
    duplicates_skipped = 0
    events: list[NetworkAIAccessEvent] = []

    with _open_lines(path) as handle:
        for raw_line in handle:
            raw_line = raw_line.rstrip("\n")
            if not raw_line.strip():
                continue
            lines_read += 1
            try:
                if dataset == "http":
                    record = parse_http_line(raw_line)
                    record_id = record.request_id or record.session_id
                    domain = extract_http_domain(record)
                    email, user_id, device_id = record.email, record.user_id, record.device_id
                    when, action = record.datetime, record.action
                else:
                    record = parse_network_line(raw_line)
                    record_id = record.session_id
                    domain = extract_network_domain(record)
                    email, user_id, device_id = record.email, record.user_id, record.device_id
                    when, action = record.datetime, record.action
            except ParseError:
                unparseable.append(raw_line)
                continue

            if record_id is not None:
                if store.seen(record_id):
                    duplicates_skipped += 1
                    continue
                store.mark_seen(record_id)

            match = classifier.classify(domain)
            if match is None:
                continue  # not a known AI-service domain -- not an event, not an error

            events.append(
                NetworkAIAccessEvent(
                    dataset=dataset,
                    datetime=when,
                    email=email,
                    user_id=user_id,
                    device_id=device_id,
                    vendor=match.vendor,
                    domain=match.matched_domain,
                    kind=match.kind,
                    action=action,
                    request_or_session_id=record_id,
                )
            )

    report = RiskQualifier(policy).qualify(events)
    return ScanResult(
        lines_read=lines_read,
        unparseable=tuple(unparseable),
        duplicates_skipped=duplicates_skipped,
        events=tuple(events),
        report=report,
    )
