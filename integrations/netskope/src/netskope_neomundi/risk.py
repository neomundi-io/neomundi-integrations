"""Qualify observed AI-domain access against a reference policy.

Same bounded-verdict discipline as `squid`/`cloudflare-one` (ported, not
imported -- see classifier.py): an access establishes that a connection
to a domain happened, from a given identity, at a given time -- not
that content was sent, not that it was authorized, not what happened in
the session. See ../../LIMITATIONS.md.

**The one real addition over `cloudflare-one`'s `VendorSummary`**:
`total_bytes` (`numbytes`, or `client_bytes + server_bytes` when
`numbytes` itself is absent) -- a genuine byte-volume signal neither
`cloudflare-one` nor `palo-alto-ai-access` can report (see their own
LIMITATIONS.md). No governance-verdict cross-check like
`palo-alto-ai-access`'s `disagrees_with_palo_alto` or
`defender-cloud-apps`'s `disagrees_with_defender`: Netskope's own `ccl`
("Cloud Confidence Level") is a confidence rating, not a confirmed
Sanctioned/Unsanctioned-style action verdict, and this session did not
independently confirm its full enumerated value set against a primary
source -- building a disagreement check on an unconfirmed enum would be
exactly the kind of invented comparison this catalogue's "never invent"
rule forbids. `ccl` is surfaced as a raw pass-through field instead
(see pipeline.py), never interpreted.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime

from netskope_neomundi.models import NetworkAIAccessEvent


@dataclass(frozen=True, slots=True)
class AccessPolicy:
    """A reference policy: which vendors/domains are authorized.

    Absence of a domain from `allowed_domains` means "not reviewed",
    never "forbidden" -- same convention as the rest of this catalogue.
    """

    allowed_domains: frozenset[str] = field(default_factory=frozenset)

    def permits(self, domain: str) -> bool:
        domain = domain.lower().rstrip(".")
        return any(
            domain == allowed or domain.endswith("." + allowed) for allowed in self.allowed_domains
        )


@dataclass(frozen=True, slots=True)
class VendorSummary:
    vendor: str
    domain: str
    kind: str
    event_count: int
    distinct_users: int
    distinct_devices: int
    total_bytes: int | None
    first_seen: datetime
    last_seen: datetime
    authorized_by_policy: bool


@dataclass(frozen=True, slots=True)
class RiskReport:
    authorized: tuple[VendorSummary, ...]
    unauthorized: tuple[VendorSummary, ...]
    total_events: int


def _event_bytes(event: NetworkAIAccessEvent) -> int | None:
    """`numbytes` when present, else `client_bytes + server_bytes` when
    both components are present, else `None` -- never invented as `0`."""
    if event.numbytes is not None:
        return event.numbytes
    if event.client_bytes is not None and event.server_bytes is not None:
        return event.client_bytes + event.server_bytes
    return None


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
            user_keys = {e.user for e in group if e.user}
            device_keys = {e.device for e in group if e.device}
            byte_values = [b for b in (_event_bytes(e) for e in group) if b is not None]
            summary = VendorSummary(
                vendor=vendor,
                domain=domain,
                kind=group[0].kind,
                event_count=len(group),
                distinct_users=len(user_keys),
                distinct_devices=len(device_keys),
                total_bytes=sum(byte_values) if len(byte_values) == len(group) else None,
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
