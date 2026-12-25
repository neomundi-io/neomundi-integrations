"""Glue: read one AI Conversation Log batch file -> classify -> qualify.

This is the connector's entrypoint (see INTEGRATION.yaml -> entrypoint).
It never calls the NeoMundi API -- see ../../docs/ARCHITECTURE_DECISION.md:
even with Palo Alto's own DLP verdicts and classification available,
`govern()` still requires a real `token_count` this schema never
reports. Running this costs nothing and opens no socket beyond reading a
local file; it never fetches the batch from Cortex Data Lake itself,
same division of responsibility as `squid`/`cloudflare-one`.
"""

from __future__ import annotations

import gzip
from dataclasses import dataclass
from pathlib import Path

from palo_alto_ai_access_neomundi.classifier import AIdomainClassifier
from palo_alto_ai_access_neomundi.models import AIConversationLogRecord
from palo_alto_ai_access_neomundi.parser import ParseError, extract_domain, parse_line
from palo_alto_ai_access_neomundi.risk import (
    AccessPolicy,
    ClassifiedRecord,
    RiskQualifier,
    RiskReport,
)


@dataclass(frozen=True, slots=True)
class ScanResult:
    lines_read: int
    unparseable: tuple[str, ...]
    classified: tuple[ClassifiedRecord, ...]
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
    """Read one AI Conversation Log batch file (NDJSON, plain or `.gz`)."""
    lines_read = 0
    unparseable: list[str] = []
    classified: list[ClassifiedRecord] = []

    with _open_lines(path) as handle:
        for raw_line in handle:
            raw_line = raw_line.rstrip("\n")
            if not raw_line.strip():
                continue
            lines_read += 1
            try:
                record: AIConversationLogRecord = parse_line(raw_line)
            except ParseError:
                unparseable.append(raw_line)
                continue

            domain = extract_domain(record)
            match = classifier.classify(domain)
            if match is None:
                continue  # not a known AI-service domain -- not an event, not an error

            classified.append(
                ClassifiedRecord(
                    record=record, vendor=match.vendor, domain=match.matched_domain, kind=match.kind
                )
            )

    report = RiskQualifier(policy).qualify(classified)
    return ScanResult(
        lines_read=lines_read,
        unparseable=tuple(unparseable),
        classified=tuple(classified),
        report=report,
    )
