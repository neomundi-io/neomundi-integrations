"""Cloudflare One x NeoMundi -- Shadow AI network-discovery connector.

Reads Cloudflare Gateway's own Logpush datasets (`gateway_http` and
`gateway_network`), classifies destination domains against a versioned
reference list of known AI-service domains, and qualifies the result
against a configurable access policy -- entirely locally, with no
NeoMundi API call. See README.md for what this is, LIMITATIONS.md for
what it structurally cannot do, and docs/ARCHITECTURE_DECISION.md for why.

Second connector in the Shadow AI backlog (`neomundi-team#20`), after
`squid`. Unlike Squid, both Logpush datasets carry real per-record user
attribution (`Email`/`UserID`/`DeviceID`) -- the reason this one was
built next, per the GTM recommendation on that issue.
"""

from __future__ import annotations

from cloudflare_one_neomundi.classifier import AIdomainClassifier, ClassificationResult, DomainRule
from cloudflare_one_neomundi.dedup_store import FileDedupStore, InMemoryDedupStore
from cloudflare_one_neomundi.models import (
    GatewayHttpRecord,
    GatewayNetworkRecord,
    NetworkAIAccessEvent,
)
from cloudflare_one_neomundi.parser import (
    ParseError,
    extract_http_domain,
    extract_network_domain,
    parse_http_line,
    parse_network_line,
)
from cloudflare_one_neomundi.pipeline import ScanResult, scan_file
from cloudflare_one_neomundi.risk import AccessPolicy, RiskQualifier, RiskReport, VendorSummary

__version__ = "0.1.0"

__all__ = [
    "AIdomainClassifier",
    "ClassificationResult",
    "DomainRule",
    "FileDedupStore",
    "InMemoryDedupStore",
    "GatewayHttpRecord",
    "GatewayNetworkRecord",
    "NetworkAIAccessEvent",
    "ParseError",
    "extract_http_domain",
    "extract_network_domain",
    "parse_http_line",
    "parse_network_line",
    "ScanResult",
    "scan_file",
    "AccessPolicy",
    "RiskQualifier",
    "RiskReport",
    "VendorSummary",
    "__version__",
]
