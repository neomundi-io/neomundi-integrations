"""Qualify observed network-level AI-domain access against a reference policy.

This is the one place in the connector that produces a verdict rather
than a parsed fact. The verdict is bounded on purpose: a network access to
an AI-service domain establishes that a connection to that domain
happened, from that client, at that time -- it does **not** establish
that any content was sent, that a human authorized it, or what was in any
response (see ../../LIMITATIONS.md #1-#2). `RiskQualifier` never claims
more than that.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime

from squid_neomundi.models import NetworkAIAccessEvent


@dataclass(frozen=True, slots=True)
class AccessPolicy:
    """A reference policy: which vendors/domains are authorized.

    Absence of a domain from `allowed_domains` means "not reviewed",
    never "forbidden" -- this connector does not know the organisation's
    actual AI-usage policy unless it is given one. An empty policy
    (`AccessPolicy(allowed_domains=frozenset())`) is a legal, honest input:
    it classifies every observed access as unauthorized-against-this-policy,
    which is correct when no policy has been configured yet, not a bug.
    """

    allowed_domains: frozenset[str] = field(default_factory=frozenset)

    def permits(self, domain: str) -> bool:
        domain = domain.lower().rstrip(".")
        return any(
            domain == allowed or domain.endswith("." + allowed)
            for allowed in self.allowed_domains
        )


@dataclass(frozen=True, slots=True)
class VendorSummary:
    vendor: str
    domain: str
    kind: str
    event_count: int
    distinct_clients: int
    total_bytes: int
    first_seen: datetime
    last_seen: datetime
    authorized_by_policy: bool


@dataclass(frozen=True, slots=True)
class RiskReport:
    """The qualified result: per-vendor summaries, split by policy outcome.

    `unauthorized` is the list a Shadow-AI review reads first. It is a
    **network-access finding**, named exactly that in every surface this
    connector exposes (see README.md's "What this is not"): it is not
    equivalent to "an employee leaked data to this vendor", which would
    require content this connector structurally never has.
    """

    authorized: tuple[VendorSummary, ...]
    unauthorized: tuple[VendorSummary, ...]
    total_events: int


class RiskQualifier:
    def __init__(self, policy: AccessPolicy) -> None:
        self._policy = policy

    def qualify(self, events: list[NetworkAIAccessEvent]) -> RiskReport:
        by_key: dict[tuple[str, str], list[NetworkAIAccessEvent]] = defaultdict(list)
        for event in events:
            by_key[(event.vendor, event.domain)].append(event)

        authorized: list[VendorSummary] = []
        unauthorized: list[VendorSummary] = []
        for (vendor, domain), group in by_key.items():
            is_authorized = self._policy.permits(domain)
            summary = VendorSummary(
                vendor=vendor,
                domain=domain,
                kind=group[0].kind,
                event_count=len(group),
                distinct_clients=len({e.client_address for e in group}),
                total_bytes=sum(e.bytes_sent for e in group),
                first_seen=min(e.timestamp for e in group),
                last_seen=max(e.timestamp for e in group),
                authorized_by_policy=is_authorized,
            )
            (authorized if is_authorized else unauthorized).append(summary)

        authorized.sort(key=lambda s: (-s.event_count, s.vendor))
        unauthorized.sort(key=lambda s: (-s.event_count, s.vendor))

        return RiskReport(
            authorized=tuple(authorized),
            unauthorized=tuple(unauthorized),
            total_events=len(events),
        )
