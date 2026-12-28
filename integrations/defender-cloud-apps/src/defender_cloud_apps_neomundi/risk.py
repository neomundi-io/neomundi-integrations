"""Qualify discovered AI apps against a reference policy, grouped by vendor.

Same bounded-verdict discipline as `squid`/`cloudflare-one`/
`palo-alto-ai-access` (ported, not imported): a row establishes that
Microsoft discovered traffic to a given app during the reporting window
-- never what was said, never a real per-event timestamp, never a real
user identity. See ../../LIMITATIONS.md.

**Why grouping is by vendor here, not by (vendor, domain) like
`palo-alto-ai-access`.** One discovered app can carry several domains
(see models.py), and two distinct Microsoft app entries can map to the
same vendor (e.g. "ChatGPT" the web product and a separate "OpenAI API"
entry) -- grouping by vendor is the only grouping that does not either
double-count or arbitrarily drop one of an app's domains.

**The one signal genuinely new to this connector vs. the rest of the
backlog**: real byte volume (`upload_bytes`/`download_bytes`), which
neither `cloudflare-one` nor `palo-alto-ai-access` can report (see their
own LIMITATIONS.md). The trade-off against that: `user_count` is a
**count**, not a set of identities, so `VendorSummary.user_count_sum`
below sums independent per-app counts -- documented explicitly as *not*
a deduplicated person count, since the same human using two apps of the
same vendor would be counted twice.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from typing import NamedTuple

from defender_cloud_apps_neomundi.models import DiscoveredAppDetail


class ClassifiedApp(NamedTuple):
    """One discovered app, paired with the classification `pipeline.py`
    already ran against it (via `AIdomainClassifier.classify_any`) --
    avoids re-classifying inside `RiskQualifier`, same separation of
    concerns as the rest of this catalogue."""

    app: DiscoveredAppDetail
    vendor: str
    matched_domain: str
    kind: str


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
    kind: str
    app_count: int
    transaction_count: int
    upload_bytes_total: int | None
    download_bytes_total: int | None
    user_count_sum: int
    max_risk_score: int
    last_seen: datetime
    tags_seen: frozenset[str]
    authorized_by_policy: bool

    all_sanctioned: bool | None = None

    @property
    def disagrees_with_defender(self) -> bool | None:
        """True only when our policy does *not* authorize this vendor,
        yet every one of its discovered apps carries Microsoft's own
        `"Sanctioned"` tag.

        One-directional by construction: the reverse check (a vendor we
        authorize that Microsoft tags with some confirmed "do not use"
        value) is not implemented, because this session has confirmed
        only the single tag value `"Sanctioned"` against Microsoft's own
        reference example -- see models.py's `sanctioned` property and
        ../../LIMITATIONS.md #3. Not implementing an unconfirmed check is
        the "never invent" rule applied here, same as everywhere else in
        this connector.
        """
        if self.authorized_by_policy:
            return False
        return self.all_sanctioned


@dataclass(frozen=True, slots=True)
class RiskReport:
    authorized: tuple[VendorSummary, ...]
    unauthorized: tuple[VendorSummary, ...]
    total_apps: int


class RiskQualifier:
    def __init__(self, policy: AccessPolicy) -> None:
        self._policy = policy

    def qualify(self, classified: list[ClassifiedApp]) -> RiskReport:
        by_vendor: dict[str, list[ClassifiedApp]] = defaultdict(list)
        for item in classified:
            by_vendor[item.vendor].append(item)

        authorized: list[VendorSummary] = []
        unauthorized: list[VendorSummary] = []
        for vendor, group in by_vendor.items():
            apps = [item.app for item in group]
            is_authorized = any(self._policy.permits(item.matched_domain) for item in group)
            upload_values = [a.upload_bytes for a in apps if a.upload_bytes is not None]
            download_values = [a.download_bytes for a in apps if a.download_bytes is not None]
            tags_seen: set[str] = set()
            for a in apps:
                tags_seen.update(a.tags)
            summary = VendorSummary(
                vendor=vendor,
                kind=group[0].kind,
                app_count=len(apps),
                transaction_count=sum(a.transaction_count for a in apps),
                upload_bytes_total=sum(upload_values) if len(upload_values) == len(apps) else None,
                download_bytes_total=sum(download_values)
                if len(download_values) == len(apps)
                else None,
                user_count_sum=sum(a.user_count for a in apps),
                max_risk_score=max(a.risk_score for a in apps),
                last_seen=max(a.last_seen for a in apps),
                tags_seen=frozenset(tags_seen),
                all_sanctioned=False
                if any(a.sanctioned is False for a in apps)
                else (True if all(a.sanctioned is True for a in apps) else None),
                authorized_by_policy=is_authorized,
            )
            (authorized if is_authorized else unauthorized).append(summary)

        authorized.sort(key=lambda s: (-s.app_count, s.vendor))
        unauthorized.sort(key=lambda s: (-s.app_count, s.vendor))

        return RiskReport(
            authorized=tuple(authorized),
            unauthorized=tuple(unauthorized),
            total_apps=len(classified),
        )
