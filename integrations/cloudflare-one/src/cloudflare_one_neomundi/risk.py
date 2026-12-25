"""Qualify observed AI-domain access against a reference policy.

Same bounded-verdict discipline as the catalogue's `squid` connector
(ported, not imported -- see classifier.py): an access establishes that
a connection to a domain happened, from a given identity, at a given
time -- not that content was sent, not that it was authorized, not what
happened in the session. See ../../LIMITATIONS.md.

The one real addition over `squid`'s `RiskQualifier`: `distinct_users`,
counted from `Email`/`UserID` -- a signal Squid's access log never has
(see models.py). `distinct_clients` (by device id) is kept alongside it
because one person can carry several enrolled devices, and one shared
device (a kiosk, a shared workstation) can carry several users over time
-- the two counts answer different questions and neither substitutes for
the other.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime

from cloudflare_one_neomundi.models import NetworkAIAccessEvent


@dataclass(frozen=True, slots=True)
class AccessPolicy:
    """A reference policy: which vendors/domains are authorized.

    Absence of a domain from `allowed_domains` means "not reviewed",
    never "forbidden" -- same convention as `squid`'s `AccessPolicy`.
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
    first_seen: datetime
    last_seen: datetime
    authorized_by_policy: bool


@dataclass(frozen=True, slots=True)
class RiskReport:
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
            user_keys = {e.email or e.user_id for e in group if e.email or e.user_id}
            device_keys = {e.device_id for e in group if e.device_id}
            summary = VendorSummary(
                vendor=vendor,
                domain=domain,
                kind=group[0].kind,
                event_count=len(group),
                distinct_users=len(user_keys),
                distinct_devices=len(device_keys),
                first_seen=min(e.datetime for e in group),
                last_seen=max(e.datetime for e in group),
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
