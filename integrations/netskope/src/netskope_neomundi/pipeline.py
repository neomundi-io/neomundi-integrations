"""Glue: read one flattened Netskope event export -> classify -> qualify.

This is the connector's entrypoint (see INTEGRATION.yaml -> entrypoint).
It never calls the NeoMundi API -- see ../../docs/ARCHITECTURE_DECISION.md:
`govern()` requires a real `token_count`, which this schema never
reports, same structural ceiling as the rest of this catalogue's Shadow
AI backlog. Running this costs nothing and opens no socket beyond
reading a local file; it never calls Netskope's own REST API itself,
same division of responsibility as `squid`/`cloudflare-one`/
`palo-alto-ai-access`/`defender-cloud-apps`.

No deduplication store, unlike `cloudflare_one_neomundi.scan_file`:
this session did not independently confirm an at-least-once delivery
property for whatever export tooling a caller uses to flatten
Netskope's own paginated API response (see models.py/parser.py) --
building a defensive dedup mechanism against an unconfirmed concern
would be exactly the kind of invented property this catalogue's "never
invent" rule forbids.
"""

from __future__ import annotations

import gzip
from dataclasses import dataclass
from pathlib import Path

from netskope_neomundi.classifier import AIdomainClassifier
from netskope_neomundi.models import NetworkAIAccessEvent
from netskope_neomundi.parser import ParseError, extract_domain, parse_line
from netskope_neomundi.risk import AccessPolicy, RiskQualifier, RiskReport


@dataclass(frozen=True, slots=True)
class ScanResult:
    lines_read: int
    unparseable: tuple[str, ...]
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
    classifier: AIdomainClassifier,
    policy: AccessPolicy,
) -> ScanResult:
    """Read one flattened Netskope event export (NDJSON, plain or `.gz`)."""
    lines_read = 0
    unparseable: list[str] = []
    events: list[NetworkAIAccessEvent] = []

    with _open_lines(path) as handle:
        for raw_line in handle:
            raw_line = raw_line.rstrip("\n")
            if not raw_line.strip():
                continue
            lines_read += 1
            try:
                record = parse_line(raw_line)
            except ParseError:
                unparseable.append(raw_line)
                continue

            domain = extract_domain(record)
            match = classifier.classify(domain)
            if match is None:
                continue  # not a known AI-service domain -- not an event, not an error

            events.append(
                NetworkAIAccessEvent(
                    timestamp=record.timestamp,
                    user=record.user,
                    device=record.device,
                    vendor=match.vendor,
                    domain=match.matched_domain,
                    kind=match.kind,
                    action=record.action,
                    numbytes=record.numbytes,
                    client_bytes=record.client_bytes,
                    server_bytes=record.server_bytes,
                )
            )

    report = RiskQualifier(policy).qualify(events)
    return ScanResult(
        lines_read=lines_read,
        unparseable=tuple(unparseable),
        events=tuple(events),
        report=report,
    )
