"""Data shapes read from Netskope's own general REST API v2 events (`page`/`application`).

Field names, types and descriptions are read directly from Netskope's
own REST API events-and-alerts response-descriptions reference page
(read 2026-12-25):
https://docs.netskope.com/en/rest-api-events-and-alerts-response-descriptions

🔴 **This connector deliberately targets Netskope's general cloud-app
visibility event schema, not Netskope's AI-specific feature.** Netskope
also markets a dedicated "AI-API Security"/SkopeAI classification
surface; its own field shape was not independently confirmed against a
primary source in this session (unlike the fields below), and
Netskope's own materials describe parts of it as still maturing. Rather
than build against an unconfirmed schema, this connector classifies
general event traffic against the same `ai_domains.yaml` reference list
`squid`/`cloudflare-one`/`palo-alto-ai-access`/`defender-cloud-apps`
already use -- see ../../docs/ARCHITECTURE_DECISION.md §1.

🟢 **A genuine finding**: this schema carries real byte-volume fields
(`numbytes`, `client_bytes`, `server_bytes`) -- the same genuine
advantage `defender-cloud-apps` has, and neither `cloudflare-one` nor
`palo-alto-ai-access` can offer.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime


@dataclass(frozen=True, slots=True)
class NetskopeEvent:
    """One flattened Netskope `page`/`application` event -- metadata only.

    This module does not model every field Netskope's reference page
    documents (`browser`, `file_type`, `req_cnt`/`resp_cnt`, …) --
    only the fields this connector's pipeline actually reads, same
    discipline `cloudflare_one_neomundi.GatewayHttpRecord` already
    applies to its own, much larger real schema.
    """

    timestamp: datetime
    user: str | None
    device: str | None
    app: str | None
    domain: str | None
    url: str | None
    numbytes: int | None
    client_bytes: int | None
    server_bytes: int | None
    appcategory: str | None
    ccl: str | None
    action: str | None
    activity: str | None


def parse_netskope_timestamp(raw: int | float | str) -> datetime:
    """Parse `timestamp`, documented as a Unix epoch (seconds)."""
    return datetime.fromtimestamp(float(raw), tz=UTC)


@dataclass(frozen=True, slots=True)
class NetworkAIAccessEvent:
    """One Netskope event that matched a known AI-service domain.

    Deliberately not a NeoMundi measurement: no token count, no model
    name, no prompt/response content -- this schema carries none of
    those. A network *discovery* signal, named exactly that everywhere
    it surfaces, same vocabulary as `squid`/`cloudflare-one`.
    """

    timestamp: datetime
    user: str | None
    device: str | None
    vendor: str
    domain: str
    kind: str  # "api" or "web", from the matched reference-list entry
    action: str | None
    numbytes: int | None
    client_bytes: int | None
    server_bytes: int | None
