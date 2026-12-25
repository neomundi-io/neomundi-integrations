"""Microsoft Defender for Cloud Apps x NeoMundi -- Shadow AI discovery connector.

Reads Microsoft's own Cloud App Discovery aggregated report
(`aggregatedAppsDetails`), classifies each discovered app's domains, and
qualifies the result against a configurable access policy and against
Microsoft's own `"Sanctioned"` tag -- entirely locally, with no NeoMundi
API call. See README.md for what this is, LIMITATIONS.md for what it
structurally cannot do, and docs/ARCHITECTURE_DECISION.md for why.

🔴 This connector's report is pre-aggregated by Microsoft over a whole
reporting period -- one row per app, never one row per network event,
and `user_count` is a count, never a set of identities. See models.py.
"""

from __future__ import annotations

from defender_cloud_apps_neomundi.classifier import (
    AIdomainClassifier,
    ClassificationResult,
    DomainRule,
)
from defender_cloud_apps_neomundi.models import DiscoveredAppDetail
from defender_cloud_apps_neomundi.parser import ParseError, extract_domains, parse_report
from defender_cloud_apps_neomundi.pipeline import ScanResult, scan_file
from defender_cloud_apps_neomundi.risk import (
    AccessPolicy,
    ClassifiedApp,
    RiskQualifier,
    RiskReport,
    VendorSummary,
)

__version__ = "0.1.0"

__all__ = [
    "AIdomainClassifier",
    "ClassificationResult",
    "DomainRule",
    "DiscoveredAppDetail",
    "ParseError",
    "extract_domains",
    "parse_report",
    "ScanResult",
    "scan_file",
    "AccessPolicy",
    "ClassifiedApp",
    "RiskQualifier",
    "RiskReport",
    "VendorSummary",
    "__version__",
]
