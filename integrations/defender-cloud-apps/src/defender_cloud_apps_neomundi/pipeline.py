"""Glue: read one Defender for Cloud Apps aggregated report -> classify -> qualify.

This is the connector's entrypoint (see INTEGRATION.yaml -> entrypoint).
It never calls the NeoMundi API -- see ../../docs/ARCHITECTURE_DECISION.md:
this schema has no `token_count` field, same structural ceiling as the
rest of this catalogue's Shadow AI backlog. Running this costs nothing
and opens no socket beyond reading a local file; it never calls the
Microsoft Graph API itself, same division of responsibility as
`squid`/`cloudflare-one`/`palo-alto-ai-access`.
"""

from __future__ import annotations

import gzip
from dataclasses import dataclass
from pathlib import Path

from defender_cloud_apps_neomundi.classifier import AIdomainClassifier
from defender_cloud_apps_neomundi.parser import ParseError, extract_domains, parse_report
from defender_cloud_apps_neomundi.risk import (
    AccessPolicy,
    ClassifiedApp,
    RiskQualifier,
    RiskReport,
)


@dataclass(frozen=True, slots=True)
class ScanResult:
    apps_read: int
    unparseable: tuple[str, ...]
    classified: tuple[ClassifiedApp, ...]
    report: RiskReport


def _read_text(path: str | Path) -> str:
    path = Path(path)
    if path.suffix == ".gz":
        with gzip.open(path, "rt", encoding="utf-8", errors="replace") as handle:
            return handle.read()
    return path.read_text(encoding="utf-8", errors="replace")


def scan_file(
    path: str | Path,
    *,
    classifier: AIdomainClassifier,
    policy: AccessPolicy,
) -> ScanResult:
    """Read one aggregated-report JSON document (plain or `.gz`).

    Unlike `squid.scan_once`/`cloudflare_one_neomundi.scan_file`/
    `palo_alto_ai_access_neomundi.scan_file`, this reads a single JSON
    document, not an NDJSON stream -- see parser.py.
    """
    text = _read_text(path)
    try:
        rows, unparseable = parse_report(text)
    except ParseError as exc:
        raise ParseError(f"could not parse report at {path}: {exc}") from exc

    classified: list[ClassifiedApp] = []
    for app in rows:
        match = classifier.classify_any(extract_domains(app))
        if match is None:
            continue  # no domain of this app matches a known AI-service -- not an event, not an error
        classified.append(
            ClassifiedApp(
                app=app, vendor=match.vendor, matched_domain=match.matched_domain, kind=match.kind
            )
        )

    report = RiskQualifier(policy).qualify(classified)
    return ScanResult(
        apps_read=len(rows),
        unparseable=tuple(unparseable),
        classified=tuple(classified),
        report=report,
    )
