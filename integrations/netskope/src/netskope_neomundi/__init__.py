"""Netskope x NeoMundi -- Shadow AI network-discovery connector.

Reads Netskope's own general REST API v2 cloud-app visibility events
(`page`/`application`), classifies destination domains against a
versioned reference list, and qualifies the result against a
configurable access policy -- entirely locally, with no NeoMundi API
call. See README.md for what this is, LIMITATIONS.md for what it
structurally cannot do, and docs/ARCHITECTURE_DECISION.md for why.

🔴 This connector deliberately targets Netskope's general event schema,
never its own AI-specific classification feature -- see models.py.
"""

from __future__ import annotations

from netskope_neomundi.classifier import AIdomainClassifier, ClassificationResult, DomainRule
from netskope_neomundi.models import NetskopeEvent, NetworkAIAccessEvent
from netskope_neomundi.parser import ParseError, extract_domain, parse_line
from netskope_neomundi.pipeline import ScanResult, scan_file
from netskope_neomundi.risk import AccessPolicy, RiskQualifier, RiskReport, VendorSummary

__version__ = "0.1.0"

__all__ = [
    "AIdomainClassifier",
    "ClassificationResult",
    "DomainRule",
    "NetskopeEvent",
    "NetworkAIAccessEvent",
    "ParseError",
    "extract_domain",
    "parse_line",
    "ScanResult",
    "scan_file",
    "AccessPolicy",
    "RiskQualifier",
    "RiskReport",
    "VendorSummary",
    "__version__",
]
