"""Qualify observed AI-domain access against a reference policy.

Same bounded-verdict discipline as `squid`/`cloudflare-one` (ported, not
imported): an access establishes that a connection happened, from a
given identity, at a given time -- never what was said, never whether it
was authorized beyond what the configured policy says. See
../../LIMITATIONS.md.

**The one signal genuinely new to this connector**: Palo Alto's own
`app_classification` (Sanctioned/Unsanctioned/Tolerated) and `verdict`
(its own DLP scan match/no-match) are Palo Alto's own governance
verdicts, not this connector's. `VendorSummary` surfaces both,
*alongside* this connector's own `AccessPolicy` verdict, so a reader can
see where the two agree or disagree -- a cross-check neither `squid` nor
`cloudflare-one` can offer, since neither source carries any governance
verdict of its own.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from typing import NamedTuple

from palo_alto_ai_access_neomundi.models import AIConversationLogRecord


class ClassifiedRecord(NamedTuple):
    """One record, paired with the classification `pipeline.py` already
    ran against it -- avoids re-classifying inside `RiskQualifier`, which
    has no dependency on `AIdomainClassifier` by design (same separation
    of concerns as `squid`/`cloudflare-one`)."""

    record: AIConversationLogRecord
    vendor: str
    domain: str
    kind: str


@dataclass(frozen=True, slots=True)
class AccessPolicy:
    """A reference policy: which vendors/domains are authorized.

    Absence of a domain from `allowed_domains` means "not reviewed",
    never "forbidden" -- same convention as `squid`/`cloudflare-one`.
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
    distinct_conversations: int
    dlp_matched_count: int | None
    sanctioned_count: int
    unsanctioned_count: int
    tolerated_count: int
    first_seen: datetime
    last_seen: datetime
    authorized_by_policy: bool

    @property
    def disagrees_with_palo_alto(self) -> bool | None:
        """True when our policy and Palo Alto's own verdict point opposite ways.

        Flags, for example, a domain our `AccessPolicy` does not
        authorize that Palo Alto itself classified `Sanctioned` for every
        event -- or the reverse: a domain we authorize that Palo Alto
        classified `Unsanctioned`. Either is worth a human looking at,
        which is the whole point of surfacing it rather than silently
        picking one verdict over the other.
        """
        known = self.sanctioned_count + self.unsanctioned_count + self.tolerated_count
        if known < self.event_count:
            if self.authorized_by_policy and self.unsanctioned_count:
                return True
            if not self.authorized_by_policy and (self.unsanctioned_count or self.tolerated_count):
                return False
            return None
        if self.authorized_by_policy:
            return self.unsanctioned_count > 0
        return self.sanctioned_count == self.event_count and self.event_count > 0


@dataclass(frozen=True, slots=True)
class RiskReport:
    authorized: tuple[VendorSummary, ...]
    unauthorized: tuple[VendorSummary, ...]
    total_events: int


class RiskQualifier:
    def __init__(self, policy: AccessPolicy) -> None:
        self._policy = policy

    def qualify(self, classified: list[ClassifiedRecord]) -> RiskReport:
        """`classified` pairs each record with the classification
        `pipeline.py` already ran against it (see `ClassifiedRecord`
        above) -- this method only groups and counts what it is handed.
        """
        by_key: dict[tuple[str, str], list[ClassifiedRecord]] = defaultdict(list)
        for item in classified:
            by_key[(item.vendor, item.domain)].append(item)

        authorized: list[VendorSummary] = []
        unauthorized: list[VendorSummary] = []
        for (vendor, domain), group in by_key.items():
            is_authorized = self._policy.permits(domain)
            records = [item.record for item in group]
            user_keys = {r.user_id for r in records if r.user_id}
            conversation_keys = {r.conversation_id for r in records if r.conversation_id}
            summary = VendorSummary(
                vendor=vendor,
                domain=domain,
                kind=group[0].kind,
                event_count=len(records),
                distinct_users=len(user_keys),
                distinct_conversations=len(conversation_keys),
                dlp_matched_count=sum(1 for r in records if r.dlp_matched)
                if all(r.dlp_matched is not None for r in records)
                else None,
                sanctioned_count=sum(1 for r in records if r.app_classification == "Sanctioned"),
                unsanctioned_count=sum(
                    1 for r in records if r.app_classification == "Unsanctioned"
                ),
                tolerated_count=sum(1 for r in records if r.app_classification == "Tolerated"),
                first_seen=min(r.time_generated_high_res for r in records),
                last_seen=max(r.time_generated_high_res for r in records),
                authorized_by_policy=is_authorized,
            )
            (authorized if is_authorized else unauthorized).append(summary)

        authorized.sort(key=lambda s: (-s.event_count, s.vendor))
        unauthorized.sort(key=lambda s: (-s.event_count, s.vendor))

        return RiskReport(
            authorized=tuple(authorized),
            unauthorized=tuple(unauthorized),
            total_events=len(classified),
        )
