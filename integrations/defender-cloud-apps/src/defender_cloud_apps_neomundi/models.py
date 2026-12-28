"""Data shapes read from Microsoft Defender for Cloud Apps -- metadata only.

Field names, types and descriptions are read directly from the Microsoft
Graph (beta) reference for the Cloud App Discovery aggregated report,
read 2026-12-25:
https://learn.microsoft.com/en-us/graph/api/security-cloudappdiscoveryreport-aggregatedappsdetails?view=graph-rest-beta

🔴 **This connector's data shape is structurally different from this
catalogue's other three Shadow AI connectors (squid, cloudflare-one,
palo-alto-ai-access).** Those three read a per-event log: one row per
network connection or per prompt/response turn, each with its own
timestamp and (where available) its own user identity. Defender for
Cloud Apps' `aggregatedAppsDetails` call instead returns one row **per
discovered app, pre-aggregated by Microsoft over an entire reporting
period** (`P7D`/`P30D`/`P90D`) -- there is no per-event granularity to
read, because the API does not expose one. `userCount` is a **count**
of distinct users Microsoft saw using that app during the window, never
a list of identities -- this module never claims otherwise. See
../../docs/ARCHITECTURE_DECISION.md and ../../LIMITATIONS.md.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class DiscoveredAppDetail:
    """One row of Defender for Cloud Apps' aggregated app-discovery report.

    One row = one app, aggregated by Microsoft over one reporting
    period -- never one network event and never one user.
    """

    id: str
    display_name: str
    tags: tuple[str, ...]
    risk_score: int
    transaction_count: int
    ip_address_count: int
    user_count: int
    last_seen: datetime
    domains: tuple[str, ...]
    category: str | None
    upload_bytes: int | None
    download_bytes: int | None

    tags_reported: bool = True

    @property
    def sanctioned(self) -> bool | None:
        """True only when Microsoft's own `tags` carries the literal `"Sanctioned"`.

        The confirmed example payload in Microsoft's own reference page
        carries this exact tag value. The full enumerated set of
        possible `tags` values is not independently confirmed in this
        session -- see ../../LIMITATIONS.md #3 -- so this property reads
        only the one value this module has actually verified, and
        `risk.py`'s disagreement check is one-directional for the same
        reason.
        """
        return "Sanctioned" in self.tags if self.tags_reported else None


def parse_defender_datetime(raw: str) -> datetime:
    """Parse `lastSeenDateTime`.

    Microsoft's Graph reference documents this field as ISO 8601 UTC
    (e.g. `2026-11-01T00:00:00Z`) -- same `Z`-suffixed RFC 3339 shape
    used across Graph API timestamps generally.
    """
    text = raw.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    return datetime.fromisoformat(text)
