"""Squid x NeoMundi -- Shadow AI network-discovery connector.

Reads Squid's own `access.log`, classifies destination domains against a
versioned reference list of known AI-service domains, and qualifies the
result against a configurable access policy -- entirely locally, with no
NeoMundi API call. See README.md for what this is, LIMITATIONS.md for what
it structurally cannot do, and docs/ARCHITECTURE_DECISION.md for why.
"""

from __future__ import annotations

from squid_neomundi.classifier import AIdomainClassifier, ClassificationResult, DomainRule
from squid_neomundi.cursor_store import FileCursorStore, InMemoryCursorStore, TailCursor
from squid_neomundi.models import AccessLogLine, NetworkAIAccessEvent
from squid_neomundi.parser import ParseError, extract_domain, parse_line
from squid_neomundi.pipeline import ScanResult, scan_once
from squid_neomundi.risk import AccessPolicy, RiskQualifier, RiskReport, VendorSummary
from squid_neomundi.tailer import AccessLogTailer, TailResult

__version__ = "0.1.0"

__all__ = [
    "AIdomainClassifier",
    "ClassificationResult",
    "DomainRule",
    "FileCursorStore",
    "InMemoryCursorStore",
    "TailCursor",
    "AccessLogLine",
    "NetworkAIAccessEvent",
    "ParseError",
    "extract_domain",
    "parse_line",
    "ScanResult",
    "scan_once",
    "AccessPolicy",
    "RiskQualifier",
    "RiskReport",
    "VendorSummary",
    "AccessLogTailer",
    "TailResult",
    "__version__",
]
