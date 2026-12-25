"""Palo Alto AI Access Security x NeoMundi -- Shadow AI network-discovery connector.

Reads Palo Alto's own "AI Conversation Log" (Strata Logging Service),
classifies destination domains, and qualifies the result against a
configurable access policy and against Palo Alto's own
Sanctioned/Unsanctioned/Tolerated verdict -- entirely locally, with no
NeoMundi API call. See README.md for what this is, LIMITATIONS.md for
what it structurally cannot do, and docs/ARCHITECTURE_DECISION.md for why.

🔴 This package never reads the log's `content`/`content_extracted`
fields, by design -- see models.py and parser.py.
"""

from __future__ import annotations

from palo_alto_ai_access_neomundi.classifier import (
    AIdomainClassifier,
    ClassificationResult,
    DomainRule,
)
from palo_alto_ai_access_neomundi.models import AIConversationLogRecord
from palo_alto_ai_access_neomundi.parser import ParseError, extract_domain, parse_line
from palo_alto_ai_access_neomundi.pipeline import ScanResult, scan_file
from palo_alto_ai_access_neomundi.risk import (
    AccessPolicy,
    ClassifiedRecord,
    RiskQualifier,
    RiskReport,
    VendorSummary,
)

__version__ = "0.1.0"

__all__ = [
    "AIdomainClassifier",
    "ClassificationResult",
    "DomainRule",
    "AIConversationLogRecord",
    "ParseError",
    "extract_domain",
    "parse_line",
    "ScanResult",
    "scan_file",
    "AccessPolicy",
    "ClassifiedRecord",
    "RiskQualifier",
    "RiskReport",
    "VendorSummary",
    "__version__",
]
