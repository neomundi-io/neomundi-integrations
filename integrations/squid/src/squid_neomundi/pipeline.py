"""Glue: tail -> classify -> qualify, in one call.

This is the connector's entrypoint (see INTEGRATION.yaml -> entrypoint).
It never calls the NeoMundi API -- see ../../docs/ARCHITECTURE_DECISION.md
for why that is a structural property of what Squid's access log can
provide, not a feature left unbuilt. Running this costs nothing and opens
no socket beyond reading a local file.
"""

from __future__ import annotations

from dataclasses import dataclass

from squid_neomundi.classifier import AIdomainClassifier
from squid_neomundi.cursor_store import CursorStore
from squid_neomundi.models import NetworkAIAccessEvent
from squid_neomundi.parser import extract_domain
from squid_neomundi.risk import AccessPolicy, RiskQualifier, RiskReport
from squid_neomundi.tailer import AccessLogTailer, TailResult


@dataclass(frozen=True, slots=True)
class ScanResult:
    tail: TailResult
    events: tuple[NetworkAIAccessEvent, ...]
    report: RiskReport


def scan_once(
    access_log_path: str,
    *,
    classifier: AIdomainClassifier,
    policy: AccessPolicy,
    cursor_store: CursorStore | None = None,
) -> ScanResult:
    """Read whatever is new in `access_log_path`, classify it, qualify it.

    Call again on a schedule (cron, a systemd timer, a loop with a sleep)
    for continuous monitoring -- this function does not loop or sleep
    itself, matching the `run_once()` shape this catalogue's `opengatellm`
    connector already uses for the same reason: the caller owns scheduling,
    this module owns reading correctly once.
    """
    tailer = AccessLogTailer(access_log_path, cursor_store=cursor_store)
    tail_result = tailer.read_new_lines()

    events: list[NetworkAIAccessEvent] = []
    for entry in tail_result.lines:
        domain = extract_domain(entry)
        match = classifier.classify(domain)
        if match is None:
            continue  # not a known AI-service domain -- not an event, not an error
        events.append(
            NetworkAIAccessEvent(
                timestamp=entry.timestamp,
                client_address=entry.client_address,
                vendor=match.vendor,
                domain=match.matched_domain,
                kind=match.kind,
                method=entry.method,
                http_status=entry.http_status,
                bytes_sent=entry.bytes_sent,
                elapsed_ms=entry.elapsed_ms,
            )
        )

    report = RiskQualifier(policy).qualify(events)
    return ScanResult(tail=tail_result, events=tuple(events), report=report)
